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
cp e1captainrc_aflaflpptitan experiment1/magma/tools/captain/captainrc
cp e1captainrc_directed experiment1/magma-directed/tools/captain/captainrc

cd experiment1/magma-directed

# fix for magma-directed: disable ssh and remove sudo chown
sed -i '/--ssh default/d' tools/captain/build.sh
sed -i 's/--mount=type=ssh,uid=1000,gid=1000 //' docker/Dockerfile
sed -i '/sudo chown -R/s/^/# /' tools/captain/run.sh
cd ../..

# EXPERIMENT 2
# magma with diluted titan, where we add decoy on top of the titan target
cp -r magma experiment2/magma_dilution 
cp -r e2_scripts/* experiment2/magma_dilution/tools/captain/
cp e2captainrc experiment2/magma_dilution/tools/captain/captainrc

cd experiment2/magma_dilution

# path projects so it only use targeted the programs we wanna aim -> E2
#sed -i 's/^PROGRAMS=.*/PROGRAMS=(pdf_fuzzer)/' targets/poppler/configrc
sed -i 's/^PROGRAMS=.*/PROGRAMS=(xmllint)/' targets/libxml2/configrc
sed -i 's/^PROGRAMS=.*/PROGRAMS=(tiff_read_rgba_fuzzer)/' targets/libtiff/configrc

# create folder for each targets
for pair in libpng:003 libtiff:007 libtiff:014 libsndfile:017 libxml2:017; do
    target="${pair%:*}"
    suffix="${pair#*:}"
    cp -r "targets/${target}" "targets/${target}${suffix}"
done

# remove not related bugs
for pair in libpng003:PNG003 libtiff007:TIF007 libtiff014:TIF014 libsndfile017:SND017 libxml2017:XML017; do
    target="${pair%:*}"
    patch="${pair#*:}"
    find "targets/${target}/patches/bugs" -name '*.patch' ! -name "${patch}.patch" -delete
done

cd ../..

# EXPERIMENT 3
# magma with replaced titan, where we replace the titan's target without crafted target
cp -r magma experiment3/magma_replacement
cp e3captainrc experiment3/magma_replacement/tools/captain/captainrc
cp e3_scripts/extract_functions.py experiment3/magma_replacement/tools/captain/

# remove not related bugs
find experiment3/magma_replacement/targets/libpng/patches/bugs -type f -name '*.patch' ! -name 'PNG003.patch' ! -name 'PNG007.patch' -delete
find experiment3/magma_replacement/targets/libsndfile/patches/bugs -type f -name '*.patch' ! -name 'SND005.patch' ! -name 'SND017.patch' -delete
find experiment3/magma_replacement/targets/libtiff/patches/bugs -type f -name '*.patch' ! -name 'TIF007.patch' ! -name 'TIF012.patch' ! -name 'TIF014.patch' -delete
find experiment3/magma_replacement/targets/libxml2/patches/bugs -type f -name '*.patch' ! -name 'XML017.patch' -delete
find experiment3/magma_replacement/targets/lua/patches/bugs -type f -name '*.patch' ! -name 'LUA004.patch' -delete

cd experiment3/magma_replacement/tools/captain
python3 -m venv .env
source .env/bin/activate
pip install mcpp

# titan
# titannotargets
# titanreplaced
