"""配音：每段旁白各自合成一個音檔，再接成整條聲軌，同時記下每段的起訖秒數。

引擎（--voice 或環境變數 VOICE_ENGINE）：
- mock：不連網，依字數產生同長度的靜音，給練習與測試用
- edge：Microsoft Edge 線上語音（免金鑰，需要網路，pip install edge-tts）

想換成自己的聲音（例如 ElevenLabs 複製聲線），只要照 `synth_edge` 寫一個
「文字 → 音檔」的函式，加進 ENGINES 就好。其他步驟都不用改。
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from .script import Script, char_len
from .util import media_duration, need, run

GAP = 0.15          # 段與段之間的停頓（秒）
SAMPLE_RATE = 48000


def synth_mock(text: str, out: Path) -> None:
    seconds = max(1.0, char_len(text) / 5.4)
    run([need("ffmpeg"), "-y", "-f", "lavfi", "-i",
         f"anullsrc=r={SAMPLE_RATE}:cl=mono", "-t", f"{seconds:.2f}", str(out)])


def synth_edge(text: str, out: Path) -> None:
    try:
        import edge_tts  # noqa: PLC0415
    except ImportError as err:
        raise SystemExit("沒有安裝 edge-tts：請先跑 pip install edge-tts") from err
    voice = os.environ.get("EDGE_VOICE", "zh-TW-HsiaoChenNeural")
    rate = os.environ.get("EDGE_RATE", "+10%")
    mp3 = out.with_suffix(".mp3")

    async def go() -> None:
        await edge_tts.Communicate(text, voice, rate=rate).save(str(mp3))

    asyncio.run(go())
    run([need("ffmpeg"), "-y", "-i", str(mp3), "-ar", str(SAMPLE_RATE), "-ac", "1", str(out)])
    mp3.unlink(missing_ok=True)


ENGINES = {"mock": synth_mock, "edge": synth_edge}


def make_voice(script: Script, workdir: Path, engine: str) -> Path:
    """產出 workdir/voice.wav 和 workdir/timeline.json，回傳 timeline 路徑。"""
    if engine not in ENGINES:
        raise SystemExit(f"不認得的配音引擎：{engine}（可用 {', '.join(ENGINES)}）")
    parts_dir = workdir / "voice_parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    gap = parts_dir / "gap.wav"
    run([need("ffmpeg"), "-y", "-f", "lavfi", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono",
         "-t", f"{GAP}", str(gap)])

    timeline = []
    concat_lines = []
    cursor = 0.0
    for i, seg in enumerate(script.segments, 1):
        part = parts_dir / f"seg_{i:03d}.wav"
        ENGINES[engine](seg.text, part)
        length = media_duration(part)
        timeline.append({"start": round(cursor, 3), "end": round(cursor + length, 3),
                         "text": seg.text, "big": seg.big})
        cursor += length + GAP
        concat_lines += [f"file '{part.name}'", f"file '{gap.name}'"]
        print(f"  配音 {i}/{len(script.segments)}：{length:.1f} 秒")

    (parts_dir / "list.txt").write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    run([need("ffmpeg"), "-y", "-f", "concat", "-safe", "0", "-i", "list.txt",
         "-c", "copy", str((workdir / "voice.wav").resolve())], cwd=parts_dir)

    out = workdir / "timeline.json"
    out.write_text(json.dumps({"title": script.title, "duration": round(cursor, 3),
                               "segments": timeline}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    return out
