"""提交前檢查：有沒有金鑰、.env、不該進 repo 的檔案。

用法：python tools/check.py
- 掃 `git ls-files` 列出的每個檔（含還沒 commit 但已 git add 的）
- 找常見金鑰格式、私鑰、.env 檔
- 只允許 ALLOWED 裡列出的資料夾與副檔名，避免把影片、客戶資料誤推上去
fork 之後如果要加新資料夾，記得改 ALLOWED。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ALLOWED_DIRS = {"", "factory", "prompts", "styles", "examples/demo", "tests", "tools",
                "docs", ".github/workflows"}
ALLOWED_EXT = {".py", ".md", ".json", ".txt", ".yml", ".example", ""}

SECRET_PATTERNS = {
    "Anthropic 金鑰": r"sk-ant-[A-Za-z0-9_\-]{20,}",
    "OpenAI 金鑰": r"sk-(proj-)?[A-Za-z0-9]{32,}",
    "Google 金鑰": r"AIza[0-9A-Za-z_\-]{35}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{36,}",
    "AWS 金鑰": r"AKIA[0-9A-Z]{16}",
    "Slack token": r"xox[baprs]-[A-Za-z0-9-]{10,}",
    "私鑰": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "JWT": r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    "寫死的金鑰": r"(?i)(api[_-]?key|secret|token|password)\s*[=:]\s*['\"][^'\"\s]{16,}['\"]",
}


def tracked_files() -> list[str]:
    # -z：中文檔名不會被加引號跳脫
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    return sorted({f for f in out.stdout.split("\0") if f})


def main() -> int:
    problems: list[str] = []
    files = tracked_files()
    for rel in files:
        path = Path(rel)
        name = path.name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            problems.append(f"{rel}：.env 檔不能進 repo")
        folder = path.parent.as_posix() if path.parent.as_posix() != "." else ""
        if folder not in ALLOWED_DIRS:
            problems.append(f"{rel}：不在允許的資料夾（改 tools/check.py 的 ALLOWED_DIRS）")
        if path.suffix not in ALLOWED_EXT and name not in {".gitignore", ".gitattributes", "LICENSE"}:
            problems.append(f"{rel}：不允許的副檔名 {path.suffix}")
        try:
            text = (ROOT / rel).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        if rel == "tools/check.py":
            continue  # 這支檔案本身寫著各種格式，略過
        for label, pattern in SECRET_PATTERNS.items():
            for match in re.finditer(pattern, text):
                line_no = text.count("\n", 0, match.start()) + 1
                problems.append(f"{rel}:{line_no}：疑似{label}")

    if problems:
        print("檢查沒通過：")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"檢查通過：{len(files)} 個檔案，沒有發現金鑰或不該上傳的檔")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
