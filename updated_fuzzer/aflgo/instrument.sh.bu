#!/bin/bash
set -e

##
# Pre-requirements:
# - env FUZZER:  path to fuzzer work dir
# - env TARGET:  path to target work dir
# - env MAGMA:   path to Magma support files
# - env OUT:     path to directory where artifacts are stored
# - env CFLAGS / CXXFLAGS: set by Magma to link against Magma instrumentation
#
# AFLGo is compiler-wrapper based (unlike Titan/Beacon, which extract bitcode),
# so this mirrors Magma's stock afl/instrument.sh and adds AFLGo's two-pass
# distance workflow:
#   1. Build with aflgo-clang + -targets/-outdir/-flto/save-temps  -> CG + CFGs
#   2. gen_distance_fast.py                                        -> distance.cfg.txt
#   3. Rebuild with -distance                                      -> directed binary
#
# TARGETS = every Magma canary site (MAGMA_LOG), as basename:line, which is the
# form AFLGo matches against.
#
# NOTE ON MULTI-PROGRAM TARGETS (libtiff, libxml2, openssl, php, poppler):
#   Distance is generated once, for PROGRAMS[0]. Because Magma's bugs live in the
#   shared library (not the harnesses), the library BB distances are stable across
#   harnesses, so this is a sound default. For per-harness-exact directedness on
#   the secondary programs you'd build each program separately with its own
#   distance file (as Titan does via build_targets/ overrides). See README.md.
##

export AFLGO="$FUZZER/repo"
export CC="$AFLGO/instrument/aflgo-clang"
export CXX="$AFLGO/instrument/aflgo-clang++"
export LIBS="$LIBS -l:afl_driver.o -lstdc++"

TMP_DIR="$OUT/aflgo-temp"
mkdir -p "$TMP_DIR"

"$MAGMA/build.sh"

# ---- Extract target locations (Magma canary sites) ----
(
    pushd "$TARGET/repo"
    grep -rn MAGMA_LOG | cut -f1,2 -d':' | grep -v "\.orig:" | grep -v "Binary file" \
        | rev | cut -d'/' -f1 | rev | sort -u > "$TMP_DIR/BBtargets.txt"
    popd
)
if [ ! -s "$TMP_DIR/BBtargets.txt" ]; then
    echo "No targets extracted -- nothing to instrument."; exit 1
fi

# AFLGo's distance calculator asserts (splits.size()==2 in distance.bin.cc) when
# there is exactly ONE target: its callgraph.distance line comes out without a
# distance field, so the comma-split yields 1 token instead of 2. Guard against
# it by ensuring at least two target lines. Duplicating a line is a no-op for the
# resulting distances, and keeps AFLGo on its well-tested multi-target path.
# This matters for any single-target build (e.g. a Magma target with one canary
# site, or the per-bug campaign mode).
if [ "$(wc -l < "$TMP_DIR/BBtargets.txt")" -lt 2 ]; then
    echo "[!] Single target detected -- duplicating it to avoid AFLGo's single-target assertion"
    head -n 1 "$TMP_DIR/BBtargets.txt" >> "$TMP_DIR/BBtargets.txt"
fi

echo "Targets:"; cat "$TMP_DIR/BBtargets.txt"

source "$TARGET/configrc"
COPY_CFLAGS="$CFLAGS"
COPY_CXXFLAGS="$CXXFLAGS"

# ---- PASS 1: generate call graph + control-flow graphs ----
ADDITIONAL="-targets=$TMP_DIR/BBtargets.txt -outdir=$TMP_DIR -flto -fuse-ld=gold -Wl,-plugin-opt=save-temps"
export CFLAGS="$COPY_CFLAGS $ADDITIONAL"
export CXXFLAGS="$COPY_CXXFLAGS $ADDITIONAL"
"$TARGET/build.sh"

# de-duplicate the pass-emitted metadata
if [ -f "$TMP_DIR/BBnames.txt" ]; then
    rev "$TMP_DIR/BBnames.txt" | cut -d: -f2- | rev | sort -u > "$TMP_DIR/BBnames2.txt"
    mv "$TMP_DIR/BBnames2.txt" "$TMP_DIR/BBnames.txt"
fi
[ -f "$TMP_DIR/BBcalls.txt" ] && sort -u "$TMP_DIR/BBcalls.txt" -o "$TMP_DIR/BBcalls.txt"

# ---- Compute distances (representative program; see multi-program note above) ----
DIST_PROG="${PROGRAMS[0]}"
echo "[+] Generating distance for $DIST_PROG"
if ! "$AFLGO/distance/gen_distance_fast.py" "$OUT" "$TMP_DIR" "$DIST_PROG"; then
    echo "===== step1.log ====="; cat "$TMP_DIR/step1.log" || echo "(step1.log missing)"
    echo "===== step2.log ====="; cat "$TMP_DIR/step2.log" || echo "(step2.log missing)"
    echo "===== TMP_DIR listing ====="; ls -la "$TMP_DIR"
    exit 1
fi

if [ ! -s "$TMP_DIR/distance.cfg.txt" ]; then
    echo "distance.cfg.txt was not produced -- check pass-1 CFG output."; exit 1
fi

# ---- PASS 2: bake distances into the final binaries ----
ADDITIONAL="-distance=$TMP_DIR/distance.cfg.txt"
export CFLAGS="$COPY_CFLAGS $ADDITIONAL"
export CXXFLAGS="$COPY_CXXFLAGS $ADDITIONAL"
"$TARGET/build.sh"
