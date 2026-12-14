#!/bin/sh
set -eu
if ! command -v python3 >/dev/null 2>&1; then
    echo 'PENDING: install Python 3.10 or newer before running this procedure.' >&2
    exit 2
fi
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$here/homologate.py" --require-os darwin --report "${1:-native-verification.txt}"
