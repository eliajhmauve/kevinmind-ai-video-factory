"""單元測試：python -m unittest discover -s tests

不需要網路、金鑰或 FFmpeg（渲染與配音另用 `python factory.py demo` 實跑）。
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import llm  # noqa: E402
from factory.captions import MAX_CHARS, MIN_SECONDS, build_cues, split_line, to_srt  # noqa: E402
from factory.render import build_ass  # noqa: E402
from factory.script import char_len, lint, parse, strip_code_fence  # noqa: E402


class ScriptTest(unittest.TestCase):
    def test_parse_title_segments_and_big(self):
        s = parse("# 標題\n第一句。[大字：重點]\n\n第二句。\n")
        self.assertEqual(s.title, "標題")
        self.assertEqual(len(s.segments), 2)
        self.assertEqual(s.segments[0].text, "第一句。")
        self.assertEqual(s.segments[0].big, "重點")
        self.assertIsNone(s.segments[1].big)

    def test_parse_requires_title(self):
        with self.assertRaises(ValueError):
            parse("沒有標題的旁白\n")

    def test_strip_code_fence(self):
        self.assertEqual(strip_code_fence("```markdown\n# 標\n句\n```"), "# 標\n句\n")

    def test_char_len_counts_english_word_as_one(self):
        self.assertEqual(char_len("用 FFmpeg 剪片"), 4)

    def test_demo_script_has_no_errors(self):
        s = parse((ROOT / "examples/demo/script.md").read_text(encoding="utf-8"))
        errors = [f for f in lint(s) if f.level == "error"]
        self.assertEqual(errors, [])

    def test_lint_catches_warmup_buzzword_and_bait(self):
        s = parse("# 標\n大家好，今天要介紹一個革命性的工具。\n第二段講步驟。\n你覺得呢\n")
        rules = {f.rule for f in lint(s)}
        self.assertTrue({"warmup", "ai-buzz", "bait-ending"} <= rules)

    def test_lint_long_sentence_is_error(self):
        s = parse("# 標\n" + "長" * 40 + "\n")
        self.assertIn("long-sentence", {f.rule for f in lint(s) if f.level == "error"})


class CaptionTest(unittest.TestCase):
    def test_lines_never_exceed_limit(self):
        text = "這是一個非常非常長的句子需要被切成好幾行才能放進直式影片的字幕裡面"
        for line in split_line(text):
            self.assertLessEqual(char_len(line), MAX_CHARS)

    def test_split_on_punctuation_and_drop_it(self):
        self.assertEqual(split_line("第一步，打開網站。"), ["第一步", "打開網站"])

    def test_english_word_not_cut(self):
        lines = split_line("用 Claude Code 寫好整條影片產線的程式碼然後再交給學員")
        self.assertTrue(all("Clau" not in l or "Claude" in l for l in lines))

    def test_short_cue_borrows_time_within_segment(self):
        seg = {"start": 0.0, "end": 3.0, "text": "第一步，AI 依照風格包寫腳本，再檢查一次"}
        cues = build_cues([seg])
        self.assertAlmostEqual(cues[0].start, 0.0)
        self.assertAlmostEqual(cues[-1].end, 3.0)
        for cue in cues:
            self.assertGreaterEqual(cue.end - cue.start, MIN_SECONDS - 0.01)
            self.assertLessEqual(char_len(cue.text), MAX_CHARS)

    def test_srt_format(self):
        cues = build_cues([{"start": 0, "end": 1.5, "text": "你好"}])
        self.assertEqual(to_srt(cues), "1\n00:00:00,000 --> 00:00:01,500\n你好\n")


class RenderTest(unittest.TestCase):
    def test_ass_contains_title_big_and_captions(self):
        tl = {"title": "標題", "duration": 3.0,
              "segments": [{"start": 0, "end": 3, "text": "第一句話", "big": "重點"}]}
        ass = build_ass(tl, build_cues(tl["segments"]), "light", "Noto Sans CJK TC")
        self.assertIn("PlayResX: 1080", ass)
        self.assertIn("Title,,0,0,0,,標題", ass)
        self.assertIn("重點", ass)
        self.assertIn("Caption,,0,0,0,,第一句話", ass)

    def test_ass_escapes_braces(self):
        tl = {"title": "{危險}", "duration": 1.0, "segments": []}
        self.assertNotIn("{危險}", build_ass(tl, [], "light", "X"))


class LlmTest(unittest.TestCase):
    def test_mock_returns_answer(self):
        tmp = ROOT / "out" / "_test"
        out = llm.ask("p", mode="mock", prompt_file=tmp / "p.md", answer_file=tmp / "a.md",
                      mock_answer="ok")
        self.assertEqual(out, "ok")

    def test_manual_writes_prompt_then_stops(self):
        tmp = ROOT / "out" / "_test_manual"
        answer = tmp / "a.md"
        if answer.exists():
            answer.unlink()
        with self.assertRaises(llm.ManualStep):
            llm.ask("提示詞", mode="manual", prompt_file=tmp / "p.md", answer_file=answer,
                    mock_answer="")
        self.assertEqual((tmp / "p.md").read_text(encoding="utf-8"), "提示詞")
        answer.write_text("回答", encoding="utf-8")
        self.assertEqual(llm.ask("提示詞", mode="manual", prompt_file=tmp / "p.md",
                                 answer_file=answer, mock_answer=""), "回答")


class RulesFileTest(unittest.TestCase):
    def test_rules_json_is_valid(self):
        rules = json.loads((ROOT / "factory/lint_rules.json").read_text(encoding="utf-8"))
        for key in ["segment_chars", "big_count", "banned", "warmup_openers"]:
            self.assertIn(key, rules)


if __name__ == "__main__":
    unittest.main()
