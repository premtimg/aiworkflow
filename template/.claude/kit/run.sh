#!/bin/sh
# Starts a hook with whatever Python this computer has: python3 (Mac, Linux), python or py (Windows).
here=$(dirname "$0")
script=$1
shift
unset GIT_DIR GIT_WORK_TREE GIT_PREFIX GIT_INDEX_FILE  # set when git starts this file, see install.py
for python in python3 python py; do
  # The Windows Store puts a fake python3 on the PATH, so ask it to do something first.
  if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
    PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 exec "$python" "$here/$script" "$@"
  fi
done
echo "WORKFLOW KIT IS OFF: Python 3.9 or newer was not found. Nothing is being guarded." >&2
exit 1
