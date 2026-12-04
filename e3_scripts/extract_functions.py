#!/usr/bin/env python3

# need an env with mcpp installed
# usage: python3 extract_functions.py
# build ori targets -> get LLVM bitcode -> extract and score their functions -> and prepare the target configs

import bisect
import csv
import hashlib
import math
import os
import random
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

# programs we use as target, can be expand if needed
PROGRAMS = {
    "libsndfile": "sndfile_fuzzer",
    "libpng": "libpng_read_fuzzer",
    "lua": "lua",
    "libtiff": "tiff_read_rgba_fuzzer",
    "libxml2": "libxml2_xml_read_memory_fuzzer",
}
TARGETS = list(PROGRAMS)
RANDOM_SETS = 3
K = 10
SEED = 1
HERE = Path(__file__).resolve().parent
C = [f"C{i}" for i in range(1, 5)]
V = [f"V{i}" for i in range(1, 12)]
METRIC_NAMES = C + V
TRIVIAL = {"LLVMFuzzerTestOneInput", "LLVMFuzzerInitialize", "main", "fuzz", "intentional_segfault"}

# original llvm filename and line number
def location(row):
    return f"{row['file']}:{row['line']}"

def write_lines(path, lines):
    path.write_text("".join(f"{line}\n" for line in lines))

def write_table(path, rows, columns, delimiter=","):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns, delimiter=delimiter, extrasaction="ignore", lineterminator="\n" if delimiter == "\t" else "\r\n")
        writer.writeheader()
        writer.writerows(rows)

# 1. extract candidate functions from the LLVM debug info
def parse_functions(ll):
    # DIFile maps metadata IDs to the original filename and absolute source path
    files = {}
    for i, body in re.findall(r'!(\d+) = !DIFile\(([^\n]*)\)', ll):
        name = re.search(r'filename: "([^"]+)"', body)
        directory = re.search(r'directory: "([^"]*)"', body)
        if name:
            name = name[1]
            path = os.path.normpath(os.path.join(directory[1] if directory else "", name))
            files[i] = (name, path)

    # DISubprogram describes a function
    subprograms = re.findall(r'!(\d+) = (?:distinct )?!DISubprogram\(([^\n]*)\)', ll)
    functions = {}
    for markers in [("unit:",), ("DISPFlagDefinition", "isDefinition: true"), ("line:",)]:
        for i, body in subprograms:
            if not any(marker in body for marker in markers):
                continue
            name = re.search(r'name: "([^"]+)"', body)
            file = re.search(r'file: !(\d+)', body)
            line = re.search(r'\bline: (\d+)', body)
            if name and file and file[1] in files:
                functions[i] = (name[1], *files[file[1]], int(line[1]) if line else 0)
        if functions:
            break

    # lexical scopes -> associate instruction locations with functions
    parents = {}
    for i, body in re.findall(r'!(\d+) = (?:distinct )?!DILexicalBlock(?:File)?\(([^\n]*)\)', ll):
        scope = re.search(r'scope: !(\d+)', body)
        if scope:
            parents[i] = scope[1]
    lines = defaultdict(set)
    for line, scope in re.findall(r'!DILocation\(line: (\d+),[^)]*scope: !(\d+)(?:,[^)]*)?\)', ll):
        seen = set()
        while scope in parents and scope not in seen:
            seen.add(scope)
            scope = parents[scope]
        if scope in functions:
            lines[scope].add(int(line))
    rows = []
    for i, (name, file, path, defline) in functions.items():
        if not lines[i]:
            continue
        # Titan needs a resolvable instruction line, not just the declaration
        first = min((line for line in lines[i] if line > defline), default=min(lines[i]))
        rows.append(dict(name=name, file=file, path=path, defline=defline, line=first, last=max(lines[i])))
    return sorted(rows, key=lambda row: (row["file"], row["line"], row["name"]))

