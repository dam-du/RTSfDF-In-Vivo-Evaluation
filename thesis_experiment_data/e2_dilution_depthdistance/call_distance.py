#!/usr/bin/env python3
# usage: python3 call_distance.py libpng003
# adapted from https://github.com/aflgo/aflgo/blob/master/distance/distance_calculator/distance.py

import argparse
import csv
import math
import os
import posixpath
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict, deque
from pathlib import Path
import networkx as nx

# LLVM debug metadata
def decode(text):
    return re.sub(r'\\([0-9a-fA-F]{2})',
                  lambda m: chr(int(m[1], 16)), text)

def field(text, name, pattern=r'!\d+'):
    match = re.search(r'(?:^|[(,]\s*)' + name + r':\s*(' + pattern + r')', text)
    return match[1] if match else None

def source_file(metadata, scope):
    seen = set()
    while scope and scope not in seen:
        seen.add(scope)
        text = metadata.get(scope, '')
        if text.startswith('!DIFile('):
            pattern = r'"(?:\\[0-9a-fA-F]{2}|[^"\\])*"'
            filename = field(text, 'filename', pattern)
            directory = field(text, 'directory', pattern) or '""'
            if filename:
                return posixpath.normpath(posixpath.join(
                    decode(directory[1:-1]), decode(filename[1:-1])))
            return None
        scope = field(text, 'file') or field(text, 'scope')
    return None

# match source lines to functions in the LLVM IR
def read_locations(ll):
    metadata = {}
    instructions = set()
    function = None
    with ll.open() as file:
        for line in file:
            match = re.match(r'^(!\d+)\s*=\s*(?:distinct\s+)?(.*)', line)
            if match:
                metadata[match[1]] = match[2]
                continue
            match = re.match(r'^define\b.*?@("(?:\\[0-9a-fA-F]{2}|[^"\\])*"|[-\w.$]+)\s*\(', line)
            if match:
                function = decode(match[1].strip('"'))
                continue
            if line.startswith('}'):
                function = None
            if function and not line.lstrip().startswith(';'):
                for location in re.findall(r'!dbg\s+(!\d+)\b', line):
                    instructions.add((function, location))
    locations = defaultdict(set)
    for function, location in instructions:
        seen = set()
        while location and location not in seen:
            seen.add(location)
            text = metadata.get(location, '')
            if not text.startswith('!DILocation('):
                break
            line = field(text, 'line', r'\d+')
            filename = source_file(metadata, field(text, 'scope'))
            if filename and line and int(line) > 0:
                locations[int(line)].add((filename, function))
            location = field(text, 'inlinedAt')
    return locations

def find_function(location, locations):
    filename, _, line = location.rpartition(':')
    filename = posixpath.normpath(filename)
    matches = []
    for path, function in locations.get(int(line), []):
        if path == filename or (not filename.startswith('/') and path.endswith('/' + filename)):
            matches.append(function)
    return matches[0] if len(matches) == 1 else None

def read_targets(file):
    targets = []
    seen = set()
    for line in file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#') or line in seen:
            continue
        targets.append(line)
        seen.add(line)
    return targets

def read_graph(dot):
    graph = nx.DiGraph(nx.drawing.nx_pydot.read_dot(dot))
    names = {}
    nodes = defaultdict(list)
    for node, data in list(graph.nodes(data=True)):
        name = data.get('label', '').strip('"{}')
        if not name or name.strip().lower() == 'external node':
            graph.remove_node(node)
            continue
        names[node] = name
        nodes[name].append(node)
    return graph, names, nodes

def show_path(graph, names, path):
    text = names[path[0]]
    for caller, callee in zip(path, path[1:]):
        arrow = ' -> ' if graph.has_edge(caller, callee) else ' <- '
        text += arrow + names[callee]
    return text

# LLVM function signatures -> match indirect calls
def close_brackets(text, start):
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char == '"':
            index = text.find('"', index + 1)
            if index < 0:
                return len(text)
        elif char in '([{<':
            depth += 1
        elif char in ')]}>':
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return len(text)

def split_parameters(text):
    parts = []
    depth = 0
    start = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char == '"':
            index = text.find('"', index + 1)
            if index < 0:
                break
        elif char in '([{<':
            depth += 1
        elif char in ')]}>':
            depth -= 1
        elif char == ',' and depth == 0:
            parts.append(text[start:index])
            start = index + 1
        index += 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]

