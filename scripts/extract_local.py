"""调用本地微调 Ollama 模型 (wechat-schedule) 从 candidates.jsonl 批量抽取日程。

输入: 同目录下的 candidates.jsonl (由 filter.py 生成)
输出: 同目录下的 extracted_tasks.json，包含:
  - tasks: 严格符合 task-schema 的去重任务列表（同时附带 due_with_time_ms 方便直接填 update_task）
  - recruit_candidates: 含问句/招募关键词且未被模型直接抽取的候选消息（供 Hanako 补建「（待确认）」任务）
  - stats: 统计摘要
"""

from __future__ import annotations

import datetime
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_PATH = os.path.join(HERE, "candidates.jsonl")
DST_PATH = os.path.join(HERE, "extracted_tasks.json")

OLLAMA_URL = os.getenv("WECHAT_SCHEDULE_API_URL", "http://127.0.0.1:11434/v1/chat/completions")
OLLAMA_BASE = re.sub(r"/v1/chat/completions/?$", "", OLLAMA_URL)
OLLAMA_MODEL = os.getenv("WECHAT_SCHEDULE_MODEL", "wechat-schedule")
AUTO_UNLOAD = os.getenv("WECHAT_SCHEDULE_AUTO_UNLOAD", "1") != "0"

# 与微调训练完全一致的 System Prompt
SYSTEM_PROMPT = (
    "你是一个精准的微信日程提取助手。请根据给定的基准日期和微信聊天记录，"
    "提取与“我”相关的新增日程或待办事项，并严格按照 JSON 格式输出 {\"tasks\": [...]}，"
    "不要输出任何额外解释。若无新增日程，输出 {\"tasks\": []}。"
)

WEEKDAYS = "一二三四五六日"
RE_WXID_PREFIX = re.compile(r"(?:^| / )wxid_[a-zA-Z0-9_-]+:\s*\n?")
RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RE_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
RE_RECRUIT = re.compile(
    r"(有无|谁能|有没有人|有能来|能来的吗|招募|志愿者|临时有.*空位|缺人|有没有同学|有人去吗)"
)
ALLOWED_KEYS = {"title", "notes", "date", "time", "priority", "estimate_minutes", "tags"}


def clean_text(raw: str) -> str:
    text = RE_WXID_PREFIX.sub(lambda m: " / " if m.group(0).startswith(" / ") else "", raw)
    return text.strip()


def parse_dt(time_str: str) -> datetime.datetime | None:
    try:
        return datetime.datetime.strptime(time_str, "%Y-%m-%d %H:%M")
    except Exception:
        return None


def to_unix_ms(date_str: str, time_str: str) -> int | None:
    """将本地东八区 YYYY-MM-DD + HH:MM 转为 Unix 毫秒时间戳。"""
    if not (RE_DATE.match(date_str) and RE_TIME.match(time_str)):
        return None
    tz_cn = datetime.timezone(datetime.timedelta(hours=8))
    dt = datetime.datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M").replace(tzinfo=tz_cn)
    return int(dt.timestamp() * 1000)


