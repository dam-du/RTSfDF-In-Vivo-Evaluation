#!/bin/bash
set -e

##
# Pre-requirements:
# - env FUZZER: path to fuzzer work dir
#
# Titan vendors its prebuilt binaries in-tree; Beacon does not, so we clone the
# artifact and build precondInfer/Ins from source in build.sh.
##

git clone https://github.com/5hadowblad3/Beacon_artifact.git "$FUZZER/repo"
git -C "$FUZZER/repo" checkout master
