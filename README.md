# Meeting Assistant

リアルタイム文字起こし（[faster-whisper](https://github.com/SYSTRAN/faster-whisper) / [mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper)）＋ Claude による英語MTGサポートツール。

システム音声を macOS ScreenCaptureKit でキャプチャし、Whisper でリアルタイムに文字起こし。  
キー入力で Claude に要約・翻訳・返答サジェストを即座に依頼できます。

## 必要環境

- macOS（Apple Silicon 推奨）
- Python 3.11+
- Swift（Xcode Command Line Tools）
- `ANTHROPIC_API_KEY`

## セットアップ

### 1. Swift バイナリのビルド

`audio_capture.swift`（ScreenCaptureKit でシステム音声を取得）をコンパイルします。

```bash
swiftc audio_capture.swift -o audio_capture \
  -framework ScreenCaptureKit \
  -framework AVFoundation \
  -framework CoreAudio
```

> **権限について**: ScreenCaptureKit は「画面収録」権限が必要です。  
> Terminal.app がブロックされる場合は **VS Code のターミナルから実行**してください（VS Code は通常許可済み）。

### 2. Python 依存パッケージのインストール

```bash
pip install -r requirements.txt
```

MLX バックエンドを使う場合（Apple Silicon 専用）:

```bash
pip install mlx-whisper
```

### 3. API キーの設定

プロジェクトルート（または親ディレクトリ）に `.env` を作成:

```
ANTHROPIC_API_KEY=sk-ant-...
```

### 4. macOS 音声ルーティングの設定

システム音声（Zoom など）を ScreenCaptureKit 経由でキャプチャするため、特別な設定は不要です。  
詳細は [`setup.md`](setup.md) を参照してください。

## 使い方

```bash
# デフォルト（large-v3 / faster-whisper / 4秒チャンク）
python3 meeting_assistant.py

# Apple Silicon 最速構成
python3 meeting_assistant.py --backend mlx --model medium --chunk 2
```

### 起動オプション

| 引数 | 選択肢 | デフォルト | 説明 |
|---|---|---|---|
| `--model` | `large-v3` / `medium` / `small` | `large-v3` | Whisperモデル |
| `--backend` | `faster-whisper` / `mlx` | `faster-whisper` | 推論エンジン |
| `--chunk` | 秒数（最小1推奨） | `4` | 音声チャンクサイズ |

### 実行中のコマンド

| キー | 動作 |
|---|---|
| `Enter` | 直近の会話を日本語で要約 |
| `s` | 次の返答をサジェスト（英語フレーズ付き） |
| `t` | 直近の会話を日本語に翻訳 |
| `q` | 自由に質問 |
| `c` | 文字起こしバッファをクリア |
| `h` | ヘルプ表示 |
| `Ctrl+C` | 終了 |

### レイテンシ目安

| 構成 | 目安ラグ |
|---|---|
| デフォルト | ~7〜8秒 |
| `--chunk 2` | ~5〜6秒 |
| `--model medium` | ~5〜6秒 |
| `--backend mlx` | ~2〜3秒 |
| `--backend mlx --model medium --chunk 2` | **~1〜2秒**（推奨） |

## コスト見積もり（1時間MTG）

| 項目 | コスト |
|---|---|
| 文字起こし（ローカルWhisper） | $0 |
| Claude API（10〜20回の質問） | $0.20〜$0.50 |
| **合計** | **$0.20〜$0.50 / 時間** |

## ファイル構成

```
meeting_assistant/
├── meeting_assistant.py   # メインスクリプト
├── audio_capture.swift    # ScreenCaptureKit 音声キャプチャ（要コンパイル）
├── requirements.txt       # Python 依存パッケージ
├── setup.md               # 音声ルーティング設定手順
└── plan.md                # 実装メモ
```
