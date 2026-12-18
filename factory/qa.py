"""驗收：出片後自動檢查，結果寫進 qa.json。

檢查項目：
- 尺寸 1080×1920、有聲軌、片長和配音一致（誤差 0.5 秒內）
- 字幕每行不超過 12 字；每行至少 0.6 秒（借時間、併行後仍太短的列警告）
- 記下影片的 sha256 指紋：之後檔案只要被改過，指紋就對不上，要重跑驗收
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .captions import MAX_CHARS, MIN_SECONDS, build_cues
from .script import char_len
from .util import need, run


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check(workdir: Path) -> dict:
    video = workdir / "video.mp4"
    timeline = json.loads((workdir / "timeline.json").read_text(encoding="utf-8"))
    probe = json.loads(run([need("ffprobe"), "-v", "error", "-show_entries",
                            "stream=codec_type,width,height:format=duration",
                            "-of", "json", str(video)]))
    streams = probe.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    duration = float(probe["format"]["duration"])

    problems, warnings = [], []
    if (v.get("width"), v.get("height")) != (1080, 1920):
        problems.append(f"尺寸是 {v.get('width')}x{v.get('height')}，應為 1080x1920")
    if not has_audio:
        problems.append("沒有聲軌")
    if abs(duration - timeline["duration"]) > 0.5:
        problems.append(f"片長 {duration:.2f} 秒，配音 {timeline['duration']:.2f} 秒，差太多")

    for cue in build_cues(timeline["segments"]):
        n = char_len(cue.text)
        if n > MAX_CHARS:
            problems.append(f"字幕太長（{n} 字）：{cue.text}")
        if cue.end - cue.start < MIN_SECONDS - 0.01:
            warnings.append(f"字幕只出現 {cue.end - cue.start:.2f} 秒：{cue.text}")

    report = {
        "pass": not problems,
        "duration": round(duration, 2),
        "size": f"{v.get('width')}x{v.get('height')}",
        "problems": problems,
        "warnings": warnings,
        "sha256": sha256(video),
    }
    (workdir / "qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    return report


def verify_fingerprint(workdir: Path) -> bool:
    """發布前呼叫：影片和驗收時是不是同一個檔。"""
    qa_file = workdir / "qa.json"
    if not qa_file.exists():
        return False
    report = json.loads(qa_file.read_text(encoding="utf-8"))
    return report.get("pass") is True and report.get("sha256") == sha256(workdir / "video.mp4")
