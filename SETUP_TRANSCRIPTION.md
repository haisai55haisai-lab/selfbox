# 音声自動文字起こし機能のセットアップ

Selfboxに音声ファイルの自動文字起こし機能（Whisper API）を追加しました。

## 必要なもの

- OpenAI APIキー（Whisper APIを使用するため）
- インターネット接続

## セットアップ手順

### 1. OpenAI APIキーを取得

1. https://platform.openai.com/ にアクセス
2. アカウント作成 / ログイン
3. API Keys ページでAPIキーを生成

### 2. 環境変数を設定

#### macOS / Linux の場合：

```bash
export OPENAI_API_KEY="your_api_key_here"
```

永続的に設定する場合は `~/.zshrc` または `~/.bashrc` に追加：

```bash
echo 'export OPENAI_API_KEY="your_api_key_here"' >> ~/.zshrc
source ~/.zshrc
```

#### または .env ファイルを使用：

```bash
cp .env.example .env
```

`.env` ファイルを編集してAPIキーを設定：

```
OPENAI_API_KEY=your_api_key_here
```

### 3. サーバーを起動

```bash
python web_app.py
```

## 使い方

### Web UIでの文字起こし

1. ブラウザで http://localhost:5001 にアクセス
2. 「🎙️ 音声日記」をクリック
3. 音声ファイルをアップロード（ドラッグ&ドロップ or クリック）
4. **「🎯 自動文字起こし」ボタンをクリック**
5. 数秒〜数十秒で文字起こしが完了し、テキストエリアに自動入力されます

### サポートされる音声フォーマット

- MP3
- M4A
- WAV
- WEBM
- その他多数（Whisper APIがサポートする形式）

### 文字起こしの言語

- デフォルト：**日本語**（`language="ja"`）
- 高精度で日本語の音声を認識します

## 料金

OpenAI Whisper APIの料金：
- **$0.006 / 分**（2024年12月時点）
- 例：10分の音声 = $0.06（約9円）

詳細：https://openai.com/api/pricing/

## トラブルシューティング

### エラー: "OpenAI API key not configured"

→ 環境変数 `OPENAI_API_KEY` が設定されていません。上記の手順2を確認してください。

### エラー: "Transcription failed"

→ 以下を確認：
- APIキーが正しいか
- OpenAIアカウントに残高があるか
- 音声ファイルのサイズが大きすぎないか（25MB以下推奨）

### 文字起こしボタンが表示されない

→ まず音声ファイルをアップロードしてください。アップロード後にボタンが表示されます。

## 技術詳細

- **使用API**: OpenAI Whisper API (`whisper-1` モデル)
- **実装場所**:
  - バックエンド: `web_app.py` の `/api/transcribe` エンドポイント
  - フロントエンド: `web/templates/new_entry.html` の文字起こしボタン
- **処理フロー**:
  1. ユーザーが音声ファイルをアップロード
  2. 「自動文字起こし」ボタンをクリック
  3. ファイルがWhisper APIに送信
  4. APIが音声を解析して日本語テキストに変換
  5. テキストがフォームに自動入力される

## 代替案

APIキーを使いたくない場合は、従来通り以下の方法で文字起こしできます：

1. **ChatGPT / Claude**: 音声ファイルをアップロードして文字起こしを依頼
2. **ローカルWhisper**: `whisper` コマンドラインツールを使用
3. **他のSTTサービス**: Google Speech-to-Text、Azure Speech Services など

いずれの場合も、文字起こししたテキストをコピーしてSelfboxに貼り付ければOKです。
