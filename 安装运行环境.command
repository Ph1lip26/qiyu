#!/bin/zsh
set -euo pipefail
umask 077
ROOT=${0:A:h}
R="$HOME/Library/Application Support/QiyuLocal/runtime"
[[ "$(uname -m)" == arm64 ]] || { echo '请使用 Apple Silicon 原生终端。'; exit 1; }
mkdir -p "$R"/{home,tmp,models,hf}
if [[ ! -x "$R/venv/bin/python" ]]; then
  command -v python3.12 >/dev/null || { echo '请先安装 Python 3.12（arm64），然后重新运行。'; exit 1; }
  python3.12 -m venv "$R/venv"
fi
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HOME="$R/hf" TMPDIR="$R/tmp"
if ! "$R/venv/bin/python" -B -c 'from mlx_lm import load; import importlib.metadata as m; assert m.version("mlx-lm")=="0.32.2" and m.version("mlx")=="0.33.0" and m.version("transformers")=="5.27.1"' 2>/dev/null; then
  "$R/venv/bin/python" -m pip install --only-binary :all: mlx-lm==0.32.2 mlx==0.33.0 transformers==5.27.1
fi
"$R/venv/bin/python" -B "$ROOT/setup_model.py" "$R" "${1:-Qwen3.5-4B-4bit}"
echo '校验完成。请重新打开栖语。'
