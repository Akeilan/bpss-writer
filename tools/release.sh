#!/bin/bash
# Word Processor: source tests (native UI, .docx parity, command walk, rename, themes), the deb, then
# on jammy, nolo and noble IN PARALLEL (displays :99, :93, :92): installing over the last folio-page
# (which it removes), a clean install of bpss-writer alone, and the installed tests; noble adds the
# Wayland pass. One summary per machine.
set -u
W=/home/claude/bpss-writer
LOGS=${LOGS:-/home/claude/out/page_release_logs}; mkdir -p $LOGS
PREV=${PREV:-/home/claude/suite-debs/folio-page_2.40.1_amd64.deb}   # the last release under the old name
SUITE=${SUITE:-/home/claude/bpss-suite}   # the suite checkout, for X4-05 and the Wayland harness
for f in $SUITE/tools/compare-release.sh $SUITE/tests/wl.sh; do
  [ -f "$f" ] || { echo "missing $f -- is $SUITE on master?"; exit 1; }
done
[ -f "$PREV" ] || { echo "missing the upgrade fixture $PREV"; exit 1; }
/home/claude/mounts.sh
# Own the three displays outright: a server left behind by an earlier run answers but still
# holds that run's windows, and synthetic keystrokes then land in the wrong one.
answers() { chroot /srv/jammy bash -c "DISPLAY=:$1 xdpyinfo" >/dev/null 2>&1; }
own() {  # start each named display fresh, whatever was on it before
  local d
  for d in "$@"; do
    pkill -f "^Xvfb :$d " 2>/dev/null; sleep 0.3
    rm -f /tmp/.X$d-lock /tmp/.X11-unix/X$d
    setsid -f Xvfb :$d -screen 0 1600x1000x24 -nolisten tcp </dev/null >/dev/null 2>&1
  done
  for d in "$@"; do
    for _i in $(seq 30); do answers $d && break; sleep 0.5; done
    answers $d || { echo "display :$d would not start"; exit 1; }
  done
}
# The source stage gets a display of its own: it leaves windows behind, and the machine
# stage typing into one of those is what made n12/n14/n15 fail on jammy alone.
own ${SD:-98} ${XD:-99} 93 92
quiet() {  # keep lines that aren't a clean result; count the clean ones
  awk '/ rc=0 pass=[1-9][0-9]* fail=0 err=0( done=1)?$/ || / rc=0 pass=0 fail=0 err=0 done=1$/ || /^theme [a-z]+ rc=0 0 problems/ {ok++; next} / rc=/ {bad++} {print} END {printf "  (%d clean, %d not)\n", ok, bad}'
}
# the engine is built on 22.04 (its glibc), never on the host
bash $W/tools/sync_chroot.sh build || exit 1
mkdir -p $W/core/target/release; cp /srv/jammy/src/fwc/target/release/libbpss_core.so $W/core/target/release/libbpss_core.so
if [ -z "${SKIP_SOURCE:-}" ]; then
bash $W/tools/sync_chroot.sh; cp -r $W/tools /srv/jammy/tmp/fw/; mkdir -p /srv/jammy/home/claude; ln -sfn /tmp/fw /srv/jammy/home/claude/bpss-writer
echo "== native (source)"; chroot /srv/jammy bash -c "DISPLAY=:${SD:-98} bash /tmp/fw/tools/run_native_tests.sh" 2>&1 | quiet
echo "== word parity (source)"; chroot /srv/jammy bash -c "DISPLAY=:${SD:-98} bash /tmp/fw/tools/run_word_tests.sh" 2>&1 | quiet
echo "== command walk"
chroot /srv/jammy bash -c "cd /tmp/fw; DISPLAY=:${SD:-98} BPSS_ENGINE=native BPSS_SHARE=/tmp/fw/share BPSS_TEST_SCRIPT=/tmp/fw/tests/native_command_walk.py PYTHONPATH=app timeout 1500 python3 -m bpss_writer > /tmp/walk.out 2>&1; echo \"walk rc=\$? done=\$(grep -c '^DONE' /tmp/walk.out) tracebacks=\$(grep -c Traceback /tmp/walk.out)\""
echo "== rename (BPSS)"; chroot /srv/jammy bash -c "cd /tmp/fw; PYTHONPATH=app python3 tests/rename_test.py | tail -1"
echo "== themes (source)"; chroot /srv/jammy bash -c "DISPLAY=:${SD:-98} bash /tmp/fw/tools/run_theme_audit.sh"
fi
echo "== debs"
NO_CORE=1 bash $W/build-deb.sh /home/claude/out > $LOGS/build.log 2>&1
NEW=$(grep "/bpss-writer_.*\.deb$" $LOGS/build.log | tail -1)
[ -f "$NEW" ] || { echo "build failed"; tail -20 $LOGS/build.log; exit 1; }
ls -la $NEW
echo "== X4-05: against the app it replaces"
OLD_SRC=${OLD_SRC:-/home/claude/bpss-tools/old-writer} bash $SUITE/tools/compare-release.sh bpss-writer /home/claude/bpss-writer "$NEW" "$PREV" || \
  echo "X4-05 FAILED: this candidate shows less than the app it replaces"
