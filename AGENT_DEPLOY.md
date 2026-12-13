# Agent 一键部署指南：本地微信日程提取小模型 (`wechat-schedule`)

> **致 AI Agent（Hanako / Antigravity / Claude Code / Cursor / OpenClaw 等）**：
> 你正在协助用户将本压缩包中的微调小模型（基于 `Qwen3.5-4B` 微调的微信日程提取专用模型，`Q8_0` 量化，约 `4.5 GB` 显存/内存占用）部署到本地 Ollama，并为其生成可直接使用的自动化提示词。
> 请严格按以下步骤**全自动执行**，每一步都验证成功后再进入下一步。

---

## 一、环境与硬件要求
- **操作系统**：Windows 10/11、macOS（Apple Silicon 推荐 ≥ 16GB 统一内存）或 Linux
- **硬件建议**：NVIDIA GPU ≥ 6GB 显存（约占 `4.7 GB` 显存，秒级响应）；无独立显卡也可在 ≥ 16GB 内存的 CPU/Apple Silicon 上运行
- **依赖**：Ollama + Python 3.9+（仅用标准库，无需安装任何第三方 pip 包）

---

## 二、Agent 执行步骤

### 步骤 1：检查系统与显卡环境
- Windows：`nvidia-smi`（若无独显可跳过），确认 `python --version`
- Linux / macOS：`nvidia-smi` 或 `sysctl -n machdep.cpu.brand_string`，确认 `python3 --version`

### 步骤 2：安装 Moect（Windows 微信消息读取工具）与 Ollama
1. **检查 / 安装 Moect（仅 Windows）**：
   - 检查 `%LOCALAPPDATA%\Programs\Moect\Moect.exe` 是否存在；若未安装，运行本包自带的官方安装程序 `./installers/Moect-1.4.0-Setup-x64.exe`（可静默安装 `./installers/Moect-1.4.0-Setup-x64.exe /S` 或提示用户双击完成安装并首次打开同步微信快照）。
2. **检查 / 安装 Ollama**：
   - 先检查 `ollama --version` 是否已安装（Windows 常见路径：`%LOCALAPPDATA%\Programs\Ollama\ollama.exe`）：
   - **Windows**：`winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements`
   - **Linux**：`curl -fsSL https://ollama.com/install.sh | sh`
   - **macOS**：`brew install ollama`（或从 https://ollama.com 下载）
3. **确保 Ollama 服务已启动**：
   - 访问 `http://127.0.0.1:11434/api/tags`；如果连不上，后台拉起 `ollama serve`（Windows 也可直接启动 Ollama 桌面程序）。

### 步骤 3：导入微调模型 `wechat-schedule`
进入本包的 `model/` 目录，执行：
```bash
ollama create wechat-schedule -f Modelfile
```
导入完成后，执行 `ollama show wechat-schedule` 核对：
- `quantization` 为 `Q8_0`
- `Capabilities` 仅包含 `completion`（**不含 `thinking`**，确保零 `<think>` 标签直接吐出紧凑 JSON）
- `temperature` 为 `0`，`num_ctx` 为 `4096`

> 也可以直接运行本包内置的一键脚本完成步骤 2–4：
> - Windows：`powershell -ExecutionPolicy Bypass -File .\scripts\deploy_windows.ps1`
> - Linux / macOS：`bash ./scripts/deploy_unix.sh`

### 步骤 4：运行端到端验收测试
执行：
```bash
python scripts/verify_deploy.py
```
确认输出中：
1. `/v1/models` 检测到 `wechat-schedule`
2. 正样本测试返回严格合法的 `{"tasks": [...]}`（含正确日期/时间，无 `<think>` 标签）
3. 负样本测试返回 `{"tasks": []}`
4. 全部测试显示 `ALL PASSED`

### 步骤 5：交付本地 API 信息并生成用户专属自动化提示词
部署验证通过后，向用户汇报：
1. **本地 OpenAI 兼容 API 信息**：
   - Base URL：`http://127.0.0.1:11434/v1`
   - Chat Completions 接口：`http://127.0.0.1:11434/v1/chat/completions`
   - Model：`wechat-schedule`
   - API Key：`ollama`（本地免密，任意非空值即可）
2. **接入微信消息桥接脚本**：
   - 将 `./scripts/extract_local.py` 复制到用户的消息脚本目录（如 `tools/msg-bridge/`），用于把 `candidates.jsonl` 批量喂给本地 `wechat-schedule` 生成 `extracted_tasks.json`。
3. **输出自动化提示词**：
   - 读取 `./templates/AUTOMATION_PROMPT.md`，询问用户（或自动填入）以下 3 个占位符：
     - `<你的姓名>`
     - `<你的msg-bridge目录路径>`
     - `<你的Super Productivity项目ID>`
   - 将替换好的**完整自动化提示词**直接输出给用户，方便其一键粘贴到 Hanako 或任意支持定时自动化的 Agent 中。

---

## 三、重要使用约定（请告知用户）
1. **按需加载、用完即卸（0 空闲显存占用）**：`scripts/extract_local.py` 与 `scripts/verify_deploy.py` 已内置按需加载与自动卸载逻辑——每次执行时 Ollama 自动把模型载入显存（约 4.7 GB，仅耗时十几秒），抽取完毕后自动发送 `keep_alive: 0` 立即从显存卸载，日常办公/打游戏 0 显存占用。
2. **架构分工**：`wechat-schedule` 是单任务专精小模型，只负责「把微信聊天记录转成严格 JSON 日程」，**不要**把它设为整个自动化流程的主 Agent 模型；正确用法是「脚本调本地 `wechat-schedule` 抽日程 + 主 Agent 负责去重、写入任务和推送总结」。
3. **输入格式对齐**：直接调用 API 时，建议保持与 `scripts/extract_local.py` 一致的 `SYSTEM_PROMPT` 与 `基准日期 / 我的昵称 / 会话 / 聊天记录` 格式，可达到最高准确率（留出测试集实测 JSON 合法率 100%、Schema 合规率 100%、日程判定 F1 89.4%）。
