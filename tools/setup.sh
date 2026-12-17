#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .tools .run
if [[ ! -x .tools/uv ]]; then
  curl -fsSL https://github.com/astral-sh/uv/releases/download/0.13.17/uv-x86_64-unknown-linux-gnu.tar.gz |
    tar -xz -C .tools --strip-components=1
fi
[[ -d .venv ]] || .tools/uv venv .venv --python 3.11
.tools/uv pip install --python .venv/bin/python -r requirements.txt
if [[ ! -x .tools/llama/llama-server ]]; then
  mkdir -p .tools/llama
  curl -fsSL https://github.com/ggml-org/llama.cpp/releases/download/b13435/llama-b13435-bin-ubuntu-x64.tar.gz |
    tar -xz -C .tools/llama --strip-components=1
fi
if [[ ! -f .tools/planner.gguf ]]; then
  curl -fLsS --retry 2 https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf -o .tools/planner.part
  echo "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031  .tools/planner.part" | sha256sum -c -
  mv .tools/planner.{part,gguf}
fi
if [[ ${1:-} == studio ]]; then
  if [[ ! -x .tools/blender ]]; then
    (
      cd .tools
      url=https://download.blender.org/release/Blender4.5/blender-4.5.18
      curl -fsSLO "$url-linux-x64.tar.xz"
      curl -fsSL "$url.sha256" | grep linux-x64 | sha256sum -c -
      tar -xf blender-4.5.18-linux-x64.tar.xz
      ln -s blender-4.5.18-linux-x64/blender blender
    )
  fi
  if [[ ! -d .tools/blender-mcp ]]; then
    git clone https://github.com/ahujasid/blender-mcp.git .tools/blender-mcp
    git -C .tools/blender-mcp switch --detach 4cae3ff6fd797c89a04a954a27f837d7dbcebc78
  fi
  .tools/uv pip install --python .venv/bin/python .tools/blender-mcp
elif [[ ${1:-} == isaac ]]; then
  [[ -d .venv-isaac ]] || .tools/uv venv .venv-isaac --python 3.11
  .tools/uv pip install --python .venv-isaac/bin/python --index https://pypi.nvidia.com \
    --index-strategy unsafe-best-match 'isaacsim[all,extscache]==5.1.0.0' 'isaaclab==2.3.2.post1'
elif [[ ${1:-} == motion ]]; then
  [[ -d .venv-motion ]] || .tools/uv venv .venv-motion --python 3.11
  [[ -d .tools/curobo ]] || git clone --depth=1 --branch v0.9.0 https://github.com/NVlabs/curobo.git .tools/curobo
  .tools/uv pip install --python .venv-motion/bin/python '.tools/curobo[cu12]' 'torch==2.7.0' 'numpy<2'
fi
