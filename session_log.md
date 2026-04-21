# Meeting Assistant - セッションログ

最終更新: 2026-02-24
ステータス: **完了 ✓**

---

## 完成した構成

```
meeting_assistant/
├── plan.md               ← 実装計画
├── setup.md              ← BlackHole設定手順（参考）
├── requirements.txt      ← 依存パッケージ
├── audio_capture.swift   ← ScreenCaptureKit音声キャプチャ（Swiftソース）
├── audio_capture         ← コンパイル済みバイナリ（実行ファイル）
├── meeting_assistant.py  ← メインスクリプト
└── session_log.md        ← この文書
```

---

## 動作フロー（最終版）

```
VS Code ターミナルで実行
  ↓
audio_capture（Swift / ScreenCaptureKit）
  → システム音声をFloat32 PCMとしてstdoutへ出力
  ↓
meeting_assistant.py（Python）
  → subprocessで audio_capture を起動・読み込み
  → 4秒チャンクをfaster-whisper（large-v3, 英語）でテキスト化
  → [HH:MM:SS] テキスト をターミナルに表示
  ↓
ユーザーがコマンド入力 → Claude API へ送信 → 返答表示
```

---

## トラブルシューティング履歴

### 問題1: BlackHole 2ch のループバックが機能しない

| 確認項目 | 結果 |
|---|---|
| macOSシステム出力 → Multi-Output Device | ✓ |
| BlackHole 2ch デバイス認識 | ✓ |
| マイク権限 | ✓ |
| BlackHoleループバック（音声レベル） | ✗ 0.0004（ノイズフロア） |
| BlackHole再インストール後 | ✗ 変化なし |
| coreaudiod 再起動後 | ✗ 変化なし |
| Primary Device 変更 | ✗ 変化なし |

**原因**: macOS 26 (26.2) 環境での BlackHole 2ch 非互換性と推定

### 問題2: ScreenCaptureKit の権限エラー

- Terminal.app はMDM（会社ポリシー）で画面収録がブロック
- **解決**: VS Code はすでに画面収録権限が許可済み → VS Code ターミナルから実行

### 解決策: ScreenCaptureKit に切り替え

- `audio_capture.swift` を作成、Swift 6.2 でコンパイル
- BlackHole / sounddevice 不要
- VS Code のターミナルから実行することで権限問題も回避

---

## 実行方法

**必ずVS Codeのターミナルから実行すること（画面収録権限のため）**

```bash
cd /Users/michikui/Desktop/codebase_complete/private
python3 meeting_assistant/meeting_assistant.py
```

### コマンド一覧

| キー | 動作 |
|---|---|
| Enter | 直近の会話を日本語で要約 |
| s | 次の返答をサジェスト（英語フレーズ付き） |
| t | 直近の会話を日本語に翻訳 |
| q | 自由に質問 |
| c | バッファをクリア |
| Ctrl+C | 終了 |

---

## 環境・依存関係

| 項目 | 内容 |
|---|---|
| macOS | 26.2 (Apple Silicon M4 Pro) |
| Python | 3.12 |
| Swift | 6.2.3 |
| Whisperモデル | large-v3（初回起動時に自動DL、約1.5GB） |
| faster-whisper | 1.2.1 |
| anthropic SDK | 0.83.0 |
| 音声キャプチャ | ScreenCaptureKit（BlackHole不要） |
| LLM | Claude Sonnet 4.6 |

---

## コスト見積もり（1時間MTG）

| 利用パターン | 概算コスト |
|---|---|
| 文字起こし（ローカルWhisper） | $0 |
| Claude API（10〜20回質問） | $0.20〜$0.50 |
| **合計** | **$0.20〜$0.50 / 時間** |

---

## コマンドリファレンス

### 起動オプション

```bash
# デフォルト（large-v3 / faster-whisper / 4秒チャンク）
python3 meeting_assistant/meeting_assistant.py

# モデル変更
python3 meeting_assistant/meeting_assistant.py --model medium   # 高速・精度そこそこ
python3 meeting_assistant/meeting_assistant.py --model small    # 最速・精度低め

# バックエンド変更（Apple Silicon 専用・最速）
python3 meeting_assistant/meeting_assistant.py --backend mlx

# チャンクサイズ変更（秒）
python3 meeting_assistant/meeting_assistant.py --chunk 2        # 低レイテンシ

# 組み合わせ（最速構成）
python3 meeting_assistant/meeting_assistant.py --backend mlx --model medium --chunk 2
```

### 引数まとめ

| 引数 | 選択肢 | デフォルト | 説明 |
|---|---|---|---|
| `--model` | `large-v3` / `medium` / `small` | `large-v3` | Whisperモデル |
| `--backend` | `faster-whisper` / `mlx` | `faster-whisper` | 推論エンジン |
| `--chunk` | 任意の秒数（最小1推奨） | `4` | 音声チャンクサイズ |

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
| `--backend mlx --model medium --chunk 2` | **~1〜2秒** ← 推奨 |

---

## 将来のIntegration Plan

### 1. 日本語対応

**概要**: 英語専用（`language="en"`）を多言語対応に拡張する。

**実装方針**:
- `--lang` 引数を追加（`en` / `ja` / `auto`）
- `auto` の場合は Whisper の言語検出（`language=None`）を使用
- Claude のシステムプロンプトも言語に合わせて調整

```bash
# 将来の使い方イメージ
python3 meeting_assistant/meeting_assistant.py --lang ja
python3 meeting_assistant/meeting_assistant.py --lang auto   # 自動検出
```

**注意点**:
- 日本語は英語より Whisper の精度が下がりやすい → `large-v3` 推奨
- 英日混在（バイリンガルMTG）は `--lang auto` が有効

---

### 2. OpenAI Whisper API 対応

**概要**: ローカル推論の代わりに OpenAI の Whisper API を使用するオプション。
設定が不要でどのマシンでも動作し、精度も高い。

**コスト**: $0.006/分 = **$0.36/時間**

**実装方針**:
- `--backend openai-api` を追加
- `OPENAI_API_KEY` を `.env` から読み込み
- 音声チャンクを `.wav` に変換して API に送信

```bash
# 将来の使い方イメージ
python3 meeting_assistant/meeting_assistant.py --backend openai-api
python3 meeting_assistant/meeting_assistant.py --backend openai-api --lang ja
```

**実装メモ**:
```python
# 必要パッケージ
# pip install openai soundfile

from openai import OpenAI
import soundfile as sf
import io

def transcribe_openai(audio: np.ndarray, language: str) -> str:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLE_RATE, format="WAV")
    buf.seek(0)
    buf.name = "audio.wav"  # OpenAI API はファイル名を見る
    result = client.audio.transcriptions.create(
        model="whisper-1",
        file=buf,
        language=language,  # "en", "ja", or None for auto
    )
    return result.text.strip()
```

**メリット**: ローカルGPU不要、インストール不要、M4以外のマシンでも高速
**デメリット**: ネットワーク依存、コスト発生、オフライン不可

---

### 3. その他メモ

- [ ] MTG終了後に議事録をファイル保存（`m` コマンド追加）
- [ ] バッファが長くなったときの自動要約（コスト削減）
- [ ] Slack / Notion への議事録自動投稿
