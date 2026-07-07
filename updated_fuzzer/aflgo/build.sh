#!/bin/bash
set -e

##
# Pre-requirements:
# - env FUZZER: path to fuzzer work dir
# - env OUT:    path to directory where artifacts are stored
# - env CXXFLAGS: set by Magma
#
# Compiles AFLGo's three components against the LLVM 11 installed in preinstall.sh
# (bottom half of aflgo/build.sh), then builds the AFL driver object.
##

if [ ! -d "$FUZZER/repo" ]; then
    echo "fetch.sh must be executed first."
    exit 1
fi

export AFLGO="$FUZZER/repo"
export CC="$(which clang)"
export CXX="$(which clang++)"
export LLVM_CONFIG="$(which llvm-config)"

pushd "$AFLGO/afl-2.57b";               make clean all;       popd
pushd "$AFLGO/instrument";              make clean all;       popd
pushd "$AFLGO/distance/distance_calculator"; cmake ./; cmake --build ./; popd

# afl_driver.o, compiled with AFLGo's afl-clang-fast++ (persistent-mode driver).
"$AFLGO/instrument/afl-clang-fast++" $CXXFLAGS -std=c++11 -c \
    "$AFLGO/afl_driver.cpp" -fPIC -o "$OUT/afl_driver.o"
