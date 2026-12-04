#!/usr/bin/env bash

# If no decoy yet then run following:
# python3 generate_targets.py libpng003


# to reproduce thesis results:
for target in libpng003 libtiff007 libtiff014 libsndfile017 libxml2017; do
    for variant in far1 far5 far10 minus1 plus1; do
        cp -r "../../targets/$target" "../../targets/${target}${variant}"
        filename="${variant}.txt"
        cp "$target/$filename" "../../targets/${target}${variant}/"
    done
done

# _archive notes:
# not needed anymore -> decoy is ready in folder -> can be run directly
# for t in libpng003 libtiff007 libtiff014 libsndfile017 libxml2017; do
#   FUZZER=titan TARGET=$t CANARY_MODE=1 ./build.sh
# done
# llvm-dis libpng_read_fuzzer.bc -o target.ll
# opt -dot-callgraph -disable-output libpng_read_fuzzer.bc

# PNG003: # pngrutil.c:992
# docker run -it --entrypoint /bin/bash magma/titan/libpng003
# find / -name "*.bc" 2>/dev/null
