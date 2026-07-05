#!/usr/bin/env bash
set -Eeuo pipefail

trap 'echo "ERROR: command failed at line $LINENO: $BASH_COMMAND" >&2' ERR

echo "Setting core pattern..."
echo core | sudo tee /proc/sys/kernel/core_pattern > /dev/null

echo "Copying libpng config..."
cp -f libpng_config_e1/configrc_all magma/targets/libpng/configrc

cd magma/tools/captain/

echo "Building libpng with aflplusplus..."
DOCKER_BUILDKIT=1 FUZZER=aflplusplus TARGET=libpng ISAN=1 ./build.sh

echo "aflplusplus build finished successfully."

echo "Building libpng with afl..."
DOCKER_BUILDKIT=1 FUZZER=afl TARGET=libpng ISAN=1 ./build.sh

echo "afl build finished successfully."

echo "All builds completed successfully."
