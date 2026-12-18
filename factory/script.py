"""腳本格式解析與檢查（lint）。

腳本格式（script.md）：

    # 標題
    第一句旁白，直接給結果或反差。[大字：三分鐘]
    第二句旁白。
    ...

- 第一行 `# ` 開頭是標題
- 其他每一行非空白文字 = 一段旁白（一段約 2–6 秒）
- 行內可加 `[大字：…]`，畫面中央會出現大字；不寫就只有字幕
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

TAG = re.compile(r"\[(大字)[:：]\s*([^\]]+)\]")
RULES_FILE = Path(__file__).with_name("lint_rules.json")


@dataclass
class Segment:
    text: str              # 要念的旁白（已去掉標記）
    big: str | None = None  # 畫面大字


@dataclass
class Script:
    title: str
    segments: list[Segment] = field(default_factory=list)


def parse(text: str) -> Script:
    title = ""
    segments: list[Segment] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        if line.startswith("#") or line.startswith("<!--"):
            continue
        big = None
        match = TAG.search(line)
        if match:
            big = match.group(2).strip()
        spoken = TAG.sub("", line).strip()
        if spoken:
            segments.append(Segment(spoken, big))
    if not title:
        raise ValueError("腳本缺標題：第一行要寫成 `# 標題`")
    if not segments:
        raise ValueError("腳本沒有旁白")
    return Script(title, segments)


def strip_code_fence(text: str) -> str:
    """AI 常把回答包在 ``` 裡，這裡拿掉。"""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip() + "\n"


def char_len(text: str) -> int:
    """算字數：中文一字算一，英文單字也算一。"""
    words = re.findall(r"[A-Za-z0-9]+|[^\sA-Za-z0-9，。、！？；：「」『』（）,.!?;:()\-—]", text)
    return len(words)


@dataclass
class Finding:
    level: str   # error / warn
    rule: str
    where: str
    message: str


def lint(script: Script, rules_path: Path = RULES_FILE) -> list[Finding]:
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    found: list[Finding] = []
    seg_min, seg_max = rules["segment_chars"]
    big_min, big_max = rules["big_count"]

    for i, seg in enumerate(script.segments, 1):
        where = f"第 {i} 段"
        n = char_len(seg.text)
        if n > rules["long_sentence"]:
            found.append(Finding("error", "long-sentence", where, f"{n} 字太長，拆成兩段"))
        elif not seg_min <= n <= seg_max:
            found.append(Finding("warn", "segment-length", where,
                                 f"{n} 字；建議每段 {seg_min}–{seg_max} 字"))
        if seg.big and char_len(seg.big) > rules["big_max_chars"]:
            found.append(Finding("error", "big-too-long", where,
                                 f"大字「{seg.big}」超過 {rules['big_max_chars']} 字"))
        for word_rule in rules["banned"]:
            for word in word_rule["words"]:
                if word in seg.text:
                    found.append(Finding(word_rule["level"], word_rule["id"], where,
                                         f"「{word}」：{word_rule['why']}"))

    first = script.segments[0]
    if char_len(first.text) > rules["hook_max_chars"]:
        found.append(Finding("warn", "slow-hook", "第 1 段",
                             f"開頭超過 {rules['hook_max_chars']} 字，前 3 秒還沒講到重點"))
    for opener in rules["warmup_openers"]:
        if first.text.startswith(opener):
            found.append(Finding("error", "warmup", "第 1 段", f"用「{opener}」暖場，直接講結果"))

    last = script.segments[-1].text
    for bait in rules["bait_endings"]:
        if bait in last:
            found.append(Finding("warn", "bait-ending", "最後一段",
                                 f"「{bait}」是釣互動句，改成具體的下一步"))

    bigs = sum(1 for s in script.segments if s.big)
    if not big_min <= bigs <= big_max:
        found.append(Finding("warn", "big-count", "全片",
                             f"大字有 {bigs} 張；建議 {big_min}–{big_max} 張"))

    total = sum(char_len(s.text) for s in script.segments)
    seconds = total / rules["chars_per_second"]
    lo, hi = rules["total_seconds"]
    if not lo <= seconds <= hi:
        found.append(Finding("warn", "duration", "全片",
                             f"估計 {seconds:.0f} 秒；短影片建議 {lo}–{hi} 秒"))
    return found


def format_findings(found: list[Finding]) -> str:
    if not found:
        return "檢查通過：沒有問題"
    lines = [f"[{f.level}] {f.where}｜{f.rule}｜{f.message}" for f in found]
    errors = sum(1 for f in found if f.level == "error")
    lines.append(f"共 {len(found)} 項，其中 {errors} 項必須修")
    return "\n".join(lines)
