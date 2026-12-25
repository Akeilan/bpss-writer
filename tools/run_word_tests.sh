#!/bin/bash
# inside the build root: the Word-parity scenarios (tests/word), against its own engine.
# Builds their sample files first; prints one line per script and the failures.
# APP=installed: against the installed package (bpss-writer on PATH) instead of "$FW"/app
# FW: the build root to test, so two runs on one machine never share files
FW=${FW:-$(cd "$(dirname "$0")/.." && pwd)}
. "$(dirname "$0")/no-print.sh"    # tests never reach a real printer
cd "$FW"
if [ "$APP" = installed ]; then
  export BPSS_APP_DIR=/usr/lib/bpss-writer BPSS_TEMPLATES=/usr/share/bpss-writer/templates
else
  export BPSS_APP_DIR="$FW"/app BPSS_TEMPLATES="$FW"/share/templates
fi
PYTHONPATH=$BPSS_APP_DIR python3 tests/word/helpers/make_fixtures.py >/tmp/fixtures.log 2>&1 || cat /tmp/fixtures.log
rm -f /tmp/wc_results.txt /tmp/word_fail.txt
for f in ${@:-tests/word/[cdlrwx]*.py}; do
  case $f in */wc.py|*/wn.py) continue;; esac
  rm -f ${BPSS_TEST_LOG:-/tmp/ftest.log}
  if [ "$APP" = installed ]; then
    DISPLAY=${DISPLAY:-:99} BPSS_TEST_LOG=${BPSS_TEST_LOG:-/tmp/ftest.log} BPSS_ENGINE=native BPSS_TEST_SCRIPT="$FW"/$f timeout 300 bpss-writer >/tmp/$(basename $f).out 2>&1
  else
    DISPLAY=${DISPLAY:-:99} BPSS_TEST_LOG=${BPSS_TEST_LOG:-/tmp/ftest.log} BPSS_ENGINE=native BPSS_SHARE="$FW"/share BPSS_TEST_SCRIPT="$FW"/$f PYTHONPATH=app${EXTRA_PYTHONPATH:+:$EXTRA_PYTHONPATH} timeout 300 ${PYRUN:-python3} -m bpss_writer >/tmp/$(basename $f).out 2>&1
  fi
  echo "$(basename $f) rc=$? pass=$(grep -c ^PASS ${BPSS_TEST_LOG:-/tmp/ftest.log}) fail=$(grep -c ^FAIL ${BPSS_TEST_LOG:-/tmp/ftest.log}) err=$(grep -c '^ERROR' ${BPSS_TEST_LOG:-/tmp/ftest.log}) done=$(grep -c ALLDONE ${BPSS_TEST_LOG:-/tmp/ftest.log})"
  grep "^FAIL\|^ERROR" ${BPSS_TEST_LOG:-/tmp/ftest.log} | sed "s#^#$(basename $f): #" >> /tmp/word_fail.txt
done
echo "--- failures"
cat /tmp/word_fail.txt
