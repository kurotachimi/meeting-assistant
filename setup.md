# セットアップ手順・確認済み設定

## BlackHole 設定（確認済み ✓）

### インストール状況
- **BlackHole 2ch v0.6.1** インストール済み（Homebrew経由）
- macOSに Input Channels: 2 として認識済み

### Audio MIDI設定（確認済み ✓）

**Multi-Output Device の構成：**

| デバイス | 有効 | Drift Correction | 役割 |
|---|---|---|---|
| T27h-30 | ✓ | - | モニター出力 |
| BlackHole 2ch | ✓ | ✓ | Python録音用 |
| External Headphones | ✓ | - | 自分で聴く |
| MacBook Pro Speakers | ✓ | - | 自分で聴く |

- Primary Device: MacBook Pro Speakers
- Sample Rate: 44.1 kHz

> Drift Correctionをチェックしているのは正しい設定。
> 仮想デバイスとの同期ズレを防ぐため。

### Zoom設定（確認済み ✓）

- スピーカー: **Multi-Output Device**
- マイク: External Microphone

これにより Zoom の音声が BlackHole 2ch にも流れ、
Python スクリプトが録音できる。

---

## 初回セットアップ手順

### 1. 依存パッケージのインストール

```bash
pip install -r meeting_assistant/requirements.txt
```

### 2. .env の確認

`private/.env` に以下が含まれていること：

```
ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Whisper モデルのダウンロード（初回のみ）

初回起動時に `large-v3` モデル（約1.5GB）を自動ダウンロード。
M4 Pro なら CPU/int8 で十分高速に動作する。

### 4. 実行

```bash
python3 meeting_assistant/meeting_assistant.py
```

---

## MTG開始前チェックリスト

- [ ] Zoom スピーカーが「Multi-Output Device」になっている
- [ ] システム音量がミュートになっていない
- [ ] `ANTHROPIC_API_KEY` が `.env` にある
- [ ] スクリプトを起動してから Zoom を開始する
