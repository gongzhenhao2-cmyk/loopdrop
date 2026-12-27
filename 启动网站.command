#!/bin/zsh
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/.deps"
python3 -c 'import imageio_ffmpeg' 2>/dev/null || python3 -m pip install -t "$PYTHONPATH" imageio-ffmpeg==0.6.0 || exit 1
exec python3 server.py --open
