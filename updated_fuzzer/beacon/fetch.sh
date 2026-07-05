#!/bin/bash
set -e

##
# Pre-requirements:
# - env FUZZER: path to fuzzer work dir
##

# The Beacon repo (cloned from https://github.com/5hadowblad3/Beacon_artifact)
# should already be vendored at $FUZZER/repo. The binaries it produces should
# live under $FUZZER/repo/prototype/ (precondInfer, Ins, afl-fuzz, afl-llvm-rt.o),
# mirroring the layout used by the Titan plugin.