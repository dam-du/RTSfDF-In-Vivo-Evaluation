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

echo "Building libpng with aflgo... AAH001"
DOCKER_BUILDKIT=1 FUZZER=aflgo TARGET=libpng BUG=AAH001 ISAN=1 ./build.sh
echo "aflgo AAH001 build finished successfully."
echo "Building libpng with aflgo... AAH002"
DOCKER_BUILDKIT=1 FUZZER=aflgo TARGET=libpng BUG=AAH002 ISAN=1 ./build.sh
echo "aflgo AAH002 build finished successfully."
echo "Building libpng with aflgo... AAH003"
DOCKER_BUILDKIT=1 FUZZER=aflgo TARGET=libpng BUG=AAH003 ISAN=1 ./build.sh
echo "aflgo AAH003 build finished successfully."
echo "Building libpng with aflgo... AAH004"
DOCKER_BUILDKIT=1 FUZZER=aflgo TARGET=libpng BUG=AAH004 ISAN=1 ./build.sh
echo "aflgo AAH004 build finished successfully."
echo "Building libpng with aflgo... AAH005"
DOCKER_BUILDKIT=1 FUZZER=aflgo TARGET=libpng BUG=AAH005 ISAN=1 ./build.sh
echo "aflgo AAH005 build finished successfully."
echo "Building libpng with aflgo... AAH007"
DOCKER_BUILDKIT=1 FUZZER=aflgo TARGET=libpng BUG=AAH007 ISAN=1 ./build.sh
echo "aflgo AAH007 build finished successfully."
echo "Building libpng with aflgo... AAH008"
DOCKER_BUILDKIT=1 FUZZER=aflgo TARGET=libpng BUG=AAH008 ISAN=1 ./build.sh
echo "aflgo AAH008 build finished successfully."

echo "Building libpng with beacon... AAH001"
DOCKER_BUILDKIT=1 FUZZER=beacon TARGET=libpng BUG=AAH001 ISAN=1 ./build.sh
echo "beacon AAH001 build finished successfully."
echo "Building libpng with beacon... AAH002"
DOCKER_BUILDKIT=1 FUZZER=beacon TARGET=libpng BUG=AAH002 ISAN=1 ./build.sh
echo "beacon AAH002 build finished successfully."
echo "Building libpng with beacon... AAH003"
DOCKER_BUILDKIT=1 FUZZER=beacon TARGET=libpng BUG=AAH003 ISAN=1 ./build.sh
echo "beacon AAH003 build finished successfully."
echo "Building libpng with beacon... AAH004"
DOCKER_BUILDKIT=1 FUZZER=beacon TARGET=libpng BUG=AAH004 ISAN=1 ./build.sh
echo "beacon AAH004 build finished successfully."
echo "Building libpng with beacon... AAH005"
DOCKER_BUILDKIT=1 FUZZER=beacon TARGET=libpng BUG=AAH005 ISAN=1 ./build.sh
echo "beacon AAH005 build finished successfully."
echo "Building libpng with beacon... AAH007"
DOCKER_BUILDKIT=1 FUZZER=beacon TARGET=libpng BUG=AAH007 ISAN=1 ./build.sh
echo "beacon AAH007 build finished successfully."
echo "Building libpng with beacon... AAH008"
DOCKER_BUILDKIT=1 FUZZER=beacon TARGET=libpng BUG=AAH008 ISAN=1 ./build.sh
echo "beacon AAH008 build finished successfully."

echo "Building libpng with titan... AAH001"
DOCKER_BUILDKIT=1 FUZZER=titan TARGET=libpng BUG=AAH001 ISAN=1 ./build.sh
echo "titan AAH001 build finished successfully."
echo "Building libpng with titan... AAH002"
DOCKER_BUILDKIT=1 FUZZER=titan TARGET=libpng BUG=AAH002 ISAN=1 ./build.sh
echo "titan AAH002 build finished successfully."
echo "Building libpng with titan... AAH003"
DOCKER_BUILDKIT=1 FUZZER=titan TARGET=libpng BUG=AAH003 ISAN=1 ./build.sh
echo "titan AAH003 build finished successfully."
echo "Building libpng with titan... AAH004"
DOCKER_BUILDKIT=1 FUZZER=titan TARGET=libpng BUG=AAH004 ISAN=1 ./build.sh
echo "titan AAH004 build finished successfully."
echo "Building libpng with titan... AAH005"
DOCKER_BUILDKIT=1 FUZZER=titan TARGET=libpng BUG=AAH005 ISAN=1 ./build.sh
echo "titan AAH005 build finished successfully."
echo "Building libpng with titan... AAH007"
DOCKER_BUILDKIT=1 FUZZER=titan TARGET=libpng BUG=AAH007 ISAN=1 ./build.sh
echo "titan AAH007 build finished successfully."
echo "Building libpng with titan... AAH008"
DOCKER_BUILDKIT=1 FUZZER=titan TARGET=libpng BUG=AAH008 ISAN=1 ./build.sh
echo "titan AAH008 build finished successfully."

echo "All builds completed successfully."
