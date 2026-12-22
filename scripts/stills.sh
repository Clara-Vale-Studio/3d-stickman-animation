#!/bin/bash
# Run a stills/frames check for one episode, holding one of 2 machine-wide slots
# so many parallel builders don't swamp RAM/GPU. Usage: stills.sh <episode_dir> [film.py args...]
# e.g. stills.sh $EPISODES_DIR/1211_thin_ice --stills 0.4   |   stills.sh $D --frames 120,480 --stills 0.4
set -eu
D="$(cd "${1:?provide a folder}" && pwd)"; shift
B="${BLENDER:-blender}"
while :; do
  for s in 1 2; do
    L="${TMPDIR:-/tmp}/stickman_stills_$s.lock"
    if mkdir "$L" 2>/dev/null; then
      trap 'rmdir "$L"' EXIT
      "$B" -b --factory-startup --python-exit-code 1 -P "$D/blender/film.py" -- "$@"
      exit $?
    fi
  done
  sleep 15
done
