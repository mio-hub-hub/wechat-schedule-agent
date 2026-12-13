#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KIT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODEL_DIR="${KIT_ROOT}/model"

echo "=== [1/4] 检查 Ollama 安装状态 ==="
if ! command -v ollama >/dev/null 2>&1; then
    if [[ "$(uname -s)" == "Darwin" ]]; then
        echo "检测到 macOS，尝试通过 brew 安装 Ollama..."
        brew install ollama
    else
        echo "检测到 Linux，使用官方脚本安装 Ollama..."
        curl -fsSL https://ollama.com/install.sh | sh
    fi
fi
echo "Ollama 版本: $(ollama --version)"

echo "=== [2/4] 检查并启动 Ollama 本地服务 (127.0.0.1:11434) ==="
if ! curl -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    nohup ollama serve >/tmp/ollama_serve.log 2>&1 &
    for _ in $(seq 1 15); do
        sleep 1
        if curl -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
            break
        fi
    done
fi
curl -sf http://127.0.0.1:11434/api/tags >/dev/null || { echo "无法连接 Ollama 11434 端口"; exit 1; }
echo "Ollama 服务运行正常！"

echo "=== [3/4] 检查模型权重并导入 wechat-schedule (Q8_0) ==="
if [[ ! -f "${MODEL_DIR}/qwen3.5-4b-wechat-schedule-Q8_0.gguf" ]]; then
    echo "本地未找到 GGUF 权重，正在从 GitHub Releases 自动下载并合并..."
    python3 "${SCRIPT_DIR}/download_model.py"
fi
(cd "${MODEL_DIR}" && ollama create wechat-schedule -f Modelfile)

echo "=== [4/4] 运行端到端验收测试 ==="
python3 "${SCRIPT_DIR}/verify_deploy.py"

echo ""
echo "部署全部完成！OpenAI 兼容 API: http://127.0.0.1:11434/v1  模型名: wechat-schedule"
