"""KevinMind AI 短影片產線（教學版）指令入口。

最快的開始：  python factory.py demo
完整說明：    README.md
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

from factory import llm, qa, render, voice
from factory.script import format_findings, lint, parse, strip_code_fence
from factory.util import ROOT, load_env

PROMPTS = ROOT / "prompts"
STYLES = ROOT / "styles"
DEMO = ROOT / "examples" / "demo" / "script.md"


def _style_text(name: str) -> str:
    path = STYLES / f"{name}.md"
    if not path.exists():
        names = ", ".join(p.stem for p in STYLES.glob("*.md") if p.stem != "README")
        raise SystemExit(f"找不到風格包 {name}（現有：{names}）")
    return path.read_text(encoding="utf-8")


def _fill(template: str, **values: str) -> str:
    text = (PROMPTS / template).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def _workdir(path: str | None) -> Path:
    if path:
        return Path(path)
    return ROOT / "out" / datetime.now().strftime("%Y%m%d-%H%M%S")


# ---------- 各步驟 ----------

def cmd_topic(args: argparse.Namespace) -> None:
    prompt = _fill("topic.md", theme=args.theme, style=_style_text(args.style))
    out = Path(args.out)
    answer = llm.ask(prompt, mode=args.llm, prompt_file=out.with_suffix(".prompt.md"),
                     answer_file=out, max_tokens=1500,
                     mock_answer="1. 用 AI 三分鐘做完會議記錄\n2. 免費配音工具實測\n"
                                 "3. 一支手機剪完短影片\n4. 讓 AI 幫你挑影片標題\n5. 字幕一行幾個字最好讀\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(answer, encoding="utf-8")
    print(answer)
    print(f"→ 已存到 {out}")


def cmd_script(args: argparse.Namespace) -> Path:
    work = _workdir(args.out)
    work.mkdir(parents=True, exist_ok=True)
    prompt = _fill("script.md", topic=args.topic, style=_style_text(args.style))
    answer = llm.ask(prompt, mode=args.llm, prompt_file=work / "script.prompt.md",
                     answer_file=work / "script.answer.md",
                     mock_answer=DEMO.read_text(encoding="utf-8"))
    text = strip_code_fence(answer)
    parse(text)  # 格式不對就在這裡停下
    (work / "script.md").write_text(text, encoding="utf-8")
    print(f"→ 腳本：{work / 'script.md'}")
    return work


def cmd_lint(args: argparse.Namespace) -> bool:
    work = Path(args.workdir)
    script = parse((work / "script.md").read_text(encoding="utf-8"))
    found = lint(script)
    print(format_findings(found))
    return not any(f.level == "error" for f in found)


def cmd_voice(args: argparse.Namespace) -> None:
    work = Path(args.workdir)
    script = parse((work / "script.md").read_text(encoding="utf-8"))
    path = voice.make_voice(script, work, args.voice)
    total = json.loads(path.read_text(encoding="utf-8"))["duration"]
    print(f"→ 聲軌 {total:.1f} 秒：{work / 'voice.wav'}")


def cmd_render(args: argparse.Namespace) -> None:
    out = render.render(Path(args.workdir), args.theme)
    print(f"→ 影片：{out}")


def cmd_qa(args: argparse.Namespace) -> bool:
    report = qa.check(Path(args.workdir))
    print(f"驗收{'通過' if report['pass'] else '沒通過'}：{report['size']}，{report['duration']} 秒")
    for p in report["problems"]:
        print(f"  [必修] {p}")
    for w in report["warnings"]:
        print(f"  [注意] {w}")
    return report["pass"]


def cmd_all(args: argparse.Namespace) -> None:
    work = cmd_script(args)
    ns = argparse.Namespace(workdir=str(work), voice=args.voice, theme=args.theme)
    if not cmd_lint(ns) and not args.force:
        raise SystemExit("腳本有必修項目。改 script.md 後跑："
                         f"python factory.py make {work}（或加 --force 硬做）")
    _make(ns)


def cmd_make(args: argparse.Namespace) -> None:
    """已經有 script.md（自己寫或改過）→ 檢查、配音、渲染、驗收。"""
    if not cmd_lint(args) and not args.force:
        raise SystemExit("腳本有必修項目，先修再跑（或加 --force）")
    _make(args)


def _make(ns: argparse.Namespace) -> None:
    cmd_voice(ns)
    cmd_render(ns)
    if not cmd_qa(ns):
        raise SystemExit(1)


def cmd_demo(args: argparse.Namespace) -> None:
    """離線練習：不用金鑰、不用網路，跑完整條產線。"""
    work = ROOT / "out" / "demo"
    work.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DEMO, work / "script.md")
    print("離線練習：配音用靜音代替，只要 FFmpeg 就能跑")
    ns = argparse.Namespace(workdir=str(work), voice=args.voice, theme=args.theme, force=False)
    cmd_make(ns)
    print(f"完成！打開 {work / 'video.mp4'} 看看")


# ---------- 參數 ----------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="factory.py", description="AI 短影片產線（教學版）")
    sub = p.add_subparsers(dest="cmd", required=True)
    llm_default = os.environ.get("LLM_MODE", "manual")
    voice_default = os.environ.get("VOICE_ENGINE", "edge")

    def add_llm(sp):
        sp.add_argument("--llm", default=llm_default, choices=["claude", "manual", "mock"])
        sp.add_argument("--style", default="tool-tutorial", help="styles/ 底下的風格包名稱")

    def add_media(sp, voice_dflt=voice_default):
        sp.add_argument("--voice", default=voice_dflt, choices=sorted(voice.ENGINES))
        sp.add_argument("--theme", default="light", choices=sorted(render.THEMES))

    sp = sub.add_parser("demo", help="離線跑一次完整流程")
    add_media(sp, "mock")
    sp.set_defaults(func=cmd_demo)

    sp = sub.add_parser("topic", help="產生選題清單")
    sp.add_argument("theme", help="你的頻道主軸，例如「AI 工具教學」")
    sp.add_argument("--out", default=str(ROOT / "out" / "topics.md"))
    add_llm(sp)
    sp.set_defaults(func=cmd_topic)

    sp = sub.add_parser("script", help="寫腳本")
    sp.add_argument("topic")
    sp.add_argument("--out", help="輸出資料夾（預設 out/日期時間）")
    add_llm(sp)
    sp.set_defaults(func=cmd_script)

    for name, func, helptext in [("lint", cmd_lint, "檢查腳本"), ("voice", cmd_voice, "配音"),
                                 ("render", cmd_render, "渲染影片"), ("qa", cmd_qa, "驗收"),
                                 ("make", cmd_make, "檢查＋配音＋渲染＋驗收")]:
        sp = sub.add_parser(name, help=helptext)
        sp.add_argument("workdir")
        add_media(sp)
        sp.add_argument("--force", action="store_true", help="腳本有必修項目也照做")
        sp.set_defaults(func=func)

    sp = sub.add_parser("all", help="從題目一路做到影片")
    sp.add_argument("topic")
    sp.add_argument("--out")
    sp.add_argument("--force", action="store_true")
    add_llm(sp)
    add_media(sp)
    sp.set_defaults(func=cmd_all)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_env()
    args = build_parser().parse_args(argv)
    try:
        result = args.func(args)
    except llm.ManualStep as step:
        print(step)
        return 0
    except ValueError as err:
        print(f"腳本格式有誤：{err}")
        return 2
    return 0 if result is not False else 1


if __name__ == "__main__":
    sys.exit(main())
