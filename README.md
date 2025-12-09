# Selfbox（仮）

音声ベースで記録した「思考・感情・反応」を、将来どのAIからも読みやすいテキスト構造で一元管理する簡易ツール。

## 特徴

- **音声ベース入力**：音声で記録した内容をテキスト化して保存
- **4つの入力タイプ**：self-talk（独り言）、画像反応、音楽反応、文章反応
- **AI可読形式**：Markdown + YAML Front Matter + JSONL
- **ローカルファイル**：すべてのデータはローカルに保存

## インストール

```bash
pip install -r requirements.txt
chmod +x selfbox.py
```

## 使い方

### 1. 自己音声ログ（self-talk）

```bash
python selfbox.py new self-talk \
  --text-file /path/to/transcript.txt \
  --audio-file /path/to/audio.m4a \
  --tags "日記,仕事,API" \
  --mood 7
```

**出力先**：
- `selfbox/media/audio_transcripts/A20251210_2305.md`
- `selfbox/logs/experiences.jsonl`

### 2. 画像への反応（image-reaction）

```bash
python selfbox.py new image-reaction \
  --text-file /path/to/reaction.txt \
  --image-file /path/to/image.jpg \
  --valence positive \
  --intensity 8 \
  --tags "アート,静かな熱さ"
```

**出力先**：
- `selfbox/reactions/RIMG20251210_2310.md`
- `selfbox/logs/experiences.jsonl`

### 3. 音楽への反応（music-reaction）

```bash
python selfbox.py new music-reaction \
  --text-file /path/to/reaction.txt \
  --music-title "曲名" \
  --music-artist "アーティスト名" \
  --music-url "https://..." \
  --valence positive \
  --intensity 9 \
  --tags "集中,作業用BGM"
```

**出力先**：
- `selfbox/reactions/RMUS20251210_2245.md`
- `selfbox/logs/experiences.jsonl`

### 4. 他人の文章への反応（text-reaction）

```bash
python selfbox.py new text-reaction \
  --text-file /path/to/reaction.txt \
  --source-title "記事タイトル" \
  --source-author "著者名" \
  --source-url "https://..." \
  --valence negative \
  --intensity 7 \
  --tags "ビジネス論,違和感"
```

**出力先**：
- `selfbox/reactions/RTXT20251210_2130.md`
- `selfbox/logs/experiences.jsonl`

### 5. エントリ一覧の確認（list）

```bash
# 最新10件を表示
python selfbox.py list --last 10

# 日付範囲で絞り込み
python selfbox.py list --from "2025-12-01" --to "2025-12-10"

# タグで絞り込み
python selfbox.py list --tag "アート"
```

**出力例**：
```
[2025-12-10 23:10] (image_reaction) RIMG20251210_2310  valence=positive  tags=アート,静かな熱さ
[2025-12-10 23:05] (self_talk) A20251210_2305  valence=mixed  tags=日記,仕事,API
```

## ディレクトリ構成

```
selfbox/
├── media/
│   ├── audio_raw/          # 生音声ファイル
│   ├── audio_transcripts/  # 音声→文字起こしのMarkdown
│   ├── images/             # 画像ファイル
│   ├── music/              # ローカル音源
│   └── texts/              # 他人文章のコピー
├── journal/                # 日別ジャーナル（将来用）
├── reactions/              # 画像・音楽・文章への反応Markdown
├── profile/                # 性格・嗜好のYAML設定
├── logs/
│   └── experiences.jsonl   # すべてのイベントのインデックス
├── ai/
│   └── persona_prompt.md   # AIに渡す人格定義
└── config.yaml             # ツール設定
```

## データフォーマット

### Markdownファイル（YAML Front Matter）

```markdown
---
id: "A20251210_2305"
type: "self_talk"
source_audio: "../audio_raw/talk_2025-12-10_2305.m4a"
date: 2025-12-10T23:05:00+09:00
tags: [日記, 仕事, API]
mood: 7
---

今日はヤフーショッピングのAPI設定でかなり時間を使った。
（本文）
```

### experiences.jsonl（イベントログ）

```json
{"id":"A20251210_2305","kind":"self_talk","ts":"2025-12-10T23:05:00+09:00","tags":["日記","仕事","API"],"valence":"mixed","mood":7,"summary":"ヤフーAPIで詰まりつつも...","source_file":"media/audio_transcripts/A20251210_2305.md"}
```

## コマンドオプション

### new コマンド

**共通オプション**：
- `--text-file PATH`：必須。テキストファイルのパス
- `--date "YYYY-MM-DDTHH:MM:SS+09:00"`：任意。未指定なら現在時刻
- `--tags "tag1,tag2"`：任意。カンマ区切り

**self-talk専用**：
- `--audio-file PATH`：任意。音声ファイルのパス
- `--mood 1-10`：任意。気分レベル

**reaction系共通**：
- `--valence positive|negative|mixed`：任意。感情の方向性
- `--intensity 1-10`：任意。感情の強度

**image-reaction専用**：
- `--image-file PATH`：必須。画像ファイルのパス

**music-reaction専用**：
- `--music-title "..."`：任意。曲名
- `--music-artist "..."`：任意。アーティスト名
- `--music-url "..."`：任意。曲のURL

**text-reaction専用**：
- `--source-title "..."`：任意。元記事のタイトル
- `--source-author "..."`：任意。著者名
- `--source-url "..."`：任意。元記事のURL

### list コマンド

- `--last N`：最新N件を表示
- `--from "YYYY-MM-DD"`：指定日時以降
- `--to "YYYY-MM-DD"`：指定日時以前
- `--tag "タグ名"`：指定タグで絞り込み

## 運用フロー例

1. **音声録音**：スマホ等で音声を録音（`recording.m4a`）
2. **文字起こし**：ChatGPT/Claudeで文字起こし（`transcript.txt`）
3. **登録**：`python selfbox.py new self-talk --text-file transcript.txt --audio-file recording.m4a --tags "日記"`
4. **確認**：`python selfbox.py list --last 5`

## 設定ファイル

`selfbox/config.yaml`:
```yaml
root_dir: .
timezone: Asia/Tokyo
```

## 将来の拡張性

- すべてのエントリが一意な `id` を持つ
- `type` / `kind` が明示されており、機械学習・解析が容易
- `config.yaml` でルートディレクトリを変更可能
- `profile/` と `ai/` ディレクトリで人格定義・性格設定を管理可能

## ライセンス

（未定）
