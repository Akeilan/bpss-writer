#!/bin/bash
# inside the build root: every native-engine UI test; prints one line per script
# FW: the build root to test, so two runs on one machine never share files
FW=${FW:-$(cd "$(dirname "$0")/.." && pwd)}
. "$(dirname "$0")/no-print.sh"    # tests never reach a real printer
cd "$FW"
rm -f /tmp/wc_results.txt ${BPSS_TEST_LOG:-/tmp/ftest.log}
for f in ${@:-tests/native/n*.py}; do
  rm -f ${BPSS_TEST_LOG:-/tmp/ftest.log}
  DISPLAY=${DISPLAY:-:99} BPSS_TEST_LOG=${BPSS_TEST_LOG:-/tmp/ftest.log} BPSS_ENGINE=native BPSS_SHARE="$FW"/share BPSS_TEST_SCRIPT="$FW"/$f PYTHONPATH=app${EXTRA_PYTHONPATH:+:$EXTRA_PYTHONPATH} timeout 300 ${PYRUN:-python3} -m bpss_writer >/tmp/$(basename $f).out 2>&1
  echo "$(basename $f) rc=$? pass=$(grep -c ^PASS ${BPSS_TEST_LOG:-/tmp/ftest.log}) fail=$(grep -c ^FAIL ${BPSS_TEST_LOG:-/tmp/ftest.log}) err=$(grep -c '^ERROR' ${BPSS_TEST_LOG:-/tmp/ftest.log})"
  grep "^FAIL\|^ERROR" ${BPSS_TEST_LOG:-/tmp/ftest.log} | head -10 | sed "s#^#  $(basename $f): #"
done