def read_type(text):
    text = text.lstrip()
    if not text:
        return ''
    if text[0] in '{[<':
        end = close_brackets(text, 0)
    else:
        match = re.match(r'%(?:"[^"]*"|[-\w.$]+)|[A-Za-z_]\w*', text)
        if not match:
            return text.split()[0]
        end = match.end()
    while True:
        index = end
        while index < len(text) and text[index] == ' ':
            index += 1
        if text.startswith('addrspace(', index):
            end = text.find(')', index) + 1
        elif index < len(text) and text[index] == '*':
            end = index + 1
        elif index < len(text) and text[index] == '(':
            end = close_brackets(text, index)
        else:
            return text[:end]

def type_kind(text):
    text = text.strip()
    if text.endswith('*') or text.split(' ', 1)[0] == 'ptr':
        return 'p'
    return re.sub(r'\s+', '', text) or '?'

def return_kind(text):
    text = text.strip()
    if not text:
        return 'void'
    if text.endswith('*') or re.search(r'(?:^|\s)ptr(?:\s+addrspace\(\d+\))?$', text):
        return 'p'
    if text[-1] in '}]>':
        depth = 0
        for index in range(len(text) - 1, -1, -1):
            if text[index] in '}])>':
                depth += 1
            elif text[index] in '{[(<':
                depth -= 1
            if depth == 0:
                return re.sub(r'\s+', '', text[index:])
    return text.split()[-1]

def signature(return_type, parameters):
    parameters = split_parameters(parameters)
    types = []
    for parameter in parameters:
        if parameter != '...':
            types.append(type_kind(read_type(parameter)))
    return return_kind(return_type), tuple(types), '...' in parameters

def call_signature(call_type, arguments):
    call_type = call_type.strip()
    if call_type.endswith(')') and not re.search(r'addrspace\(\d+\)$', call_type):
        depth = 0
        for index in range(len(call_type) - 1, -1, -1):
            if call_type[index] == ')':
                depth += 1
            elif call_type[index] == '(':
                depth -= 1
                if depth == 0:
                    return signature(call_type[:index], call_type[index + 1:-1])
    return signature(call_type, arguments)

# patterns used to read calls and debug metadata -> depth calculation
ID = r'(?:"[^"]*"|[-\w.$]+)'
RE_DEF = re.compile(r'^define\s+(.*?)@(' + ID + r')\(')
RE_CALL = re.compile(r'^\s*(?:%\S+\s*=\s*)?(?:(?:tail|musttail|notail)\s+)?(?:call|invoke)\s+(.*)$')
RE_CALLEE = re.compile(r'([%@])(' + ID + r')\(')
RE_BITCAST = re.compile(r'\bbitcast \(.*?@(' + ID + r') to ')
RE_GREF = re.compile(r'@(' + ID + r')')
RE_DBG = re.compile(r'!dbg !(\d+)')
RE_LOC = re.compile(r'^!(\d+) = (?:distinct )?!DILocation\(line: (\d+),(?: column: \d+,)? scope: !(\d+)(?:, inlinedAt: !(\d+))?')
RE_BLK = re.compile(r'^!(\d+) = (?:distinct )?!DILexicalBlock(?:File)?\([^)]*?\bscope: !(\d+)')
RE_FILE = re.compile(r'^!(\d+) = (?:distinct )?!DIFile\((.*)\)')
RE_SP = re.compile(r'^!(\d+) = (?:distinct )?!DISubprogram\((.*)\)')

def read_call(line, function, calls, indirect_calls):
    match = RE_CALL.match(line)
    if not match or ' asm ' in match[1]:
        return -1
    text = match[1]
    offset = match.start(1)
    callee = RE_CALLEE.search(text)
    bitcast = RE_BITCAST.search(text)
    debug = RE_DBG.search(text)
    debug_id = int(debug[1]) if debug else None
    if bitcast and (not callee or bitcast.start() < callee.start()):
        calls.append((function, debug_id, bitcast[1]))
        return offset + bitcast.start(1) - 1
    if callee and callee[1] == '@':
        if callee[2] != 'magma_log':
            calls.append((function, debug_id, callee[2]))
        return offset + callee.start()
    if callee:
        end = close_brackets(text, callee.end() - 1)
        sig = call_signature(text[:callee.start()], text[callee.end():end - 1])
        indirect_calls.append((function, debug_id, sig))
    return -1

