#!/bin/bash
# Word Processor release checks, run on the build PC itself (Ubuntu 24.04; releases are 24.04 only).
# Everything is found relative to this checkout; nothing needs root, a chroot or /srv.
#
#   tools/release.sh                   engine build and tests, source UI tests, Word parity,
#                                      command walk, rename, themes, then the .deb
#   INSTALLED_ONLY=1 tools/release.sh  the installed tests, once the candidate .deb is installed
#
# Not run here, because it needs root or a separate machine:
#   * installing the candidate (over the last folio-page, and cleanly): install it yourself,
#     then run INSTALLED_ONLY=1;
#   * X4-05 (the suite's tools/compare-release.sh) still installs both debs in a 22.04 chroot
#     (MACHINE, default /srv/jammy). It runs only when that machine exists, or with X405=1;
#   * the Wayland pass (the suite's tests/wl.sh) ran inside the old 24.04 chroot; not ported.
# Settings: SD/XD = X displays for the source and installed stages (a private Xvfb is started on
# each and stopped at the end), OUT = where the .deb goes, LOGS = where the logs go,
# SUITE = the suite checkout (default: next to this one).
set -u
W=$(cd "$(dirname "$0")/.." && pwd)
. "$(dirname "$0")/no-print.sh"    # tests never reach a real printer
OUT=${OUT:-$(cd "$W/.." && pwd)/build}
LOGS=${LOGS:-$OUT/writer_release_logs}; mkdir -p "$LOGS"
SUITE=${SUITE:-$(cd "$W/.." && pwd)/suite}
SD=${SD:-98}; XD=${XD:-99}
# cargo may live outside PATH (the distro's versioned Rust packages put it in /usr/lib/rust-*/bin)
command -v cargo >/dev/null || for d in /usr/lib/rust-*/bin "$HOME/.cargo/bin"; do
  [ -x "$d/cargo" ] && PATH="$d:$PATH"; done
export PATH

# Our own displays, started fresh: a server left behind by an earlier run answers but still holds
# that run's windows, and synthetic keystrokes then land in the wrong one. Only servers this
# script started are stopped.
STARTED=()
answers() { DISPLAY=:$1 xdpyinfo >/dev/null 2>&1; }
own() {
  local d
  for d in "$@"; do
    if answers "$d"; then echo "display :$d is already in use; pick another (SD=/XD=)"; exit 1; fi
    rm -f /tmp/.X$d-lock /tmp/.X11-unix/X$d 2>/dev/null
    Xvfb :$d -screen 0 1600x1000x24 -nolisten tcp </dev/null >/dev/null 2>&1 &
    STARTED+=($!)
  done
  for d in "$@"; do
    for _i in $(seq 30); do answers "$d" && break; sleep 0.5; done
    answers "$d" || { echo "display :$d would not start"; exit 1; }
  done
}
trap '[ ${#STARTED[@]} -gt 0 ] && kill "${STARTED[@]}" 2>/dev/null' EXIT
quiet() {  # keep lines that aren't a clean result; count the clean ones
  awk '/ rc=0 pass=[1-9][0-9]* fail=0 err=0( done=1)?$/ || / rc=0 pass=0 fail=0 err=0 done=1$/ || /^theme [a-z]+ rc=0 0 problems/ {ok++; next} / rc=/ {bad++} {print} END {printf "  (%d clean, %d not)\n", ok, bad}'
}

if [ -n "${INSTALLED_ONLY:-}" ]; then
  V=$(sed -n 's/^VERSION *= *"\(.*\)"/\1/p' "$W/app/bpss_writer/__init__.py")
  HAVE=$(dpkg-query -W -f='${Version}' bpss-writer 2>/dev/null)
  [ "$HAVE" = "$V" ] || { echo "bpss-writer $V is not installed (found '${HAVE:-none}')"; exit 1; }
  own "$XD"
  echo "== installed tests"
  FW="$W" DISPLAY=:$XD bash "$W/tools/run_installed_tests.sh" 2>&1 | grep -v "^--- failures$" | quiet
  exit 0
fi

own "$SD"
echo "== engine: built fresh, so the package cannot ship an older one"
(cd "$W/core" && ./build-jammy.sh 2>&1 | grep -E '^error|Finished' -A7 | tail -20)
[ -f "$W/core/target/release/libbpss_core.so" ] || exit 1
echo "== engine tests"
(cd "$W/core" && cargo test 2>&1 | grep -E '^test result|FAILED|panicked|^error')
if [ -z "${SKIP_SOURCE:-}" ]; then
  export FW="$W" DISPLAY=:$SD
  echo "== native (source)"; bash "$W/tools/run_native_tests.sh" 2>&1 | quiet
  echo "== word parity (source)"; bash "$W/tools/run_word_tests.sh" 2>&1 | quiet
  echo "== command walk"
  (cd "$W"; BPSS_ENGINE=native BPSS_SHARE="$W/share" BPSS_TEST_SCRIPT="$W/tests/native_command_walk.py" PYTHONPATH=app \
     timeout 1500 python3 -m bpss_writer > "$LOGS/walk.out" 2>&1
   echo "walk rc=$? done=$(grep -c '^DONE' "$LOGS/walk.out") tracebacks=$(grep -c Traceback "$LOGS/walk.out")")
  echo "== rename (BPSS)"; (cd "$W"; PYTHONPATH=app python3 tests/rename_test.py | tail -1)
  echo "== themes (source)"; bash "$W/tools/run_theme_audit.sh"
  unset FW
fi
echo "== deb"
OUT="$OUT" NO_CORE=1 bash "$W/build-deb.sh" > "$LOGS/build.log" 2>&1
# build-deb.sh rewrites the Normal templates with new zip bytes but the same XML: keep the committed ones
git -C "$W" checkout -- share/templates/Normal-A4.docx share/templates/Normal-Letter.docx 2>/dev/null
NEW=$(grep "/bpss-writer_.*\.deb$" "$LOGS/build.log" | tail -1)
[ -f "$NEW" ] || { echo "build failed"; tail -20 "$LOGS/build.log"; exit 1; }
ls -la "$NEW"
echo "== X4-05: against the app it replaces"
if [ -n "${X405:-}" ] || [ -d "${MACHINE:-/srv/jammy}" ]; then
  OLD_SRC=${OLD_SRC:-} bash "$SUITE/tools/compare-release.sh" bpss-writer "$W" "$NEW" ${PREV:-} || \
    echo "X4-05 FAILED: this candidate shows less than the app it replaces"
else
  echo "not run: compare-release.sh still needs its 22.04 chroot (${MACHINE:-/srv/jammy})"
fi
echo "== next: install $NEW, then run INSTALLED_ONLY=1 $W/tools/release.sh"
