"""Word Processor."""
import os

VERSION = "2.43.4"
APP_NAME = "Word Processor"
APP_ID = "org.bpss.Writer"
SHARE = os.environ.get("BPSS_SHARE") or (os.path.join(os.environ["BPSS_ROOT"], "share", "bpss-writer")
                                         if os.environ.get("BPSS_ROOT") else "/usr/share/bpss-writer")
