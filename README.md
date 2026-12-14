# 📅 WeChat Schedule Agent (`wechat-schedule`)

> **本地微调小模型 + AI Agent 自动化：每天 15 秒从微信群聊自动提取你的日程，零云端隐私泄露、零空闲显存占用。**
>
> *Local fine-tuned `Qwen3.5-4B` (Q8_0 GGUF for Ollama) + AI Agent workflow that automatically extracts personal schedules & deadlines from WeChat chat logs into strict JSON for Super Productivity / calendar automation — with on-demand VRAM loading & auto-unloading.*

[![Base Model](https://img.shields.io/badge/Base_Model-Qwen3.5--4B-blue)](https://huggingface.co/Qwen/Qwen3.5-4B)
[![Quantization](https://img.shields.io/badge/GGUF-Q8__0_(4.17GB)-green)](#快速开始)
[![Runtime](https://img.shields.io/badge/Runtime-Ollama_OpenAI_API-black)](https://ollama.com)
[![Version](https://img.shields.io/badge/Release-v2.0.0_(3870_samples)-purple)](https://github.com/mio-hub-hub/wechat-schedule-agent/releases/tag/v2.0.0)
[![JSON Validity](https://img.shields.io/badge/JSON_Validity-100%25_(195%2F195)-brightgreen)](#评测效果)
[![Zero FPR](https://img.shields.io/badge/False_Positive_Rate-0.0%25_(0%2F130)-brightgreen)](#评测效果)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## ✨ 为什么做这个项目？

每天几十个微信群（课程群、项目群、社团群、班级群）刷屏几百条消息，重要通知（考试截止、开会时间、材料提交、活动报名）经常淹没在水聊里。
直接把几万字微信原聊天记录丢给云端大模型不仅**贵、慢、有隐私顾虑**，而且通用模型容易胡乱编造日期、夹杂 `<think>` 思考过程或漏掉 JSON 字段。

本方案采用 **「本地专精小模型抽取 + 主 Agent 编排」混合架构**：
- 🔒 **100% 本地推理**：微信聊天记录不出本机，基于 `Qwen3.5-4B` 在 **3,870 条全量终极版样本**（3,287 训练 / 388 验证 / 195 留出测试，覆盖高噪声群聊与多源负样本）上 QLoRA 微调，再无损合并回原权重并量化为 `Q8_0` GGUF。
- ⚡ **纯非思考直出 JSON**：彻底关闭 `<think>` 标签，单条会话 `0.2s ~ 1.5s` 返回严格符合 `task-schema.json` 的紧凑 JSON `{"tasks": [...]}`。
- 🧊 **按需加载、用完即卸（0 空闲显存）**：平时打游戏/办公占用 **0 MB 显存**；每天定时任务触发时自动加载（约 4.7 GB 显存），十几秒抽完后自动发送 `keep_alive: 0` 立即归还全部显存。
- 🤖 **Agent-First 一键部署**：把本仓库交给你的 AI Agent（Hanako / Antigravity / Claude Code / Cursor / OpenClaw 等），一句话即可全自动装好 Ollama + Moect + 模型并生成你的专属自动化提示词。

---

## 🏗️ 系统架构

```mermaid
flowchart LR
    A["微信客户端 (PC)"] -->|Moect 快照| B["refresh.py & filter.py\n粗筛 candidates.jsonl"]
    B --> C["extract_local.py\n按会话+基准日期拼装"]
    C <-->|"OpenAI API (localhost:11434)\n按需加载 → 跑完 keep_alive=0 卸载"| D["Ollama: wechat-schedule\nQwen3.5-4B Q8_0 (4.17 GB)"]
    C --> E["extracted_tasks.json\n含 tasks + 问句招募兜底 + Unix时间戳"]
    E --> F["主 AI Agent (Hanako 等)\n语义去重 / 补建(待确认)"]
    F --> G["Super Productivity MCP\n创建任务 + 截止/提醒时间"]
    G --> H["桌面 Notify 简短总结"]
```

---

## 📊 评测效果（v2.0.0 · 195 条留出黄金测试集）

在严格隔离、未参与训练的 **195 条高噪声微信群聊/私聊留出黄金测试集**（65 正样本 + 130 高难负样本）上，同为 `Q8_0` 非思考模式、同 `temperature=0` 实测对比：

| 评测指标 | `v1.0.0` (870 条微调) | `v2.0.0` (3,870 条全量终极版) | 核心变化 |
| :--- | :---: | :---: | :---: |
| **JSON 解析合法率** | `100.0%` (195/195) | **`100.0%` (195/195)** | 保持满分 |
| **Schema 严格合规率** | `100.0%` (195/195) | **`99.5%` (194/195)** | 稳定合规 |
| **精确率 (Precision)** | `88.2%` | **`100.0%`** | **+11.8%（零幻觉）** |
| **负样本误报率 (FPR)** | `4.6%` (6/130) | **`0.0%` (0/130)** | **误报彻底归零** |
| **有日程判定 F1** | `77.6%` (R=69.2%) | **`76.2%` (R=61.5%)** | 强防误报策略 |
| **单条平均推理耗时** | `0.73 s` | **`0.70 s`** | RTX 5060 Ti 实测 |
| **常驻显存 / 空闲显存** | `4.7 GB / 0 MB` | **`4.7 GB (运行时) / 0 MB (空闲)`** | **空闲 0 占用** |

> 注：相比 v1.0.0（42 条小测试集对比基座：JSON 合法率 `28.6% → 100.0%`，F1 `6.2% → 89.4%`），`v2.0.0` 将训练语料扩充至 4.4 倍（3,870 条），重点强化了真实微信高噪声群聊的抗干扰能力，在 130 条高难负样本上实现了 **0 误报**。

---

## 🚀 快速开始

### 方式一：交给你的 AI Agent 一键部署（最推荐）

1. 克隆本仓库（或下载 [Releases](../../releases) 中的完整压缩包）：
   ```bash
   git clone https://github.com/mio-hub-hub/wechat-schedule-agent.git
   ```
2. 把文件夹交给你的 AI Agent（Hanako / Antigravity / Claude Code / Cursor 等），直接对它说：
   > **请阅读 `AGENT_DEPLOY.md`，帮我一键部署本地微信日程提取模型，并给我可以直接填入自动化的提示词。**

Agent 会自动完成：检测显卡 → 安装/配置 Ollama & Moect → 下载并导入 `wechat-schedule` 模型 → 运行正负样本验收 → 输出你的专属自动化提示词。

### 方式二：手动一键脚本部署

- **Windows（PowerShell）**：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\deploy_windows.ps1
  ```
- **Linux / macOS**：
  ```bash
  bash ./scripts/deploy_unix.sh
  ```

> 脚本会自动检查 `model/qwen3.5-4b-wechat-schedule-Q8_0.gguf` 是否存在；若不存在，将自动从 GitHub Releases 下载分卷并合并校验后导入 Ollama。

---

## 🔌 本地 API 调用示例（OpenAI 兼容）

部署完成后，本机 `http://127.0.0.1:11434/v1` 即提供标准 OpenAI 兼容接口：

```bash
curl http://127.0.0.1:11434/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ollama" \
  -d '{
    "model": "wechat-schedule",
    "temperature": 0,
    "messages": [
      {"role": "system", "content": "你是一个精准的微信日程提取助手。请根据给定的基准日期和微信聊天记录，提取与“我”相关的新增日程或待办事项，并严格按照 JSON 格式输出 {\"tasks\": [...]}，不要输出任何额外解释。若无新增日程，输出 {\"tasks\": []}。"},
      {"role": "user", "content": "基准日期：2026-12-13 星期日\n我的昵称：我\n会话：项目研发群（群聊）\n聊天记录：\n[10:00] 组长：@所有人 明天下午15:00在302会议室开周会，请准备好上周进度PPT。"}
    ]
  }'
```

返回结果：
```json
{"tasks":[{"title":"准备上周进度PPT","notes":"15:00在302会议室开周会，需提前准备好上周进度PPT。来自微信：项目研发群","date":"2026-12-14","time":"15:00","priority":2,"tags":["项目"]}]}
```

---

## 📁 仓库结构

```text
wechat-schedule-agent/
├── AGENT_DEPLOY.md                # AI Agent 全自动部署指南（Agent-First）
├── README.md                      # 项目说明与评测报告
├── LICENSE                        # MIT License
├── model/
│   └── Modelfile                  # Ollama 非思考模式配置（temperature=0, num_ctx=4096）
├── scripts/
│   ├── deploy_windows.ps1         # Windows 一键部署（自动拉取 Release 权重 + 导入 + 验收）
│   ├── deploy_unix.sh             # Linux / macOS 一键部署脚本
│   ├── verify_deploy.py           # 零依赖端到端验收脚本（含自动卸载显存）
│   └── extract_local.py           # 批量抽取脚本（candidates.jsonl -> extracted_tasks.json，自动卸载）
└── templates/
    ├── AUTOMATION_PROMPT.md       # Hanako / AI Agent 定时自动化完整提示词模板
    └── task-schema.json           # 输出 JSON Schema 规范
```

---

## 💡 致谢与关联生态

- 基座模型：[Qwen/Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B)
- 微调框架：[LLaMA-Factory](https://github.com/hiyouga/LLaMA-Factory)
- 本地推理：[Ollama](https://ollama.com) & [llama.cpp](https://github.com/ggml-org/llama.cpp)
- 微信本地快照：[Moect](https://github.com/mofan6/Moect)（Windows 安装包同步附于本仓库 Releases）
- 任务管理对接：[Super Productivity](https://github.com/johannesjo/super-productivity)

## 📄 License

本项目脚本与文档采用 [MIT License](LICENSE) 开源；微调权重遵循基座模型 `Qwen3.5-4B` 原有许可协议。
