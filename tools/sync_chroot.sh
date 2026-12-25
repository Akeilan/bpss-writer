#!/bin/bash
# LEGACY: needs the old /srv/jammy chroot and /home/claude tree, which no longer exist; not used by
# tools/release.sh (releases are built on the build PC, 24.04 only). Kept for reference.
# copy the Writer tree into the 22.04 build root at /tmp/fw (and /src/fwc for the engine)
set -e
R=/srv/jammy
mountpoint -q $R/proc || mount -t proc proc $R/proc
mountpoint -q $R/dev || mount --rbind /dev $R/dev
mountpoint -q $R/sys || mount --rbind /sys $R/sys
pgrep -x Xvfb >/dev/null || (Xvfb :99 -screen 0 1600x1000x24 -nolisten tcp >/dev/null 2>&1 &)
mkdir -p $R/src/fwc
rsync -a --delete --exclude target /home/claude/bpss-writer/core/ $R/src/fwc/
# the agent proxy's port changes between sessions: write it fresh for cargo
for R2 in /srv/jammy /srv/nolo /srv/noble; do
  [ -d $R2/root ] || continue
  cat > $R2/root/proxyenv.sh <<EOF
export https_proxy='${https_proxy:-}'
export HTTPS_PROXY='${HTTPS_PROXY:-}'
export no_proxy='${no_proxy:-}'
EOF
done
if [ "$1" = build ]; then
  chroot $R bash -c ". /root/cargoenv.sh; cd /src/fwc && ./build-jammy.sh 2>&1 | grep -E '^error|Finished' -A7 | tail -20"
fi
rm -rf $R/tmp/fw; mkdir -p $R/tmp/fw
cp -r /home/claude/bpss-writer/app /home/claude/bpss-writer/share /home/claude/bpss-writer/tests $R/tmp/fw/
cp $R/src/fwc/target/release/libbpss_core.so $R/tmp/fw/app/bpss_core.so
cp /home/claude/bpss-writer/tools/run_native_tests.sh $R/tmp/fw/
cp /home/claude/bpss-writer/tools/run_theme_audit.sh $R/tmp/fw/
cp /home/claude/bpss-writer/tools/run_word_tests.sh $R/tmp/fw/
