#!/usr/bin/env bash
set -eu
dir="${EPISODES_DIR:-$HOME/stickman-episodes}"
exec "${PYTHON:-python3}" "$(dirname "$0")/episode.py" new "$dir/${1:?provide an episode name}"
