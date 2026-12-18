# AI 短影片產線（教學版）

一個指令，從題目做到一支 9:16 直式短影片：

```
選題 → 腳本 → 檢查 → 配音 → 字幕 → 渲染 → 驗收
```

作者：**文凱 KevinMind**｜[kevinmind.com](https://kevinmind.com)

這是我自己每天在用的 AI 影片產線，拆出最小、能跑、好改的版本，給上課的同學 fork 回去改成自己的。

---

## 五分鐘跑起來

### 1. 先裝好兩樣東西

- **Python 3.10 以上**：終端機打 `python --version` 看得到版本就好
- **FFmpeg**：終端機打 `ffmpeg -version` 看得到版本就好
  - Windows：`winget install Gyan.FFmpeg`
  - Mac：`brew install ffmpeg`

### 2. Fork 一份到你自己的帳號

1. 在這個頁面右上角按 **Fork**
2. 把你自己的那份抓下來：

```bash
git clone https://github.com/你的帳號/kevinmind-ai-video-factory.git
cd kevinmind-ai-video-factory
pip install -r requirements.txt
```

### 3. 離線跑一次（不用金鑰、不用網路）

```bash
python factory.py demo
```

打開 `out/demo/video.mp4`。配音先用靜音代替，畫面、字幕、大字都會出來。
看到影片就代表你的環境 OK。

### 4. 做你的第一支片

```bash
cp .env.example .env        # Windows 用 copy .env.example .env
python factory.py all "用 AI 三分鐘做完會議記錄"
```

預設是 **manual 模式**：程式會把提示詞寫成檔案，你貼到任何聊天 AI（Claude、ChatGPT、Gemini 都行），
把回答存成它指定的檔名，再重跑同一個指令。不用申請任何 API 金鑰也能完成。

有 Anthropic API 金鑰的話，填進 `.env` 的 `ANTHROPIC_API_KEY`，再加 `--llm claude` 就全自動。

---

## 每一步在做什麼

| 步驟 | 指令 | 產出 | 程式 |
|------|------|------|------|
| 選題 | `python factory.py topic "你的頻道主軸"` | `out/topics.md` | `prompts/topic.md` |
| 腳本 | `python factory.py script "題目"` | `out/<日期>/script.md` | `prompts/script.md`、`styles/` |
| 檢查 | `python factory.py lint out/<日期>` | 問題清單 | `factory/script.py`、`factory/lint_rules.json` |
| 配音 | `python factory.py voice out/<日期>` | `voice.wav`、`timeline.json` | `factory/voice.py` |
| 字幕＋渲染 | `python factory.py render out/<日期>` | `subs.srt`、`video.mp4` | `factory/captions.py`、`factory/render.py` |
| 驗收 | `python factory.py qa out/<日期>` | `qa.json` | `factory/qa.py` |

自己改過 `script.md` 之後，用 `python factory.py make out/<日期>` 一次重跑「檢查 → 配音 → 渲染 → 驗收」。

### 腳本格式

```
# 標題
第一句旁白，直接給結果。[大字：三分鐘]
第二句旁白。
```

每一行是一段旁白。句尾加 `[大字：…]`，畫面中央就會跳出那幾個字。

### 內建的品質規則

這些規則來自實際做片踩過的坑，全部寫在 `factory/lint_rules.json`，可以改成你的習慣：

- 前 3 秒（第一段 16 字內）要給結果，不能用「大家好」「今天要跟大家」暖場
- 每段 8–30 字；超過 38 字一定要拆
- 大字 6 字以內，一支片 2–4 張
- 不用 AI 套話（顛覆、革命性、賦能、神器……）
- 結尾不問「你覺得呢」，改給具體的下一步
- 字幕一行最多 12 字、不放標點；一行至少停留 0.6 秒
- 音量統一到 -14 LUFS（各大平台的標準）

---

## 改成你自己的

- **換風格**：在 `styles/` 新增一個 `.md`，寫你的頻道節奏、用詞、長度。用法 `--style 檔名`。
  怎麼從喜歡的頻道整理出風格包，看 [styles/README.md](styles/README.md)。
- **換聲音**：`.env` 的 `EDGE_VOICE` 可以換其他語音；想用自己的聲音，在 `factory/voice.py` 加一個引擎。
- **換配色**：`factory/render.py` 的 `THEMES`，或用 `--theme night`。
- **換字型**：`.env` 填 `FONT_NAME`（字型要先裝在電腦上）。

上課的逐步練習與過關條件：[docs/課堂操作.md](docs/課堂操作.md)

---

## 提交前檢查

```bash
python -m unittest discover -s tests
python tools/check.py
```

`tools/check.py` 會擋下 `.env`、常見的金鑰格式和不該上傳的檔案（影片、客戶資料）。
推到 GitHub 後，`.github/workflows/ci.yml` 會在 Windows 和 Linux 自動再跑一次，
並用 [gitleaks](https://github.com/gitleaks/gitleaks) 掃過整個 git 歷史，找有沒有不小心 commit 過的金鑰。

**金鑰只放 `.env`，永遠不要寫進程式或 commit。**

---

## 授權與署名

本專案用 [MIT 授權](LICENSE)：可以自由使用、修改、商用。唯一的條件是保留 `LICENSE` 裡的版權聲明。

如果你用這套產線做出影片或改出自己的版本，歡迎在說明欄或 README 寫一句：

> 產線改自 文凱 KevinMind 的 AI 短影片產線教學 https://kevinmind.com

這不是授權條件，是讓更多人找到源頭的小請求。

第三方工具各有自己的條款：FFmpeg（LGPL/GPL）、edge-tts（使用 Microsoft 線上語音服務）、Anthropic API（依其服務條款）。

---

## 找到我

- 個人網站：[kevinmind.com](https://kevinmind.com)
- YouTube：[@GMSHI-tw](https://www.youtube.com/@GMSHI-tw)
- Instagram：[@elijah.shi.sensei](https://www.instagram.com/elijah.shi.sensei/)
- Threads：[@elijah.shi.sensei](https://www.threads.com/@elijah.shi.sensei)
- Facebook：[ElijahGMmauve](https://www.facebook.com/ElijahGMmauve)
- LINE：[加好友](https://line.me/ti/p/055dnmXqVI)
