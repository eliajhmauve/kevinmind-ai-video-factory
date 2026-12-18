"""字幕：把每段旁白切成短行，按字數比例分配時間，輸出 SRT。

規則（來自實際剪片經驗）：
- 直式影片一行最多 12 個字，不放標點
- 先在標點處斷句，句子還太長再平均切
- 一行顯示不到 0.6 秒，觀眾看不完：先跟同段鄰行借時間，借不到才併行
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .script import char_len

MAX_CHARS = 12
MIN_SECONDS = 0.6
PUNCT = "，。、！？；：,.!?;:「」『』（）()…—"
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+#'-]*|\s+|.")


@dataclass
class Cue:
    start: float
    end: float
    text: str


def _tokens(text: str) -> list[str]:
    """英文單字整個當一個 token，避免被切成兩半；空白也保留，接回去時原樣還原。"""
    return TOKEN.findall(text)


def split_line(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    phrases = [p.strip() for p in re.split(f"[{re.escape(PUNCT)}]+", text) if p.strip()]
    lines: list[str] = []
    for phrase in phrases:
        words = [t for t in _tokens(phrase) if t.strip()]
        n = len(words)
        if n <= max_chars:
            lines.append(phrase)
            continue
        pieces = -(-n // max_chars)      # 無條件進位
        size = -(-n // pieces)           # 平均分，避免最後一行只剩一兩個字
        line, count = "", 0
        for tok in _tokens(phrase):
            if tok.strip() and count == size:
                lines.append(line.strip())
                line, count = "", 0
            line += tok
            count += 1 if tok.strip() else 0
        if line.strip():
            lines.append(line.strip())
    return lines



def build_cues(segments: list[dict]) -> list[Cue]:
    cues: list[Cue] = []
    for seg in segments:
        lines = split_line(seg["text"])
        if not lines:
            continue
        weights = [max(1, char_len(line)) for line in lines]
        span = seg["end"] - seg["start"]
        t = seg["start"]
        seg_cues = []
        for line, w in zip(lines, weights):
            d = span * w / sum(weights)
            seg_cues.append(Cue(t, t + d, line))
            t += d
        cues += _merge_short(seg_cues)
    return cues


def _merge_short(cues: list[Cue]) -> list[Cue]:
    """太短的行：先跟同段的鄰行借時間；借不到才併行（併完仍不超過 12 字）。
    只在同一段旁白裡處理，不跨句借時間。"""
    cues = list(cues)
    for i, cue in enumerate(cues):
        need_more = MIN_SECONDS - (cue.end - cue.start)
        if need_more <= 0:
            continue
        for j in (i + 1, i - 1):
            if 0 <= j < len(cues) and cues[j].end - cues[j].start - need_more >= MIN_SECONDS:
                if j > i:   # 向後借：把分界往後推
                    cues[i] = Cue(cue.start, cue.end + need_more, cue.text)
                    cues[j] = Cue(cues[j].start + need_more, cues[j].end, cues[j].text)
                else:       # 向前借：把分界往前拉
                    cues[i] = Cue(cue.start - need_more, cue.end, cue.text)
                    cues[j] = Cue(cues[j].start, cues[j].end - need_more, cues[j].text)
                break
    out: list[Cue] = []
    for cue in cues:
        short = cue.end - cue.start < MIN_SECONDS
        if short and out and char_len(out[-1].text + cue.text) <= MAX_CHARS:
            out[-1] = Cue(out[-1].start, cue.end, _glue(out[-1].text, cue.text))
        else:
            out.append(cue)
    return out


def _glue(a: str, b: str) -> str:
    """併兩行：中間原本的標點拿掉，英文和英文之間補空格。"""
    if re.search(r"[A-Za-z0-9]$", a) and re.match(r"[A-Za-z0-9]", b):
        return f"{a} {b}"
    return a + b


def _ts(seconds: float) -> str:
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(cues: list[Cue]) -> str:
    blocks = [f"{i}\n{_ts(c.start)} --> {_ts(c.end)}\n{c.text}\n"
              for i, c in enumerate(cues, 1)]
    return "\n".join(blocks)
