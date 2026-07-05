#!/bin/bash
# set -e
set -x
##
# Pre-requirements:
# - env FUZZER: path to fuzzer work dir
# - env TARGET: path to target work dir
# - env MAGMA: path to Magma support files
# - env PROGRAM: name of program to run (should be found in $OUT)
# - env OUT: path to directory where artifacts are stored
# - env CFLAGS and CXXFLAGS must be set to link against Magma instrumentation
##

export LIBS="$LIBS -l:driver.o -lstdc++"

"$MAGMA/build.sh"

# replace the build scripts for specific targets
(
	if [[ $TARGET = *sqlite3* ]]; then
		cp $FUZZER/build_targets/sqlite3.sh $TARGET/build.sh
	fi
)

(
	echo -e "## Build by wllvm"
	export PATH="/usr/local/bin:$PATH"
	export CC="wllvm"
	export CXX="wllvm++"
	export LLVM_COMPILER=clang

	"$TARGET/build.sh"
)

(
	echo "## Get Target"
	if [[ $TARGET = *sqlite3* ]]; then
		pushd $TARGET/work
	else
		pushd $TARGET/repo
	fi
	echo "targets (BUG='${BUG:-ALL}')"
	if [ -z "$BUG" ] || [ "$BUG" = "ALL" ]; then
		grep -nr MAGMA_LOG | grep -v ".orig:" | grep -v "Binary file" \
			| cut -f1,2 -d':' > $OUT/cstest.txt
	else
		grep -nr MAGMA_LOG | grep -v ".orig:" | grep -v "Binary file" \
			| grep -w "$BUG" | cut -f1,2 -d':' > $OUT/cstest.txt
	fi
	cat $OUT/cstest.txt
)

# empty-target guard (outside the subshell so exit actually stops the script)
if [ ! -s "$OUT/cstest.txt" ]; then
	echo "[!] cstest.txt EMPTY — no MAGMA_LOG matched BUG='$BUG'"
	exit 1
fi

(
	echo "## Build by Beacon"
	cd "$OUT"
	source "$TARGET/configrc"
	for p in "${PROGRAMS[@]}"; do (
		folder=$OUT/output-$p
		if [ ! -d $folder ]; then
			mkdir $folder
		fi
		cd $folder
		mv ../$p .
		extract-bc "./$p"

		# Beacon was designed for a single (file:line) target per binary, while
		# Magma typically has many bugs per program. We pass the full cstest.txt
		# anyway; precondInfer iterates over the entries it finds. If you need
		# stricter, per-bug Beacon runs, split cstest.txt and loop over lines
		# (one binary per bug). --join-bound=5 matches the Beacon README default.
		echo "[+] precondInfer"
		$FUZZER/repo/prototype/precondInfer $p.bc \
			--target-file=../cstest.txt \
			--join-bound=5 > log_precond.txt 2>&1

		# Beacon's Ins takes -blocks=<reachable BBs> and -load=<range_res.txt>.
		# If you hit AFL "no instrumentation" errors (Beacon FAQ #2 — falsely
		# pruned paths due to missing lib/system function specs), drop -blocks
		# to disable pruning while keeping AFL coverage tracing.
		echo "[+] Ins"
		$FUZZER/repo/prototype/Ins \
			-output=$folder/fuzz.bc \
			-blocks=$folder/bbreaches.txt \
			-afl \
			-log=$folder/log_Ins.txt \
			-load=$folder/range_res.txt \
			$folder/transed.bc

		echo "[+] Compile"
		export CC=clang; export CXX=clang++;
		input_bc=$folder/fuzz.bc
		output_bin=$OUT/$p
		afl_llvm_rt=$FUZZER/repo/prototype/afl-llvm-rt.o
		export BUILD_BC_LIBS="$LIBS -lrt"
		pushd "$TARGET/repo"
		if [[ $TARGET = *libpng* ]]; then
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS .libs/libpng16.a -lz -lm
		elif [[ $TARGET = *libsndfile* ]]; then
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS -lmp3lame -lmpg123 -lFLAC -lvorbis -lvorbisenc -lopus -logg -lm
		elif [[ $TARGET = *libtiff* ]]; then
			WORK="$TARGET/work"
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS $WORK/lib/libtiffxx.a $WORK/lib/libtiff.a -lm -lz -ljpeg -Wl,-Bstatic -llzma -Wl,-Bdynamic
		elif [[ $TARGET = *libxml2* ]]; then
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS .libs/libxml2.a -lz -llzma -lm
		elif [[ $TARGET = *lua* ]]; then
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS $TARGET/repo/liblua.a -DLUA_USE_LINUX -DLUA_USE_READLINE -lreadline -lm -ldl
		elif [[ $TARGET = *openssl* ]]; then
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS -lpthread ./libcrypto.a ./libssl.a
		elif [[ $TARGET = *php* ]]; then
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS -lstdc++ -lpthread -lboost_fiber -lboost_context
		elif [[ $TARGET = *poppler* ]]; then
			WORK="$TARGET/work"
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS -I"$WORK/poppler/cpp" -I"$TARGET/repo/cpp" \
			"$WORK/poppler/cpp/libpoppler-cpp.a" "$WORK/poppler/libpoppler.a" "$WORK/lib/libfreetype.a" -lz -llzma -ljpeg -lz -lopenjp2 -lpng -ltiff -llcms2 -lm -lpthread -pthread
		elif [[ $TARGET = *sqlite3* ]]; then
			WORK="$TARGET/work"
			$CXX $CXXFLAGS -std=c++11 -I. $input_bc -o $output_bin $afl_llvm_rt $LDFLAGS $BUILD_BC_LIBS $WORK/.libs/libsqlite3.a -lpthread -pthread -ldl -lm -lz
		else
			echo "Could not support this target $TARGET"
		fi
		popd
	)
	done
)