def read_depth_ir(ll):
    definitions = {}
    calls = []
    indirect_calls = []
    address_taken = set()
    files = {}
    subprograms = []
    parents = {}
    scopes = {}
    scope_lines = defaultdict(set)
    inlined = []
    function = None
    for line in ll.read_text(errors='replace').splitlines():
        # Read instructions inside a function.
        if function is not None:
            if line.startswith('}'):
                function = None
                continue
            callee_position = -1
            if 'call' in line or 'invoke' in line:
                callee_position = read_call(line, function, calls, indirect_calls)
            for reference in RE_GREF.finditer(line):
                if reference.start() != callee_position:
                    address_taken.add(reference[1])
            continue

        if line.startswith('define'):
            match = RE_DEF.match(line)
            if match:
                function = match[2]
                end = close_brackets(line, match.end() - 1)
                debug = RE_DBG.search(line, end)
                debug_id = int(debug[1]) if debug else None
                parameters = line[match.end():end - 1]
                definitions[function] = (debug_id, signature(match[1], parameters))
            continue

        if line.startswith('@'):
            start = max(line.find(' = '), 0)
            for reference in RE_GREF.finditer(line, start):
                address_taken.add(reference[1])
            continue

        if not line.startswith('!'):
            continue

        # read source locations, scope and name
        if '!DILocation(' in line:
            match = RE_LOC.match(line)
            if match:
                debug_id, number, scope = map(int, match.groups()[:3])
                scopes[debug_id] = scope
                scope_lines[scope].add(number)
                if match[4]:
                    inlined.append((scope, int(match[4])))
        elif '!DILexicalBlock' in line:
            match = RE_BLK.match(line)
            if match:
                parents[int(match[1])] = int(match[2])
        elif '!DISubprogram(' in line:
            match = RE_SP.match(line)
            if match:
                subprograms.append((int(match[1]), match[2]))
        elif '!DIFile(' in line:
            match = RE_FILE.match(line)
            if match and 'filename:' in match[2]:
                filename = re.search(r'filename: "([^"]+)"', match[2])[1]
                directory = re.search(r'directory: "([^"]*)"', match[2])
                folder = directory[1] if directory else ''
                full_path = os.path.normpath(os.path.join(folder, filename))
                files[int(match[1])] = (filename, full_path)

    return {
        'definitions': definitions,
        'calls': calls,
        'indirect_calls': indirect_calls,
        'address_taken': address_taken,
        'files': files,
        'subprograms': subprograms,
        'parents': parents,
        'scopes': scopes,
        'scope_lines': scope_lines,
        'inlined': inlined,
    }

def collect_subprograms(subprograms, files, markers):
    functions = {}
    full_paths = {}
    for number, text in subprograms:
        if not any(marker in text for marker in markers):
            continue
        name = re.search(r'name: "([^"]+)"', text)
        file = re.search(r'file: !(\d+)', text)
        line = re.search(r'\bline: (\d+)', text)
        if name and file:
            filename, full = files.get(int(file[1]), ('?', '?'))
            functions[number] = (name[1], filename, int(line[1]) if line else 0)
            full_paths[number] = full
    return functions, full_paths

def scope_owner(scope, parents, owners):
    path = []
    while scope in parents and scope not in owners and scope not in path:
        path.append(scope)
        scope = parents[scope]
    owner = owners.get(scope, scope)
    for item in path:
        owners[item] = owner
    return owner

