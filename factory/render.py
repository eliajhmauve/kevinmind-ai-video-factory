"""渲染：用 FFmpeg 把聲軌 + 字幕 + 大字 疊成 1080×1920 直式影片。

版面（直式安全區：上下各留 240px 給平台按鈕）：
- 上方：標題（整支片都在）
- 中間：大字（只在該段旁白出現時跳出來）
- 下方：黑底白字字幕，一行最多 12 字

這是教學版的最小渲染器，只用 FFmpeg + ASS 字幕，好讀好改。
想要更花的轉場與動畫，可以換成 HTML 動畫或 Remotion 渲染，輸入一樣是 timeline.json。
"""

from __future__ import annotations

import json
import os
import platform
from pathlib import Path

from .captions import Cue, build_cues, to_srt
from .util import need, run

W, H, FPS = 1080, 1920, 30

THEMES = {
    # 背景、文字、強調色（RGB 十六進位）
    "light": {"bg": "F7F4EE", "text": "1F1F1F", "accent": "D9480F"},
    "night": {"bg": "14161A", "text": "F5F5F5", "accent": "FFD43B"},
}


def default_font() -> str:
    system = platform.system()
    if system == "Windows":
        return "Microsoft JhengHei"
    if system == "Darwin":
        return "PingFang TC"
    return "Noto Sans CJK TC"


def _ass_color(rgb: str, alpha: str = "00") -> str:
    r, g, b = rgb[0:2], rgb[2:4], rgb[4:6]
    return f"&H{alpha}{b}{g}{r}".upper()


def _ass_time(seconds: float) -> str:
    cs = round(seconds * 100)
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _clean(text: str) -> str:
    return text.replace("{", "（").replace("}", "）").replace("\n", " ")


def build_ass(timeline: dict, cues: list[Cue], theme: str, font: str) -> str:
    c = THEMES[theme]
    text, accent = _ass_color(c["text"]), _ass_color(c["accent"])
    black, white = _ass_color("000000", "30"), _ass_color("FFFFFF")
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,{font},72,{text},{text},{text},{black},1,0,0,0,100,100,2,0,1,0,0,8,80,80,280,1
Style: Big,{font},170,{accent},{accent},{text},{black},1,0,0,0,100,100,4,0,1,0,0,5,60,60,0,1
Style: Caption,{font},68,{white},{white},{black},{black},1,0,0,0,100,100,2,0,3,14,0,2,80,80,440,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    end_all = timeline["duration"]
    events = [f"Dialogue: 0,{_ass_time(0)},{_ass_time(end_all)},Title,,0,0,0,,"
              f"{_clean(timeline['title'])}"]
    for seg in timeline["segments"]:
        if seg.get("big"):
            # 進場 0.25 秒：從 80% 放大到 100% 並淡入
            pop = r"{\fad(120,120)\fscx80\fscy80\t(0,250,\fscx100\fscy100)}"
            events.append(f"Dialogue: 1,{_ass_time(seg['start'])},{_ass_time(seg['end'])},"
                          f"Big,,0,0,0,,{pop}{_clean(seg['big'])}")
    for cue in cues:
        events.append(f"Dialogue: 2,{_ass_time(cue.start)},{_ass_time(cue.end)},"
                      f"Caption,,0,0,0,,{_clean(cue.text)}")
    return header + "\n".join(events) + "\n"


def render(workdir: Path, theme: str = "light") -> Path:
    if theme not in THEMES:
        raise SystemExit(f"不認得的主題：{theme}（可用 {', '.join(THEMES)}）")
    timeline = json.loads((workdir / "timeline.json").read_text(encoding="utf-8"))
    cues = build_cues(timeline["segments"])
    (workdir / "subs.srt").write_text(to_srt(cues), encoding="utf-8")
    font = os.environ.get("FONT_NAME", default_font())
    (workdir / "subs.ass").write_text(build_ass(timeline, cues, theme, font), encoding="utf-8")

    sub_filter = "subtitles=subs.ass"
    fonts_dir = os.environ.get("FONTS_DIR")
    if fonts_dir:
        # FFmpeg 濾鏡裡的路徑要跳脫冒號，Windows 的 C: 也一樣
        sub_filter += ":fontsdir=" + fonts_dir.replace("\\", "/").replace(":", r"\:")

    out = workdir / "video.mp4"
    bg = THEMES[theme]["bg"]
    run([need("ffmpeg"), "-y",
         "-f", "lavfi", "-i", f"color=c=0x{bg}:s={W}x{H}:r={FPS}:d={timeline['duration']:.2f}",
         "-i", "voice.wav",
         "-vf", sub_filter,
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-shortest", "-movflags", "+faststart", "video.mp4"], cwd=workdir)
    return out
