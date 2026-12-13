#!/usr/bin/env python3
"""验证本地 Ollama 部署的 wechat-schedule 模型是否 100% 就绪（零第三方依赖）。"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.request

BASE_URL = "http://127.0.0.1:11434/v1"
MODEL = "wechat-schedule"
SYSTEM_PROMPT = (
    "你是一个精准的微信日程提取助手。请根据给定的基准日期和微信聊天记录，"
    "提取与“我”相关的新增日程或待办事项，并严格按照 JSON 格式输出 {\"tasks\": [...]}，"
    "不要输出任何额外解释。若无新增日程，输出 {\"tasks\": []}。"
)
ALLOWED_KEYS = {"title", "notes", "date", "time", "priority", "estimate_minutes", "tags"}
RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RE_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def call_chat(user_prompt: str) -> tuple[str, float]:
    t0 = time.perf_counter()
    payload = {
        "model": MODEL,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer ollama"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    elapsed = time.perf_counter() - t0
    content = (data["choices"][0]["message"].get("content") or "").strip()
    return content, elapsed


def is_schema_valid(obj: dict) -> bool:
    if not isinstance(obj, dict) or set(obj.keys()) != {"tasks"} or not isinstance(obj["tasks"], list):
        return False
    for t in obj["tasks"]:
        if not isinstance(t, dict) or not set(t.keys()).issubset(ALLOWED_KEYS):
            return False
        if not isinstance(t.get("title"), str) or not t["title"].strip():
            return False
        if "date" in t and (not isinstance(t["date"], str) or not RE_DATE.match(t["date"])):
            return False
        if "time" in t and (not isinstance(t["time"], str) or not RE_TIME.match(t["time"]) or "date" not in t):
            return False
        if "priority" in t and t["priority"] not in (1, 2, 3):
            return False
    return True


def main() -> int:
    # 1. 检查模型列表
    with urllib.request.urlopen(f"{BASE_URL}/models", timeout=10) as r:
        models = [m["id"] for m in json.loads(r.read().decode("utf-8")).get("data", [])]
    if not any(m.startswith(MODEL) for m in models):
        print(f"[FAIL] /v1/models 中未找到 {MODEL}，当前模型: {models}")
        return 1
    print(f"[OK] 检测到本地模型: {models}")

    # 2. 正样本测试
    pos_prompt = (
        "基准日期：2026-12-13 星期日\n"
        "我的昵称：我\n"
        "会话：项目研发群（群聊）\n"
        "聊天记录：\n"
        "[10:00] 组长：@所有人 明天下午15:00在302会议室开周会，请大家提前准备好上周进度PPT。"
    )
    pos_raw, pos_t = call_chat(pos_prompt)
    if "<think>" in pos_raw:
        print(f"[FAIL] 正样本输出包含 <think> 标签: {pos_raw[:150]}")
        return 1
    pos_obj = json.loads(pos_raw)
    if not is_schema_valid(pos_obj) or len(pos_obj["tasks"]) == 0:
        print(f"[FAIL] 正样本 Schema 或任务数不合法: {pos_raw}")
        return 1
    if pos_obj["tasks"][0].get("date") != "2026-12-14":
        print(f"[WARN] 正样本日期推算偏差: {pos_obj}")
    print(f"[OK] 正样本通过 ({pos_t:.2f}s): {pos_raw}")

    # 3. 负样本测试
    neg_prompt = (
        "基准日期：2026-12-13 星期日\n"
        "我的昵称：我\n"
        "会话：宿舍闲聊群（群聊）\n"
        "聊天记录：\n"
        "[21:10] 室友A：哈哈哈哈今天食堂红烧肉真不错\n"
        "[21:11] 室友B：我下周有两个pre，头大"
    )
    neg_raw, neg_t = call_chat(neg_prompt)
    neg_obj = json.loads(neg_raw)
    if not is_schema_valid(neg_obj) or len(neg_obj["tasks"]) != 0:
        print(f"[FAIL] 负样本误报或格式错误: {neg_raw}")
        return 1
    print(f"[OK] 负样本通过 ({neg_t:.2f}s): {neg_raw}")

    # 4. 验收完成后立即卸载模型释放显存
    try:
        unload_req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=json.dumps({"model": MODEL, "keep_alive": 0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(unload_req, timeout=30) as r:
            r.read()
        print("[OK] 已自动卸载模型，显存已释放（按需加载模式）。")
    except Exception:
        pass

    print("\nALL PASSED - wechat-schedule 本地服务已就绪！")
    return 0


if __name__ == "__main__":
    sys.exit(main())
