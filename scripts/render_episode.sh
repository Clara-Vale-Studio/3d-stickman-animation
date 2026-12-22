#!/usr/bin/env bash
set -eu
exec "${PYTHON:-python3}" "$(dirname "$0")/episode.py" render "${1:?provide a folder}"
