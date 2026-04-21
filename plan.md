# Meeting Assistant - 実装計画

## 概要

ZoomなどのMTGをリアルタイムで文字起こしし、Claudeが返答・理解をサポートするツール。
アプローチ **B-1**：ローカル Whisper（faster-whisper）+ ユーザー起動型 Claude API。

### 想定コスト（1時間MTG）
- 文字起こし：$0（ローカル処理）
- Claude API：$0.20〜$0.50（ユーザーが能動的に質問した分のみ）

---

## 環境

| 項目 | 内容 |
|---|---|
| マシン | MacBook Pro M4 Pro / 48GB RAM |
| Python | 3.12 |
| Whisperモデル | `large-v3`（M4 Proなら余裕で動作） |
| LLM | Claude Sonnet 4.6 via Anthropic SDK |
| 仮想オーディオ | BlackHole 2ch（無料） |

---

## 構成図

```
Zoom（音声出力）
    │
    ▼
BlackHole 2ch（仮想オーディオデバイス）← macOS サウンド設定で出力先に指定
    │
    ▼
meeting_assistant.py
    │
    ├─ sounddevice で BlackHole から音声チャンクを取得（3〜5秒ごと）
    │
    ├─ faster-whisper でリアルタイム文字起こし
    │       └─ テキストをバッファに蓄積（直近N分を保持）
    │
    └─ ユーザーがキー入力 → Claude API へ送信
            └─ 返答をターミナルに表示
```

---

## ファイル構成

```
meeting_assistant/
├── plan.md               ← この文書
├── setup.md              ← BlackHole セットアップ手順
├── meeting_assistant.py  ← メインスクリプト
├── requirements.txt      ← 依存パッケージ
└── README.md             ← 使い方
```

---

## 実装フェーズ

### Phase 1：音声キャプチャ + 文字起こし（コア機能）

- [ ] `requirements.txt` 作成
- [ ] BlackHole セットアップ手順書（`setup.md`）作成
- [ ] `sounddevice` で BlackHole デバイスから音声ストリームを取得
- [ ] 3〜5秒ごとに音声チャンクを切り出し
- [ ] `faster-whisper` で逐次テキスト化
- [ ] テキストをバッファに蓄積（直近15分分を保持）
- [ ] ターミナルにリアルタイム表示

### Phase 2：Claude サポート機能

- [ ] `Enter` キーで「現在のバッファをClaudeに送信」をトリガー
- [ ] よく使うプロンプトテンプレートを用意
  - **要約モード**：「この会話をまとめて」
  - **返答サジェストモード**：「次に何を言えばいい？」
  - **翻訳・解説モード**：「この部分を日本語で説明して」
  - **フリー質問モード**：任意テキスト入力
- [ ] Claude のレスポンスを見やすく表示

### Phase 3：品質向上（オプション）

- [ ] Whisper の言語設定（英語固定にすると精度向上）
- [ ] VAD（音声区間検出）で無音部分をスキップ
- [ ] バッファの要約（長時間MTG対応）
- [ ] ログファイル出力（MTG議事録として保存）

---

## セットアップ手順（概要）

### 1. BlackHole インストール
```bash
brew install blackhole-2ch
```

### 2. macOS サウンド設定
- システム設定 → サウンド → 出力 を「BlackHole 2ch」に変更
- または「複数出力デバイス」を作成して BlackHole + 実スピーカーを並列出力
  ※ これにより自分もスピーカーで聴きながら録音できる

### 3. Python 依存パッケージ
```bash
pip install -r meeting_assistant/requirements.txt
```

### 4. 実行
```bash
python3 meeting_assistant/meeting_assistant.py
```

---

## Claude へ送るプロンプト設計

### システムプロンプト
```
あなたはMTGアシスタントです。
ユーザーは英語のMTGに参加しており、会話の文字起こしテキストを提供します。
以下の役割を担います：
1. 会話内容の日本語要約
2. 返答・発言のサジェスト（自然な英語で）
3. 専門用語・文脈の解説
簡潔に、実用的な回答をしてください。
```

### ユーザープロンプト（例）
```
【直近の会話】
{transcript_buffer}

【質問/指示】
{user_input}
```

---

## コスト見積もり（再掲）

| 利用パターン | Claude API コスト/時間 |
|---|---|
| 10回質問（起動型） | ~$0.20 |
| 20回質問（起動型） | ~$0.50 |
| 自動30秒ごと | ~$1.20（参考） |

---

## 今後の拡張アイデア

- GUI（Tkinter or Streamlit）でフローティングウィンドウ表示
- Slack/Notionへの自動議事録投稿
- 話者分離（pyannote.audio）
- リアルタイム翻訳表示モード
