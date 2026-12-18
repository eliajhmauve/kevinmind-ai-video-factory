"""共用小工具：讀 .env、找 ffmpeg、跑指令。"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path | None = None) -> None:
    """讀 repo 根目錄的 .env（只補還沒設的環境變數，不覆蓋）。"""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def need(tool: str) -> str:
    """找外部程式（ffmpeg / ffprobe），找不到就給清楚的錯誤。"""
    found = shutil.which(tool)
    if not found:
        raise SystemExit(f"找不到 {tool}。請先安裝 FFmpeg，並確認 `{tool} -version` 能跑。")
    return found


def run(cmd: list[str], cwd: Path | None = None) -> str:
    """跑指令；失敗時只印最後幾行錯誤。"""
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-8:])
        raise SystemExit(f"指令失敗：{Path(cmd[0]).name}\n{tail}")
    return proc.stdout


def media_duration(path: Path) -> float:
    out = run([need("ffprobe"), "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())
