#!/bin/bash
set -euo pipefail

##
# Pre-requirements:
# - env FUZZER: path to fuzzer work dir
#
# AFLGo master requires an LLVM 11 toolchain WITH the gold plugin (for -flto).
# This is the heavy part of the build (~45-90 min on first run). It reproduces
# the top half of aflgo/build.sh, but runs as root inside the Docker build so
# we drop the sudo wrapper. The AFLGo components themselves are compiled later,
# as the unprivileged 'magma' user, in build.sh.
##

export DEBIAN_FRONTEND=noninteractive
export LC_ALL=C

apt-get update
apt-get install -y build-essential make cmake ninja-build git \
    binutils-gold binutils-dev curl wget python3 \
    python3-dev python3-pip pkg-config autoconf automake libtool-bin gawk \
    libboost-all-dev

# ---- Build & install LLVM 11.0.0 (clang + compiler-rt) with gold support ----
mkdir -p /opt/llvm-src && cd /opt/llvm-src
for comp in llvm clang compiler-rt; do
    wget -q -O "$comp-11.0.0.src.tar.xz" \
        "https://github.com/llvm/llvm-project/releases/download/llvmorg-11.0.0/$comp-11.0.0.src.tar.xz"
    tar --no-same-owner -xf "$comp-11.0.0.src.tar.xz"
    mv "$comp-11.0.0.src" "$comp"
done

mkdir -p build && cd build
cmake -G "Ninja" \
    -DCMAKE_BUILD_TYPE=Release \
    -DLLVM_TARGETS_TO_BUILD="X86" \
    -DLLVM_BINUTILS_INCDIR=/usr/include \
    -DLLVM_ENABLE_PROJECTS="clang;compiler-rt" \
    -DLLVM_BUILD_TESTS=OFF \
    -DLLVM_INCLUDE_TESTS=OFF \
    -DLLVM_BUILD_BENCHMARKS=OFF \
    -DLLVM_INCLUDE_BENCHMARKS=OFF \
    ../llvm
ninja -j2
ninja install

# ---- Install LLVMgold in bfd-plugins so -fuse-ld=gold picks up LTO bitcode ----
mkdir -p /usr/lib/bfd-plugins
cp /usr/local/lib/libLTO.so   /usr/lib/bfd-plugins
cp /usr/local/lib/LLVMgold.so /usr/lib/bfd-plugins

# ---- Python deps for the distance calculator (networkx pinned by py version) ----
case "$(python3 -c 'import sys; print(sys.version_info[1])')" in
    [4]) python3 -m pip install 'networkx<2.2';;
    5)   python3 -m pip install 'networkx<2.5';;
    6)   python3 -m pip install 'networkx<2.6';;
    7)   python3 -m pip install 'networkx<2.7';;
    8)   python3 -m pip install 'networkx<=3.1';;
    *)   python3 -m pip install networkx;;
esac
python3 -m pip install pydot pydotplus
