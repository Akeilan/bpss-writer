#!/bin/bash
# The installed package (bpss-writer on PATH) under the native UI tests, the Word-parity
# scenarios and the theme audit, on a machine that has the .deb installed.
# FW: the tree holding tests/ and tools/ (default: this checkout).
FW=${FW:-$(cd "$(dirname "$0")/.." && pwd)}
. "$(dirname "$0")/no-print.sh"    # tests never reach a real printer
cd "$FW"

D=${DISPLAY:-:99}
run() {
  rm -f /tmp/ftest.log
  DISPLAY=$D BPSS_ENGINE=native BPSS_TEST_SCRIPT="$FW"/$1 timeout 300 bpss-writer >/tmp/inst_$(basename $1).out 2>&1
  echo "$(basename $1) rc=$? pass=$(grep -c ^PASS /tmp/ftest.log) fail=$(grep -c ^FAIL /tmp/ftest.log) err=$(grep -c '^ERROR' /tmp/ftest.log)"
  grep "^FAIL\|^ERROR" /tmp/ftest.log | sed "s#^#  $(basename $1): #"
}
echo "bpss-writer $(python3 -c 'import sys; sys.path.insert(0, "/usr/lib/bpss-writer"); import bpss_writer; print(bpss_writer.VERSION)')"
for f in ${TESTS:-tests/native/n*.py}; do run $f; done
if [ -z "$TESTS" ]; then
  python3 -c 'import sys; sys.path.insert(0, "/usr/lib/bpss-writer"); import bpss_core' && echo "engine loads"
  echo "-- word parity (installed)"
  APP=installed DISPLAY=$D FW="$FW" bash "$FW"/tools/run_word_tests.sh
  APP=installed DISPLAY=$D FW="$FW" bash "$FW"/tools/run_theme_audit.sh
fi
