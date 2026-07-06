#!/usr/bin/env bash
set -e

git clone https://github.com/scanakci/magma.git
cd magma

git fetch
git checkout aflgo

cd ..
# rm -rf magma/fuzzers/aflgo
cp -a updated_fuzzer/* magma/fuzzers/

rm magma/tools/captain/build.sh
rm magma/tools/captain/start.sh
cp updated_captain/build.sh magma/tools/captain/
cp updated_captain/start.sh magma/tools/captain/
