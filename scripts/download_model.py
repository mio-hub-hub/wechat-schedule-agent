#!/usr/bin/env python3
"""从 GitHub Releases 自动下载并合并 qwen3.5-4b-wechat-schedule-Q8_0.gguf 分卷（零第三方依赖）。"""

from __future__ import annotations

import os
import sys
import urllib.request
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = KIT_ROOT / "model"
TARGET_GGUF = MODEL_DIR / "qwen3.5-4b-wechat-schedule-Q8_0.gguf"

# 发布后自动替换为实际仓库与 Release Tag
GITHUB_REPO = os.getenv("WECHAT_SCHEDULE_GITHUB_REPO", "mio-hub-hub/wechat-schedule-agent")
RELEASE_TAG = os.getenv("WECHAT_SCHEDULE_RELEASE_TAG", "v1.0.0")
PARTS = [
    "qwen3.5-4b-wechat-schedule-Q8_0.gguf.part1",
    "qwen3.5-4b-wechat-schedule-Q8_0.gguf.part2",
    "qwen3.5-4b-wechat-schedule-Q8_0.gguf.part3",
]


def download_file(url: str, dest: Path) -> None:
    print(f"正在下载 {dest.name} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "wechat-schedule-installer"})
    with urllib.request.urlopen(req, timeout=600) as resp, open(dest, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total:
                pct = done / total * 100
                print(f"\r  {dest.name}: {done / 1024**2:.1f} / {total / 1024**2:.1f} MB ({pct:.1f}%)", end="", flush=True)
    print()


def main() -> int:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    if TARGET_GGUF.exists() and TARGET_GGUF.stat().st_size > 4 * 1024**3:
        print(f"[OK] 模型权重已存在: {TARGET_GGUF}")
        return 0

    if "<YOUR_GITHUB_USER>" in GITHUB_REPO:
        print("[ERR] 请先设置环境变量 WECHAT_SCHEDULE_GITHUB_REPO=<user>/<repo>")
        return 1

    base_url = f"https://github.com/{GITHUB_REPO}/releases/download/{RELEASE_TAG}"
    part_paths: list[Path] = []
    for name in PARTS:
        p = MODEL_DIR / name
        part_paths.append(p)
        if not p.exists():
            download_file(f"{base_url}/{name}", p)

    print(f"正在合并分卷到 {TARGET_GGUF.name} ...")
    with open(TARGET_GGUF, "wb") as out:
        for p in part_paths:
            with open(p, "rb") as src:
                while True:
                    buf = src.read(8 * 1024 * 1024)
                    if not buf:
                        break
                    out.write(buf)
            p.unlink(missing_ok=True)

    print(f"[OK] 合并完成: {TARGET_GGUF} ({TARGET_GGUF.stat().st_size / 1024**3:.2f} GB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
