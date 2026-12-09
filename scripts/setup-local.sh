#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# uv et Python restent dans ce projet : aucune modification du Python système.
python3 -m venv .bootstrap
.bootstrap/bin/python -m pip install 'uv>=0.9,<1'
export UV_PYTHON_INSTALL_DIR="$PWD/.python"
export UV_PYTHON_BIN_DIR="$PWD/.python/bin"
export UV_CACHE_DIR="$PWD/.cache/uv"
.bootstrap/bin/uv python install 3.11
if [ ! -x .venv-podcast/bin/python ]; then
  .bootstrap/bin/uv venv --python 3.11 .venv-podcast
fi
.bootstrap/bin/uv pip install --python .venv-podcast/bin/python -r requirements-audio.txt
printf '\nInstallation terminée. Premier épisode local : .venv-podcast/bin/python scripts/generate.py --local\n'
