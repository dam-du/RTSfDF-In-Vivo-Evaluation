# Beacon — Magma v1.2.1 integration

Directed greybox fuzzer from *"BEACON: Directed Grey-Box Fuzzing with Provable
Path Pruning"* (S&P 2022). Beacon is the tool Titan's static analysis is built
on, so this integration is a near-1:1 port of the Titan integration.

## How it works
`instrument.sh` follows the exact Titan flow:
1. Build the Magma target with **wllvm** (whole-program bitcode).
2. Extract target locations = every Magma canary site (`MAGMA_LOG`) as `file:line`
   into `cstest.txt`.
3. Per program: `extract-bc` → **precondInfer** (`--target-file`, `--join-bound=5`)
   → **Ins** (`-afl -byte -blocks=…`) → link the instrumented `fuzz.bc` with
   `Fuzzer/afl-llvm-rt.o`, the Magma runtime (`magma.o`), the AFL driver
   (`driver.o`), and the target's static libs.

The only differences from Titan: Beacon is built from source (`build.sh` builds
SVF → precondInfer → Ins), uses Beacon's `Ins` flags, and runs Beacon's own
`Fuzzer/afl-fuzz` (no Titan multi-target clustering flags).

## Files
- `preinstall.sh` — LLVM 4.0 + wllvm (root)
- `fetch.sh` — clone `5hadowblad3/Beacon_artifact`
- `build.sh` — SVF + precondInfer + Ins + `driver.o`
- `instrument.sh` — per-program static analysis + instrumentation + link
- `run.sh` — launch Beacon's afl-fuzz
- `driver.cpp` — AFL driver for libFuzzer harnesses (shared with Titan)
- `build_targets/sqlite3.sh` — sqlite3 amalgamation build override
- `runonce.sh`, `findings.sh` — generic Magma hooks

## Build & run
```bash
cd tools/captain
FUZZER=beacon TARGET=libpng ./build.sh
mkdir -p ./workdir
FUZZER=beacon TARGET=libpng PROGRAM=libpng_read_fuzzer SHARED=./workdir \
    POLL=5 TIMEOUT=24h ./start.sh
```

Supports all 9 Magma targets (same set + link recipes as Titan). Beacon uses the
LLVM-4.0 toolchain; each fuzzer has its own image, so there's no clash with the
AFLGo (LLVM 11) image.