# build direct, inlined and indirect call relationships
def build_depth_graph(ir, subprograms, nodes, owners):
    scopes = ir['scopes']
    parents = ir['parents']
    def caller_node(function, debug_id):
        if debug_id in scopes:
            scope = scope_owner(scopes[debug_id], parents, owners)
            if scope in subprograms:
                return scope
        return nodes[function]
    edges = defaultdict(set)
    for function, debug_id, callee in ir['calls']:
        if callee not in nodes:
            continue
        caller = caller_node(function, debug_id)
        if caller != nodes[callee]:
            edges[caller].add(nodes[callee])
    for scope, at in ir['inlined']:
        caller = scope_owner(scopes.get(at, -1), parents, owners)
        callee = scope_owner(scope, parents, owners)
        if caller in subprograms and callee in subprograms and caller != callee:
            edges[caller].add(callee)
    by_signature = defaultdict(list)
    definitions = ir['definitions']
    for function in sorted(ir['address_taken'] & definitions.keys()):
        by_signature[definitions[function][1]].append(nodes[function])
    indirect = defaultdict(set)
    for function, debug_id, sig in ir['indirect_calls']:
        caller = caller_node(function, debug_id)
        indirect[caller].add(sig)
    return edges, indirect, by_signature

# depth from the fuzzer entry point
def entry_depths(root, edges, indirect, by_signature):
    depths = {root: 0}
    visited_signatures = set()
    queue = deque([root])
    while queue:
        function = queue.popleft()
        neighbors = sorted(edges[function], key=str)
        # each indirect-call signature only needs to be expanded once
        for sig in sorted(indirect.get(function, ()), key=str):
            if sig not in visited_signatures:
                visited_signatures.add(sig)
                neighbors.extend(by_signature.get(sig, ()))
        for neighbor in neighbors:
            if neighbor not in depths:
                depths[neighbor] = depths[function] + 1
                queue.append(neighbor)
    return depths

def read_depths(ll):
    ir = read_depth_ir(ll)
    # try the metadata formats used by different LLVM versions
    metadata_formats = [('unit:',), ('DISPFlagDefinition', 'isDefinition: true'), ('line:',),]
    for markers in metadata_formats:
        subprograms, full_paths = collect_subprograms(ir['subprograms'], ir['files'], markers,)
        if subprograms:
            break
    owners = {}
    lines = defaultdict(set)
    for scope, numbers in ir['scope_lines'].items():
        owner = scope_owner(scope, ir['parents'], owners)
        if owner in subprograms:
            lines[owner].update(numbers)
    definitions = ir['definitions']
    nodes = {}
    for name, (scope, _) in definitions.items():
        nodes[name] = scope if scope in subprograms else '@' + name
    edges, indirect, by_signature = build_depth_graph(ir, subprograms, nodes, owners)
    root = 'LLVMFuzzerTestOneInput'
    if root not in definitions:
        root = 'main'
    depths = entry_depths(nodes[root], edges, indirect, by_signature)
    rows = {}
    for scope, (name, filename, definition_line) in subprograms.items():
        if not lines.get(scope):
            continue
        body_lines = [line for line in lines[scope] if line > definition_line]
        body_line = min(body_lines or lines[scope])
        key = (filename, body_line, name)
        previous = rows.setdefault(key, None)
        depth = depths.get(scope)
        if depth is not None and (previous is None or depth < previous):
            rows[key] = depth
    return {
        'rows': rows,
        'subprograms': subprograms,
        'full_paths': full_paths,
        'lines': lines,
        'depths': depths,
        'root': root,
    }

# match targets to their source-level function
def resolve_subprograms(filename, line, full_paths, lines, subprograms):
    filename = os.path.normpath(filename)
    basename = os.path.basename(filename)
    exact = []
    fallback = []
    # full path over a matching filename
    for scope, full in full_paths.items():
        if full == filename or full.endswith('/' + filename):
            exact.append(scope)
        elif os.path.basename(full) == basename:
            fallback.append(scope)
    candidates = exact or fallback
    matches = [scope for scope in candidates if line in lines.get(scope, ())]
    if matches:
        return matches
    # no exact line match -> inside the functions range
    matches = [scope for scope in candidates if lines.get(scope)
               and subprograms[scope][2] <= line <= max(lines[scope])]
    if not matches:
        return []

    start = max(subprograms[scope][2] for scope in matches)
    return [scope for scope in matches if subprograms[scope][2] == start]

