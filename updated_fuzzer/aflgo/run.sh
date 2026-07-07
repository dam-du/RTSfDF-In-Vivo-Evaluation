#!/bin/bash

##
# Pre-requirements:
# - env FUZZER:  path to fuzzer work dir
# - env TARGET:  path to target work dir
# - env OUT:     path to directory where artifacts are stored
# - env SHARED:  path to directory shared with host (to store results)
# - env PROGRAM: name of program to run (should be found in $OUT)
# - env ARGS:    extra arguments to pass to the program
# - env FUZZARGS: extra arguments to pass to the fuzzer
#
# AFLGo adds two directed-scheduling flags to AFL:
#   -z exp   : exponential annealing-based power schedule
#   -c <t>   : time budget for the exploration->exploitation switch
# Tune -c to a fraction of your campaign length (here 45m for a 24h campaign).
# Override via FUZZARGS in captainrc if needed.
##

mkdir -p "$SHARED/findings"

export AFL_SKIP_CPUFREQ=1
export AFL_NO_AFFINITY=1

AFL_I_DONT_CARE_ABOUT_MISSING_CRASHES=1 "$FUZZER/repo/afl-2.57b/afl-fuzz" -m none -z exp -c 45m \
    -i "$TARGET/corpus/$PROGRAM" -o "$SHARED/findings" \
    $FUZZARGS -- "$OUT/$PROGRAM" $ARGS 2>&1
