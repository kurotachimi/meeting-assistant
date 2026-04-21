#!/usr/bin/env python3
"""
Meeting Assistant
リアルタイム文字起こし（faster-whisper / mlx-whisper）+ Claude サポート

使い方:
  python3 meeting_assistant.py                        # デフォルト
  python3 meeting_assistant.py --model medium         # 中規模モデル（高速）
  python3 meeting_assistant.py --backend mlx          # MLX（Apple Silicon最速）
  python3 meeting_assistant.py --chunk 2              # 2秒チャンク（低レイテンシ）
  python3 meeting_assistant.py --backend mlx --model medium --chunk 2  # 組み合わせ
"""

import argparse
import os
import sys
import queue
import subprocess
import threading
import time
import numpy as np
from pathlib import Path
from datetime import datetime
from collections import deque

from dotenv import load_dotenv

# .env 読み込み
for _env_path in [Path(__file__).parent / ".env", Path(__file__).parent.parent / ".env"]:
    if _env_path.exists():
        load_dotenv(_env_path)
        break

import anthropic

# MLXモデル名マッピング
MLX_MODEL_REPOS = {
    "large-v3": "mlx-community/whisper-large-v3-mlx",
    "medium":   "mlx-community/whisper-medium-mlx",
    "small":    "mlx-community/whisper-small-mlx",
}

SAMPLE_RATE    = 16000
BYTES_PER_SAMPLE = 4  # Float32
TRANSCRIPT_MAX_LINES = 200
AUDIO_CAPTURE_BIN = Path(__file__).parent / "audio_capture"

SYSTEM_PROMPT = """\
あなたはMTGアシスタントです。
ユーザーは英語のMTGに参加しており、会話の文字起こしテキストが提供されます。
以下の役割を担います：
1. 会話内容の日本語要約
2. 返答・発言のサジェスト（自然な英語フレーズも添えて）
3. 専門用語・文脈の解説
簡潔に、実用的な回答をしてください。"""

# --- グローバル状態 ---
audio_queue: queue.Queue = queue.Queue()
transcript_buffer: deque = deque(maxlen=TRANSCRIPT_MAX_LINES)
buffer_lock = threading.Lock()
whisper_ready = threading.Event()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Meeting Assistant - リアルタイム文字起こし + Claude サポート",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
例:
  python3 meeting_assistant.py
  python3 meeting_assistant.py --backend mlx --model medium --chunk 2
        """
    )
    parser.add_argument(
        "--model",
        choices=["large-v3", "medium", "small"],
        default="large-v3",
        help="Whisperモデル: large-v3(最高精度) / medium(バランス) / small(高速) [default: large-v3]",
    )
    parser.add_argument(
        "--backend",
        choices=["faster-whisper", "mlx"],
        default="faster-whisper",
        help="推論バックエンド: faster-whisper(CPU) / mlx(Apple Silicon GPU) [default: faster-whisper]",
    )
    parser.add_argument(
        "--chunk",
        type=float,
        default=4.0,
        metavar="SECONDS",
        help="音声チャンクサイズ（秒）: 小さいほど低レイテンシ、最小1秒推奨 [default: 4]",
    )
    return parser.parse_args()


def audio_capture_worker(chunk_bytes: int) -> None:
    """ScreenCaptureKit経由でシステム音声をキャプチャしてキューに積む"""
    whisper_ready.wait()

    proc = subprocess.Popen(
        [str(AUDIO_CAPTURE_BIN)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    buf = b""
    try:
        while True:
            chunk = proc.stdout.read(chunk_bytes - len(buf))
            if not chunk:
                break
            buf += chunk
            if len(buf) >= chunk_bytes:
                audio_array = np.frombuffer(buf[:chunk_bytes], dtype=np.float32).copy()
                audio_queue.put(audio_array)
                buf = buf[chunk_bytes:]
    except Exception as e:
        sys.stderr.write(f"audio_capture error: {e}\n")
    finally:
        proc.kill()


def transcription_worker(model_name: str, backend: str) -> None:
    """音声キューをWhisperでテキスト化"""
    print(f"  Whisperモデル ({backend}: {model_name}) を読み込み中... ", end="", flush=True)

    if backend == "mlx":
        import mlx_whisper
        mlx_repo = MLX_MODEL_REPOS[model_name]
        # 初回はモデルをダウンロード（mlx_whisper.transcribeの初回呼び出し時）
        def transcribe(audio: np.ndarray) -> str:
            result = mlx_whisper.transcribe(
                audio,
                path_or_hf_repo=mlx_repo,
                language="en",
            )
            return result.get("text", "").strip()
        # ウォームアップ（モデルをロード）
        transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32))
    else:
        from faster_whisper import WhisperModel
        fw_model = WhisperModel(model_name, device="cpu", compute_type="int8")
        def transcribe(audio: np.ndarray) -> str:
            segments, _ = fw_model.transcribe(
                audio,
                language="en",
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500},
            )
            return " ".join(seg.text.strip() for seg in segments).strip()

    print("完了")
    print("  文字起こしを開始しました。\n")
    whisper_ready.set()
    _print_prompt()

    while True:
        audio_data = audio_queue.get()
        text = transcribe(audio_data)
        if text:
            timestamp = datetime.now().strftime("%H:%M:%S")
            line = f"[{timestamp}] {text}"
            with buffer_lock:
                transcript_buffer.append(line)
            sys.stdout.write(f"\r{line}\n")
            _print_prompt()


def get_transcript(last_n_lines: int | None = None) -> str:
    with buffer_lock:
        lines = list(transcript_buffer)
    if last_n_lines:
        lines = lines[-last_n_lines:]
    return "\n".join(lines)


def ask_claude(client: anthropic.Anthropic, instruction: str, last_n_lines: int = 30) -> None:
    transcript = get_transcript(last_n_lines)
    prompt = f"""\