def lookup_depth(location, data, is_gt=False):
    filename, _, line = location.rpartition(':')
    line = int(line)
    if not is_gt:
        matches = []
        for (file, number, name), depth in data['rows'].items():
            if os.path.normpath(file) == os.path.normpath(filename) and number == line:
                matches.append((name, depth))
        if matches:
            return matches[0] if len(matches) == 1 else (None, None)
    subprograms = data['subprograms']
    depths = data['depths']
    matches = resolve_subprograms(filename, line, data['full_paths'], data['lines'], subprograms)
    names = {subprograms[scope][0] for scope in matches}
    if len(names) != 1:
        return None, None
    name = next(iter(names))
    reachable_depths = [depths[scope] for scope in matches if scope in depths]
    return name, min(reachable_depths, default=None)

def measure(location, is_gt, locations, depth_data, graph, names, nodes, paths):
    source_name, depth = lookup_depth(location, depth_data, is_gt)
    function = find_function(location, locations)
    label = function or source_name or location
    if source_name and function and source_name not in (function, function.removeprefix('MAGMA_')):
        label = f'{source_name} [IR: {function}]'
    possible_paths = [paths[node] for node in nodes.get(function, []) if node in paths]
    shortest = min(possible_paths, key=len, default=[])
    if shortest:
        distance = len(shortest) - 1
        path = show_path(graph, names, shortest)
    else:
        distance = None
        path = ''
    return label, depth, distance, path, source_name, function

def rounded_mean(values):
    if not values:
        return ''
    return math.ceil(sum(values.values()) / len(values))

# write results output
def calculate(ll, dot, gt, groups, output):
    locations = read_locations(ll)
    depth_data = read_depths(ll)
    graph, names, nodes = read_graph(dot)
    gt_function = find_function(gt, locations)
    gt_node, = nodes[gt_function]
    # distance ignores call direction
    paths = nx.single_source_shortest_path(graph.to_undirected(), gt_node)
    print(f"Entry point: {depth_data['root']}")
    output.mkdir(exist_ok=True)
    with (output / 'distances.csv').open('w', newline='') as detail_file, \
         (output / 'summary.csv').open('w', newline='') as summary_file:
        detail = csv.writer(detail_file)
        summary = csv.writer(summary_file)
        detail.writerow(['group', 'function', 'depth', 'distance', 'path'])
        summary.writerow(['group', 'rounded_mean_depth', 'rounded_mean_distance'])
        target_groups = [('cstest', [gt])]
        for file in groups:
            target_groups.append((file.stem, read_targets(file)))
        for group, targets in target_groups:
            depths = {}
            distances = {}
            is_ground_truth = group == 'cstest'
            for location in targets:
                label, depth, distance, path, source_name, function = measure(
                    location, is_ground_truth, locations, depth_data,
                    graph, names, nodes, paths,
                )
                depth_value = depth
                distance_value = distance
                if depth is None:
                    depth_value = 'INF' if source_name else ''
                if distance is None:
                    distance_value = 'INF' if nodes.get(function) else ''
                detail.writerow([group, label, depth_value, distance_value, path])
                if depth is not None:
                    key = (source_name, function)
                    depths[key] = min(depths.get(key, depth), depth)
                if distance is not None:
                    distances[function] = distance
            if is_ground_truth:
                print(f'GT: {gt} -> {gt_function} (depth: {depth_value})')
            else:
                summary.writerow([group, rounded_mean(depths), rounded_mean(distances)])

def main():
    parser = argparse.ArgumentParser(description='Calculate function-call distances')
    parser.add_argument('project', type=Path)
    args = parser.parse_args()
    project = args.project.resolve()
    bc = next(project.glob('*.bc'))
    ground_truth_file = project / 'cstest.txt'
    targets = read_targets(ground_truth_file)
    groups = sorted(file for file in project.glob('*.txt') if file != ground_truth_file)
    # generate IR and call graph using LLVM
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        ll = temp / 'target.ll'
        subprocess.run(['llvm-dis', str(bc), '-o', str(ll)], check=True)
        shutil.copyfile(bc, temp / bc.name)
        subprocess.run(['opt', '-dot-callgraph', '-disable-output', bc.name], cwd=temp, check=True)
        generated = temp / 'callgraph.dot'
        if not generated.is_file():
            generated = temp / (bc.name + '.callgraph.dot')
        dot = bc.with_suffix('.dot')
        shutil.copyfile(generated, dot)
        calculate(ll, dot, targets[0], groups, project / 'results')

if __name__ == '__main__':
    main()
