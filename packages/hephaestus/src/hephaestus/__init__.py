import sys

# Stage messages use symbols such as "▶". Windows gives a pipe or log file a legacy code page
# that can't encode them, which would end the run with UnicodeEncodeError.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