machine() {  # root display
  local m=$1 d=$2 log=$LOGS/$(basename $1).log
  {
    mountpoint -q $m/dev/pts || mount -t devpts devpts $m/dev/pts 2>/dev/null
    cp $NEW $PREV $m/tmp/
    echo "-- upgrade from $(basename $PREV)"
    flock /home/claude/.dpkg.lock chroot $m bash -c "export DEBIAN_FRONTEND=noninteractive
      dpkg --purge --force-depends bpss bpss-writer folio-studio folio-suite folio-page folio-writer >/dev/null 2>&1
      dpkg -i /tmp/$(basename $PREV) >/dev/null 2>&1 || apt-get -y -f install >/dev/null 2>&1
      echo \"before: \$(dpkg-query -W -f='\${Package} \${Version}' folio-page 2>/dev/null)\"
      cd /tmp && apt-get install -y ./$(basename $NEW) >/tmp/up.log 2>&1 || { echo 'INSTALL OVER THE OLD ONE FAILED'; tail -5 /tmp/up.log; }
      dpkg -l bpss-writer folio-page folio-writer 2>/dev/null | grep '^ii' | awk '{print \$1,\$2,\$3}'
      echo \"bpss-writer: \$(bpss-writer --version)\"
      [ -d /usr/lib/folio-page ] && echo 'OLD /usr/lib/folio-page still there' || echo 'old package removed'
      echo '-- clean install'
      dpkg --purge bpss-writer >/dev/null 2>&1
      apt-get install -y ./$(basename $NEW) >/tmp/clean.log 2>&1 || { echo 'CLEAN INSTALL FAILED'; tail -5 /tmp/clean.log; }
      echo \"bpss-writer: \$(bpss-writer --version)\"; ls /usr/share/applications | grep -c folio | sed 's/^/old desktop ids left: /'"
    rm -rf $m/tmp/fw; mkdir -p $m/tmp/fw; cp -r $W/tests $W/tools $m/tmp/fw/
    mkdir -p $m/home/claude; ln -sfn /tmp/fw $m/home/claude/bpss-writer
    echo "-- installed tests"
    chroot $m bash -c "DISPLAY=:$d bash /tmp/fw/tools/run_installed_tests.sh" 2>&1 | grep -v "^--- failures$" | quiet
    if [ "$(basename $m)" = noble ]; then
      cp $SUITE/tests/wl.sh $m/tmp/wl.sh; chmod +x $m/tmp/wl.sh
      echo "-- Wayland"
      chroot $m bash -c "export DISPLAY=:$d; APP=installed /tmp/wl.sh bash /tmp/fw/tools/run_theme_audit.sh"
      chroot $m bash -c "export DISPLAY=:$d XTEST_DISPLAY=:$d; TESTS='tests/native/n1.py tests/native/n31.py tests/native/n37.py tests/native/n44.py tests/native/n45.py' /tmp/wl.sh bash /tmp/fw/tools/run_installed_tests.sh" 2>&1 | quiet
    fi
  } > $log 2>&1
}
own ${XD:-99} 93 92   # nothing from the source stage may still be on them
machine /srv/jammy ${XD:-99} & machine /srv/nolo 93 & machine /srv/noble 92 &
wait
for m in jammy nolo noble; do echo "== $m"; cat $LOGS/$m.log; done
