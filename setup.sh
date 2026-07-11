#!/usr/bin/env bash
set -e

git clone https://github.com/HexHive/magma.git
chmod +x updated_fuzzer/*/*.sh
cp -a updated_fuzzer/* magma/fuzzers/
cp -f updated_captain/* magma/tools/captain/
