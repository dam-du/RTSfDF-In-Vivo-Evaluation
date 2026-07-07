#!/bin/bash
set -e

##
# Pre-requirements:
# - env FUZZER: path to fuzzer work dir
##

if [ ! -d "$FUZZER/repo/.git" ]; then
    rm -rf "$FUZZER/repo"
    git clone https://github.com/aflgo/aflgo.git "$FUZZER/repo"
fi

# AFLGo doesn't ship an afl_driver; reuse Magma's (turns a libFuzzer harness
# into an AFL target). It gets compiled with aflgo's afl-clang-fast++ in build.sh.
cp "$FUZZER/src/afl_driver.cpp" "$FUZZER/repo/afl_driver.cpp"