def unload_local_model() -> bool:
    """发送 keep_alive=0 立即从显存卸载模型，避免空闲时常驻占显存。"""
    try:
        req = urllib.request.Request(
            f"{OLLAMA_BASE}/api/generate",
            data=json.dumps({"model": OLLAMA_MODEL, "keep_alive": 0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
        return True
    except Exception:
        return False


def call_local_model(user_prompt: str) -> list[dict[str, Any]]:
    payload = {
        "model": OLLAMA_MODEL,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer ollama"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    raw = (data["choices"][0]["message"].get("content") or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
    start = cleaned.find("{")
    if start == -1:
        raise ValueError(f"未找到 JSON 起始符: {cleaned[:100]}")
    parsed, _ = json.JSONDecoder().raw_decode(cleaned[start:])
    tasks = parsed.get("tasks", [])
    return tasks if isinstance(tasks, list) else []


def sanitize_task(task: dict[str, Any], chat_name: str) -> dict[str, Any] | None:
    if not isinstance(task, dict):
        return None
    title = task.get("title")
    if not isinstance(title, str) or not title.strip():
        return None

    clean: dict[str, Any] = {"title": title.strip()}
    notes = task.get("notes")
    if isinstance(notes, str) and notes.strip():
        clean["notes"] = notes.strip()
    else:
        clean["notes"] = f"来自微信：{chat_name}"
    if "来自微信：" not in clean["notes"]:
        clean["notes"] = f"{clean['notes']}。来自微信：{chat_name}"

    date_val = task.get("date")
    if isinstance(date_val, str) and RE_DATE.match(date_val):
        clean["date"] = date_val
        time_val = task.get("time")
        if isinstance(time_val, str) and RE_TIME.match(time_val):
            clean["time"] = time_val
            ms = to_unix_ms(date_val, time_val)
            if ms is not None:
                clean["due_with_time_ms"] = ms

    prio = task.get("priority")
    if prio in (1, 2, 3):
        clean["priority"] = prio

    est = task.get("estimate_minutes")
    if isinstance(est, int) and est > 0:
        clean["estimate_minutes"] = est

    tags = task.get("tags")
    if isinstance(tags, list):
        valid_tags = [str(t).strip() for t in tags if str(t).strip()]
        if valid_tags:
            clean["tags"] = valid_tags

    clean["source_chat"] = chat_name
    return clean


def main() -> int:
    if not os.path.exists(SRC_PATH):
        print(json.dumps({"ok": False, "error": f"找不到 {SRC_PATH}"}, ensure_ascii=False))
        return 1

    candidates: list[dict[str, Any]] = []
    with open(SRC_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                candidates.append(json.loads(line))
            except Exception:
                continue

    # 按 (会话名, 消息日期) 分组，还原训练时的会话上下文格式
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in candidates:
        dt = parse_dt(row.get("time", ""))
        date_key = dt.strftime("%Y-%m-%d") if dt else "unknown"
        groups[(row.get("chat", "未知会话"), date_key)].append(row)

    # 按组内最高 score 降序处理
    sorted_groups = sorted(
        groups.items(),
        key=lambda kv: -max(int(r.get("score", 0)) for r in kv[1]),
    )

    all_tasks: list[dict[str, Any]] = []
    recruit_candidates: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    seen_keys: set[tuple[str, str]] = set()

    try:
        for (chat_name, date_key), rows in sorted_groups:
            rows.sort(key=lambda r: r.get("time", ""))
            is_group = any(r.get("is_group") for r in rows)
            chat_type = "群聊" if is_group else "私聊"

            dt = parse_dt(rows[0].get("time", ""))
            if dt:
                base_date_line = f"{dt.strftime('%Y-%m-%d')} 星期{WEEKDAYS[dt.weekday()]}"
            else:
                base_date_line = date_key

            log_lines: list[str] = []
            for r in rows:
                t_dt = parse_dt(r.get("time", ""))
                hhmm = t_dt.strftime("%H:%M") if t_dt else "00:00"
                sender = r.get("sender") or "成员"
                body = clean_text(r.get("text", ""))
                log_lines.append(f"[{hhmm}] {sender}：{body}")

            user_prompt = (
                f"基准日期：{base_date_line}\n"
                f"我的昵称：我\n"
                f"会话：{chat_name}（{chat_type}）\n"
                f"聊天记录：\n" + "\n".join(log_lines)
            )

            extracted: list[dict[str, Any]] = []
            try:
                raw_tasks = call_local_model(user_prompt)
                for t in raw_tasks:
                    st = sanitize_task(t, chat_name)
                    if st:
                        extracted.append(st)
            except Exception as exc:
                errors.append({"chat": chat_name, "date": date_key, "error": str(exc)})

            for st in extracted:
                dedup_key = (re.sub(r"\s+", "", st["title"]), st.get("date", ""))
                if dedup_key not in seen_keys:
                    seen_keys.add(dedup_key)
                    all_tasks.append(st)

            # 如果该组包含问句招募但模型未抽出任务，捞出给 Hanako 兜底建「（待确认）」
            if not extracted:
                for r in rows:
                    txt = clean_text(r.get("text", ""))
                    if RE_RECRUIT.search(txt):
                        recruit_candidates.append(
                            {
                                "chat": chat_name,
                                "time": r.get("time", ""),
                                "date_hint": r.get("date_hint", ""),
                                "sender": r.get("sender", ""),
                                "score": r.get("score", 0),
                                "text": txt[:500],
                            }
                        )
    finally:
        unloaded = unload_local_model() if AUTO_UNLOAD else False

    result = {
        "ok": True,
        "model": OLLAMA_MODEL,
        "model_unloaded": unloaded,
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stats": {
            "input_candidates": len(candidates),
            "grouped_sessions": len(sorted_groups),
            "extracted_tasks": len(all_tasks),
            "recruit_candidates": len(recruit_candidates),
            "errors": len(errors),
        },
        "tasks": all_tasks,
        "recruit_candidates": recruit_candidates,
        "errors": errors,
    }

    with open(DST_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(json.dumps(result["stats"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
