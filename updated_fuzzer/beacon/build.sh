#!/bin/bash
set -e
set -x

##
# Pre-requirements:
# - env FUZZER: path to fuzzer work dir
# - env OUT:    path to directory where artifacts are stored
# - env CXXFLAGS: set by Magma (canary include etc.)
#
# Builds Beacon's three components (SVF -> precondInfer -> Ins), then compiles
# the AFL-style driver that turns a libFuzzer harness (LLVMFuzzerTestOneInput)
# into an afl-fuzz target. The driver is reused from Titan since Titan derives
# from Beacon and shares the afl-llvm-rt ABI.
#
# NOTE: parallelism is capped (MAKEFLAGS=-j2 / NUM_JOBS=2) because LLVM/SVF
# compiles peak at ~1.5-2 GB per process; on a 16 GB machine, -j$(nproc) can
# exhaust RAM and hang the host. Raise these if you have more memory.
##

if [ ! -d "$FUZZER/repo" ]; then
    echo "fetch.sh must be executed first."
    exit 1
fi

export BEACON="$FUZZER/repo"
export LLVM_COMPILER=clang
export LLVM_CC_NAME=clang
export LLVM_CXX_NAME=clang++
export PATH="/usr/local/bin:$PATH"
export MAKEFLAGS="-j2"

pushd "$BEACON"

# --- SVF (pinned commit, pointed at the prebuilt LLVM-4.0) ---
(
    git clone https://github.com/SVF-tools/SVF.git
    pushd SVF
    git reset --hard 3170e83b03eefc15e5a3707e5c52dc726ffcd60a
    sed -i 's#LLVMRELEASE=/home/ysui/llvm-4.0.0/llvm-4.0.0.obj#LLVMRELEASE=/usr/llvm#' build.sh
    NUM_JOBS=2 ./build.sh
    popd
)

# --- precondInfer (static analysis / path-condition inference) ---
(
    pushd precondInfer
    rm -rf build && mkdir build && pushd build
    cmake \
        -DENABLE_KLEE_ASSERTS=ON \
        -DCMAKE_BUILD_TYPE=Release \
        -DLLVM_CONFIG_BINARY=/usr/bin/llvm-config \
        -DSVF_ROOT_DIR="${BEACON}/SVF" \
        -DSVF_LIB_DIR="${BEACON}/SVF/Release-build/lib" \
        ..
    make -j2
    popd; popd
)

# --- Ins (instrumentation pass) ---
(
    pushd Ins
    rm -rf build && mkdir build && pushd build
    CXXFLAGS="-fno-rtti" cmake \
        -DLLVM_DIR=/usr/lib/cmake/llvm/ \
        -DCMAKE_BUILD_TYPE=Release \
        ..
    make -j2
    popd; popd
)

popd

# --- AFL-style driver for libFuzzer harnesses ---
LLVM_COMPILER=clang wllvm++ $CXXFLAGS -std=c++11 -c "$FUZZER/driver.cpp" -fPIC -o "$OUT/driver.o"
