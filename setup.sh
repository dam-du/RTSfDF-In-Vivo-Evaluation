#!/usr/bin/env bash
set -e

git clone https://github.com/scanakci/magma.git
cd magma

git fetch
git checkout aflgo

cd ..
rm -rf magma/fuzzers/aflgo
cp updated_fuzzer/* magma/fuzzers/
