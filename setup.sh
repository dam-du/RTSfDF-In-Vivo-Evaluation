#!/usr/bin/env bash

# get the current magma repo and titan
git clone https://github.com/HexHive/magma.git
git clone https://github.com/5hadowblad3/Titan.git titan
mv titan/ magma/fuzzers/

# preparing for each experiments
cp -r magma/fuzzers/titan magma/fuzzers/titandiluted
cp -r magma/fuzzers/titan magma/fuzzers/titannotarget
cp -r magma/fuzzers/titan magma/fuzzers/titanreplace

# adjust instrument.sh
patch -d magma/fuzzers/titandiluted -p1 < titan-diluted.patch
patch -d magma/fuzzers/titannotarget -p1 < titan-no-target.patch
patch -d magma/fuzzers/titanreplace -p1 < titan-replace.patch

# get the magma with aflgo. here we run only aflgo with the 5 projects we've chosen
git clone https://github.com/vusec/magma-directed

# FIX libtiff build error
sed -i '/cd "\$TARGET\/repo"/a sed -i '"'"'s/|| exit \\$retval/|| true/'"'"' autogen.sh' magma/targets/libtiff/build.sh
sed -i '/cd "\$TARGET\/repo"/a sed -i '"'"'s/|| exit \\$retval/|| true/'"'"' autogen.sh' magma-directed/targets/libtiff/build.sh

# FIX lua build error for titan
F=magma/targets/lua/build.sh
grep -q 'march=native' "$F" || sed -i '/^cd "\$TARGET\/repo"$/a sed -i '\''s/-march=native//g'\'' makefile' "$F"
F=magma-directed/targets/lua/build.sh
grep -q 'march=native' "$F" || sed -i '/^cd "\$TARGET\/repo"$/a sed -i '\''s/-march=native//g'\'' makefile' "$F"

mkdir experiment1 experiment2 experiment3

# EXPERIMENT 1
# magma only we run magma as is on all target. Here we run 5 Fuzzers: AFL, AFL++, AFLGo, Beacon, Titan
cp -r magma experiment1/magma
cp -r magma-directed experiment1/magma-directed

# copy the config data we have prepared
mv e1captainrc experiment1/magma/tools/captain/captainrc

cd experiment1/magma-directed

# fix for magma-directed: disable ssh and remove sudo chown
sed -i '/--ssh default/d' tools/captain/build.sh
sed -i 's/--mount=type=ssh,uid=1000,gid=1000 //' docker/Dockerfile
sed -i '/sudo chown -R/s/^/# /' tools/captain/run.sh
cd ../..

# EXPERIMENT 2
# magma with diluted titan, where we add decoy on top of the titan target
cp -r magma experiment2/magma_dilution 
cd experiment2/magma_dilution

# path projects so it only use targeted the programs we wanna aim -> E2
#sed -i 's/^PROGRAMS=.*/PROGRAMS=(pdf_fuzzer)/' targets/poppler/configrc
sed -i 's/^PROGRAMS=.*/PROGRAMS=(xmllint)/' targets/libxml2/configrc
sed -i 's/^PROGRAMS=.*/PROGRAMS=(tiff_read_rgba_fuzzer)/' targets/libtiff/configrc

# remove not related bugs
find targets/libxml2/patches/bugs -name '*.patch' ! -name 'XML017.patch' -delete
find targets/poppler/patches/bugs -name '*.patch' ! -name 'PDF010.patch' -delete
find targets/libsndfile/patches/bugs -name '*.patch' ! -name 'SND017.patch' -delete
find targets/libtiff/patches/bugs -name '*.patch' ! -name 'TIF014.patch' -delete
find targets/libpng/patches/bugs -name '*.patch' ! -name 'PNG007.patch' -delete
find targets/sqlite3/patches/bugs -name '*.patch' ! -name 'SQL018.patch' -delete

# prepare the targets
cp -r targets/libpng targets/libpngd00 targets/libpngd01 targets/libpngd01a targets/libpngd01b targets/libpngd05 targets/libpngd10  
cp -r targets/libsndfile targets/libsndfiled00 targets/libsndfiled01 targets/libsndfiled01a targets/libsndfiled01b targets/libsndfiled05 targets/libsndfiled10
cp -r targets/libtiff targets/libtiffd00 targets/libtiffd01 targets/libtiffd01a targets/libtiffd01b targets/libtiffd05 targets/libtiffd10
cp -r targets/libxml2 targets/libxml2d00 targets/libxml2d01 targets/libxml2d01a targets/libxml2d01b targets/libxml2d05 targets/libxml2d10
cp -r targets/sqlite3 targets/sqlite3d00 targets/sqlite3d01 targets/sqlite3d01a targets/sqlite3d01b targets/sqlite3d05 targets/sqlite3d10
cp -r targets/poppler targets/popplerd00 targets/popplerd01 targets/popplerd01a targets/popplerd01b targets/popplerd05 targets/popplerd10

# EXPERIMENT 3
# magma with replaced titan, where we replace the titan's target without crafted target
cp -r magma experiment3/magma_replacement
find experiment3/magma_replacement/targets/libpng/patches/bugs -type f -name '*.patch' ! -name 'PNG003.patch' ! -name 'PNG007.patch' -delete
find experiment3/magma_replacement/targets/libsndfile/patches/bugs -type f -name '*.patch' ! -name 'SND005.patch' ! -name 'SND017.patch' -delete
find experiment3/magma_replacement/targets/libtiff/patches/bugs -type f -name '*.patch' ! -name 'TIF007.patch' ! -name 'TIF012.patch' ! -name 'TIF014.patch' -delete
find experiment3/magma_replacement/targets/libxml2/patches/bugs -type f -name '*.patch' ! -name 'XML017.patch' -delete
find experiment3/magma_replacement/targets/lua/patches/bugs -type f -name '*.patch' ! -name 'LUA004.patch' -delete

# titan
# titannotargets
# titanreplaced