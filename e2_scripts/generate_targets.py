#!/usr/bin/env python3
# Usage: python3 generate_targets.py libpng003

import random
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from call_distance import read_depths, read_targets, resolve_subprograms

# find the ground-truth depth and exclude its functions
def ground_truth(data, targets):
    excluded = set()
    for index, target in enumerate(targets):
        filename, line = target.rsplit(':', 1)
        scopes = resolve_subprograms(filename, int(line), data['full_paths'], data['lines'], data['subprograms'])
        if index == 0:
            depth = min(data['depths'][s] for s in scopes if s in data['depths'])
        for scope in scopes:
            name, filename, start = data['subprograms'][scope]
            lines = data['lines'].get(scope)
            if lines:
                line = min([n for n in lines if n > start] or lines)
                excluded.add((filename, line, name))
    return depth, excluded

# collect reachable decoys by depth
def select_targets(data, depth, excluded):
    harness = {'LLVMFuzzerTestOneInput', 'LLVMFuzzerInitialize', 'main', 'magma_log'}
    magma = {'canary.c', 'storage.c', 'canary.h', 'storage.h', 'common.h', 'x86.h', 'noarch.h'}
    groups = defaultdict(list)
    for candidate, level in sorted(data['rows'].items()):
        filename, line, name = candidate
        if not level or candidate in excluded or name in harness:
            continue
        if Path(filename).name in magma or filename.startswith('/usr/'):
            continue
        groups[level].append(f'{filename}:{line}')
    rng = random.Random(1)
    levels = sorted(groups)
    lower = [level for level in levels if level < depth]
    higher = [level for level in levels if level > depth]
    minus = rng.choice(groups[max(lower) if lower else depth])
    plus = rng.choice(groups[min(higher) if higher else depth])
    far = [(level, target) for level in levels for target in groups[level]]
    rng.shuffle(far)
    far.sort(key=lambda item: (abs(item[0] - depth), item[0]), reverse=True)
    locations = iter(dict.fromkeys(target for _, target in far))
    far10 = [next(locations) for _ in range(10)]
    return {'minus1': [minus], 'plus1': [plus], 'far1': far10[:1], 'far5': far10[:5], 'far10': far10}

# read the bitcode and write the decoy files
if __name__ == '__main__':
    project = Path(sys.argv[1]).resolve()
    bc = next(project.glob('*.bc'))
    with tempfile.TemporaryDirectory() as directory:
        ll = Path(directory) / 'target.ll'
        subprocess.run(['llvm-dis', str(bc), '-o', str(ll)], check=True)
        data = read_depths(ll)
    depth, excluded = ground_truth(data, read_targets(project / 'cstest.txt'))
    targets = select_targets(data, depth, excluded)
    for name, locations in targets.items():
        (project / f'{name}.txt').write_text('\n'.join(locations) + '\n')
    print(f'GT depth: {depth}')