【直近の会話（文字起こし）】
{transcript if transcript else "（まだ会話が記録されていません）"}

【指示/質問】
{instruction}"""

    print("\n" + "─" * 50)
    print("Claude:")
    try:
        with client.messages.stream(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            for chunk in stream.text_stream:
                print(chunk, end="", flush=True)
    except anthropic.APIError as e:
        print(f"\n[エラー] Claude API: {e}")
    print("\n" + "─" * 50 + "\n")


def _print_prompt() -> None:
    sys.stdout.write("> ")
    sys.stdout.flush()


def print_help() -> None:
    print("""
┌─────────────────────────────────────────────┐
│  コマンド一覧                               │
│  Enter   : 直近の会話を日本語で要約         │
│  s       : 返答をサジェスト（英語付き）     │
│  t       : 直近の会話を日本語に翻訳         │
│  q       : 自由に質問（次行に入力）         │
│  c       : 文字起こしバッファをクリア       │
│  h       : このヘルプを表示                 │
│  Ctrl+C  : 終了                             │
└─────────────────────────────────────────────┘""")


def main() -> None:
    args = parse_args()
    chunk_bytes = int(args.chunk * SAMPLE_RATE * BYTES_PER_SAMPLE)

    print("=" * 50)
    print("  Meeting Assistant")
    print(f"  モデル  : {args.model}")
    print(f"  バックエンド: {args.backend}")
    print(f"  チャンク: {args.chunk}秒")
    print("=" * 50)

    if not AUDIO_CAPTURE_BIN.exists():
        print(f"\nエラー: {AUDIO_CAPTURE_BIN} が見つかりません。")
        sys.exit(1)
    print(f"  音声キャプチャ: ScreenCaptureKit ({AUDIO_CAPTURE_BIN.name})")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("\nエラー: ANTHROPIC_API_KEY が設定されていません。")
        sys.exit(1)
    client = anthropic.Anthropic(api_key=api_key)

    threading.Thread(
        target=transcription_worker,
        args=(args.model, args.backend),
        daemon=True,
    ).start()
    threading.Thread(
        target=audio_capture_worker,
        args=(chunk_bytes,),
        daemon=True,
    ).start()

    whisper_ready.wait()
    print_help()

    try:
        while True:
            try:
                cmd = input().strip().lower()
            except EOFError:
                time.sleep(1)
                continue

            if cmd == "":
                ask_claude(client, "直近の会話内容を日本語で要約してください。")
            elif cmd == "s":
                ask_claude(
                    client,
                    "この会話の流れを踏まえて、私が次に言うべき返答をサジェストしてください。"
                    "英語フレーズと日本語の意味も添えてください。",
                    last_n_lines=20,
                )
            elif cmd == "t":
                ask_claude(client, "直近の会話を日本語に翻訳してください。", last_n_lines=10)
            elif cmd == "q":
                sys.stdout.write("質問: ")
                sys.stdout.flush()
                question = input().strip()
                if question:
                    ask_claude(client, question)
            elif cmd == "c":
                with buffer_lock:
                    transcript_buffer.clear()
                print("バッファをクリアしました。\n")
            elif cmd == "h":
                print_help()

            _print_prompt()

    except KeyboardInterrupt:
        print("\n\n終了します。お疲れ様でした。")


if __name__ == "__main__":
    main()