# 2. read the original function source without Magma's fixes or canary code
def strip_magma(text):
    # replace inactive lines with blank lines -> preserve LLVM source line numbers
    macros = {"MAGMA_ENABLE_FIXES", "MAGMA_ENABLE_CANARIES"}
    directive = re.compile(r"^\s*#\s*(ifdef|ifndef|if|elif|else|endif)\b\s*([A-Za-z_]\w*)?")
    stack, output = [], []
    for line in text.split("\n"):
        active = all(value for magma, value in stack if magma)
        match = directive.match(line)
        if match:
            kind, name = match.groups()
            if kind in ("ifdef", "ifndef") and name in macros:
                stack.append([True, kind == "ifndef"])
                output.append("")
                continue
            if kind in ("ifdef", "ifndef", "if"):
                stack.append([False, True])
            elif kind == "else" and stack and stack[-1][0]:
                stack[-1][1] = not stack[-1][1]
                output.append("")
                continue
            elif kind == "endif" and stack:
                magma, _ = stack.pop()
                if magma:
                    output.append("")
                    continue
        output.append(line if active else "")
    return "\n".join(output)

def function_nodes(path):
    from tree_sitter import Parser
    from mcpp.parse import LANGS
    data = strip_magma(path.read_bytes().decode("utf-8", "replace")).encode("utf-8")
    language = "cpp" if path.suffix in (".cc", ".cpp", ".cxx", ".hh", ".hpp", ".hxx") else "c"
    stack = [Parser(LANGS[language]).parse(data).root_node]
    nodes = []
    while stack:
        node = stack.pop()
        if node.type == "function_definition":
            nodes.append(node)
        stack.extend(node.children)
    return data, nodes

def function_source(data, nodes, row):
    # match the LLVM definition line (or body line) to a tree-sitter function
    # choose the smallest matching node if function definitions are nested
    for line in (row["defline"], row["line"]):
        matches = [node for node in nodes if node.start_point[0] + 1 <= line <= node.end_point[0] + 1]
        if matches:
            node = min(matches, key=lambda n: n.end_point[0] - n.start_point[0])
            return data[node.start_byte:node.end_byte].decode("utf-8", "replace"), "node"
    lines = data.decode("utf-8", "replace").split("\n")
    end = row["last"]
    while end < len(lines) and end < row["last"] + 50 and not lines[end - 1].lstrip().startswith("}"):
        end += 1
    return "\n".join(lines[row["defline"] - 1:end]), "slice"


# 3. Crashminer-style Leopard metrics and R-ECOD
# leopard source: https://github.com/wsbrg/crashminer/blob/main/miner/src/modules/crashmetrics/leopard.py
def rank_functions(rows, src_dir, out):
    from mcpp.__main__ import METRICS
    from mcpp.parse import Sitter, get_call_names
    # mcpp as in the original Crashminer-based implementation
    # several metric names share one metric function -> 1x evaluation
    sitter = Sitter("c", "cpp")
    metrics = list(dict.fromkeys(METRICS[name] for name in METRIC_NAMES))
    by_path = defaultdict(list)
    for row in rows:
        by_path[row["path"]].append(row)
    for path, functions in by_path.items():
        local = src_dir / path.lstrip("/")
        if not local.is_file():
            for row in functions:
                row["source_from"] = "missing"
            continue
        data, nodes = function_nodes(local)
        for row in functions:
            source, row["source_from"] = function_source(data, nodes, row)
            # crashminer's deterministic random metric breaks equal-score ties
            seed = int(hashlib.md5(source.encode("utf-8")).hexdigest(), 16) + 1337
            row["tiebreak"] = random.Random(seed).randint(0, 10**9) / 10**9
            try:
                tree, lang = sitter.parse(source)
                calls = set(get_call_names(sitter, tree.root_node, lang))
                values = {}
                for metric in metrics:
                    values.update(metric(tree.root_node, sitter, lang, calls))
                row.update({name: int(values.get(name, 0) or 0) for name in METRIC_NAMES})
            except Exception:
                continue

            # Leopard-V: vulnerability score
            row["leopard"] = sum(row[name] for name in V)
            # Leopard-C: complexity score
            row["leopard_c"] = sum(row[name] for name in C)

    # keep the candidate order for stable ranking if both score and tiebreak tie
    scored = [row for row in rows if "leopard" in row]

    # right-tail ECOD: sum -log(P(X >= x)) over all 15 Leopard metrics
    # only unusually HIGH metric values increase the anomaly score
    for name in METRIC_NAMES:
        values = sorted(row[name] for row in scored)
        for row in scored:
            tail = (len(values) - bisect.bisect_left(values, row[name])) / len(values)
            row["ecod"] = row.get("ecod", 0) - math.log(tail)
    for row in scored:
        row["ecod"] = round(row["ecod"], 6)
    for method in ("leopard", "ecod", "leopard_c"):
        ranked = sorted(scored, key=lambda row: (row[method], row["tiebreak"]), reverse=True)
        for i, row in enumerate(ranked, 1):
            row[f"rank_{method}"] = i
        # complexity is recorded in the CSV
        # only Leopard-V and ECOD select targets
        if method != "leopard_c":
            top = list(dict.fromkeys(map(location, ranked)))[:K]
            if len(top) != K:
                raise ValueError
            write_lines(out / f"{method}_top{K}.txt", top)

    columns = ["name", "file", "line", "path", "defline", "source_from"] + METRIC_NAMES + ["leopard", "ecod", "leopard_c", "tiebreak", "rank_leopard", "rank_ecod", "rank_leopard_c"]
    write_table(out / "scores.csv", sorted(rows, key=lambda r: r.get("rank_leopard", 10**9)), columns)

