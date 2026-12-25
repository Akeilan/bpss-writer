#!/bin/bash
# Build bpss_core on Ubuntu 22.04 / Zorin 17. freetype-sys 0.21 asks pkg-config for
# FreeType >= 2.13 ("24.3.18"), but 22.04 ships 2.11 ("24.1.18"); the functions the engine
# uses are all in 2.11, so a .pc that reports the newer version lets it link to the system
# library (the module is loaded with RTLD_NOW, so a missing symbol would fail at once).
# On 24.04 (where releases are built now) FreeType is already 2.13 and the .pc is unchanged in
# effect. cargo is looked for in /usr/lib/rust-*/bin too when it is not on PATH.
set -e
command -v cargo >/dev/null || for d in /usr/lib/rust-*/bin "$HOME/.cargo/bin"; do
  [ -x "$d/cargo" ] && PATH="$d:$PATH"; done
PC=$(mktemp -d)
sed 's/^Version:.*/Version: 24.3.18/' "$(pkg-config --variable=pcfiledir freetype2)/freetype2.pc" > "$PC/freetype2.pc"
cd "$(dirname "$0")"
# The engine is published: panic messages and debug paths would otherwise carry the build
# machine's home folder (/home/<user>/.cargo/registry/..., the checkout's own path). Map them to
# neutral prefixes. The most specific prefix goes last (rustc applies the last match first).
CH="${CARGO_HOME:-$HOME/.cargo}"
REPO="$(cd .. && pwd)"
REMAP="--remap-path-prefix=$HOME=/home --remap-path-prefix=$CH=/cargo --remap-path-prefix=$REPO=/build"
export RUSTFLAGS="${RUSTFLAGS:+$RUSTFLAGS }$REMAP"
PKG_CONFIG_PATH="$PC" cargo build --release --features python "$@"
# Fail rather than ship a binary that still names the build machine's home folder.
SO=target/release/libbpss_core.so
if [ -f "$SO" ] && strings "$SO" | grep -q "$HOME/"; then
  echo "error: $SO still carries $HOME paths:" >&2
  strings "$SO" | grep "$HOME/" | head -5 >&2
  exit 1
fi
