"""呼叫大型語言模型。

三種模式（用環境變數 LLM_MODE 或 --llm 切換）：
- claude：呼叫 Anthropic Messages API，需要 ANTHROPIC_API_KEY
- manual：把提示詞寫成檔案，你貼到任何聊天 AI（Claude、ChatGPT、Gemini），再把回答存回來
- mock：不連網，回傳固定範例，用來練習與跑測試
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-5-5"


class ManualStep(Exception):
    """manual 模式：提示詞已寫好，等使用者把回答存回來。"""


def ask(prompt: str, *, mode: str, prompt_file: Path, answer_file: Path,
        mock_answer: str, max_tokens: int = 2000) -> str:
    if mode == "mock":
        return mock_answer
    if mode == "manual":
        if answer_file.exists() and answer_file.read_text(encoding="utf-8").strip():
            return answer_file.read_text(encoding="utf-8")
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text(prompt, encoding="utf-8")
        raise ManualStep(
            f"提示詞已寫到 {prompt_file}\n"
            f"把它整段貼到你常用的 AI，再把回答存成 {answer_file}，然後重跑同一個指令。")
    if mode == "claude":
        return _claude(prompt, max_tokens)
    raise SystemExit(f"不認得的 LLM 模式：{mode}（可用 claude / manual / mock）")


def _claude(prompt: str, max_tokens: int) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("沒有 ANTHROPIC_API_KEY。請寫進 .env，或改用 --llm manual。")
    body = json.dumps({
        "model": os.environ.get("CLAUDE_MODEL", DEFAULT_MODEL),
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    })
    last = ""
    for attempt in range(3):  # 連線不穩時退避重試三次
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return "".join(b.get("text", "") for b in data.get("content", []))
        except urllib.error.HTTPError as err:
            last = f"HTTP {err.code}"
            if err.code < 500 and err.code != 429:
                break
        except (urllib.error.URLError, TimeoutError) as err:
            last = str(err)
        time.sleep(2 ** attempt * 2)
    raise SystemExit(f"呼叫 Claude 失敗：{last}")