# 4. build and score the original targets
for target in TARGETS:
    prog = PROGRAMS[target]
    image = f"magma/titan/{target}"
    root = f"/magma/targets/{target}/repo"
    out = HERE / "extracted" / target
    out.mkdir(parents=True, exist_ok=True)

    # initial Titan build with canaries enabled -> select functions -> ensure buggy-function is on the list
    # bitcode used only to obtain the function pool
    subprocess.run(["./build.sh"], cwd=HERE, check=True, env={**os.environ, "FUZZER": "titan", "TARGET": target, "CANARY_MODE": "1"})

    # disassemble using the LLVM version inside the Docker image
    ll = subprocess.check_output(["docker", "run", "--rm", "--entrypoint", "llvm-dis", image, f"/magma_out/output-{prog}/{prog}.bc", "-o", "-"])
    (out / f"{prog}.ll").write_bytes(ll)

    # use only functions from the target repository
    rows = [row for row in parse_functions(ll.decode("utf-8", "replace"))
            if (row["path"] == root or row["path"].startswith(root + "/"))
            and row["name"] not in TRIVIAL]
    write_table(out / "functions.tsv", rows, ["name", "file", "path", "defline", "line", "last"], "\t")
    write_lines(out / "targets.txt", (f"{location(row)}\t{row['name']}" for row in rows))

    # draw once without replacement and divide the sample into disjoint sets
    picked = random.Random(SEED).sample(rows, RANDOM_SETS * K)
    for i in range(RANDOM_SETS):
        write_lines(out / f"random{i + 1}.txt", map(location, picked[i * K:(i + 1) * K]))

    # copy the source files used by the candidates -> preserve absolute paths
    src = out / "src"
    src.mkdir(exist_ok=True)
    paths = sorted({row["path"].lstrip("/") for row in rows})
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["docker", "run", "-i", "--rm", "--entrypoint", "tar", image, "-cf", "-", "-C", "/", "-T", "-"], input=("\n".join(paths) + "\n").encode(), stdout=archive, check=True)
        archive.seek(0)
        subprocess.run(["tar", "-xf", "-", "-C", str(src)], stdin=archive, check=True)
    rank_functions(rows, src, out)

# 5. prepare the experiment configs after scoring
# copy each original target and its corresponding selection file
targets_dir = HERE.parent.parent / "targets"
variants = [f"random{i + 1}" for i in range(RANDOM_SETS)] + ["leopard", "ecod"]
for target in TARGETS:
    out = HERE / "extracted" / target
    for variant in variants:
        filename = f"{variant}_top{K}.txt" if variant in ("leopard", "ecod") else f"{variant}.txt"
        dest = targets_dir / f"{target}{variant}"
        if not dest.exists():
            shutil.copytree(targets_dir / target, dest, symlinks=True)
        shutil.copy2(out / filename, dest / filename)
