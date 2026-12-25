# Sourced by the test scripts: tests can never print on a real printer. lp, lpr, lpstat, cancel
# and lpoptions are replaced by fakes first in PATH that only log their arguments
# (BPSS_PRINT_LOG, default a file in the fakes' folder) and succeed; CUPS_SERVER points
# nowhere, so GTK's print dialog and print operation reach no real CUPS either; PRINTER and
# LPDEST are unset.
if [ -z "${BPSS_NO_PRINT:-}" ]; then
  BPSS_NO_PRINT=$(mktemp -d "${TMPDIR:-/tmp}/bpss-no-print.XXXXXX")
  export BPSS_PRINT_LOG=${BPSS_PRINT_LOG:-$BPSS_NO_PRINT/print.log}
  for c in lp lpr lpstat cancel lpoptions; do
    printf '#!/bin/sh\necho "%s $*" >> "$BPSS_PRINT_LOG"\nexit 0\n' "$c" > "$BPSS_NO_PRINT/$c"
    chmod +x "$BPSS_NO_PRINT/$c"
  done
  export BPSS_NO_PRINT PATH="$BPSS_NO_PRINT:$PATH" CUPS_SERVER=/nonexistent/socket
  unset PRINTER LPDEST
fi
