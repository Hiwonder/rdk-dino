#!/usr/bin/env python3
"""RDK X5 Sherpa-ONNX Chinese ASR tool (offline WAV, A/B compare, and live mic)."""

import argparse
import glob
import math
import os
import resource
import signal
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, lfilter, lfilter_zi, resample_poly
import sherpa_onnx

DEFAULT_MODEL_DIR = "/home/sunrise/rdk-dino/target/sherpa-models/sherpa-onnx-streaming-zipformer-zh-14M-2023-02-23"
DEFAULT_RECORD_DIR = "/home/sunrise/rdk-dino/records/audio/system-test"
DEFAULT_DEVICE = "plughw:aic3104,0"
DENOISE_AF = "highpass=f=150,lowpass=f=7000,arnndn=m=/usr/local/share/rnnoise/sh.rnnn,afftdn=nr=12:nf=-35"
TARGET_SR = 16000


def create_recognizer(model_dir: str, num_threads: int = 2, enable_endpoint: bool = True):
    d = Path(model_dir)
    tokens = str(d / "tokens.txt")
    encoder = str(d / "encoder-epoch-99-avg-1.int8.onnx")
    decoder = str(d / "decoder-epoch-99-avg-1.onnx")
    joiner = str(d / "joiner-epoch-99-avg-1.int8.onnx")
    for p in (tokens, encoder, decoder, joiner):
        if not os.path.isfile(p):
            raise FileNotFoundError(f"Missing model file: {p}")
    return sherpa_onnx.OnlineRecognizer.from_transducer(
        tokens=tokens,
        encoder=encoder,
        decoder=decoder,
        joiner=joiner,
        num_threads=num_threads,
        sample_rate=TARGET_SR,
        feature_dim=80,
        enable_endpoint_detection=enable_endpoint,
        rule1_min_trailing_silence=2.4,
        rule2_min_trailing_silence=1.2,
        rule3_min_utterance_length=20.0,
        decoding_method="greedy_search",
        provider="cpu",
    )


def load_wav_16k(path: str, channel: str = "mix", highpass_hz: float = 0.0):
    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        n = wf.getnframes()
        raw = wf.readframes(n)
    if n == 0 or len(raw) == 0:
        return np.zeros(0, dtype=np.float32), sr, ch, 0.0
    if sw != 2:
        raise ValueError(f"Unsupported sample width {sw*8}-bit in {path}")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch)
        if channel == "left":
            mono = data[:, 0]
        elif channel == "right":
            mono = data[:, 1]
        else:
            mono = data.mean(axis=1)
    else:
        mono = data

    duration = len(mono) / float(sr)
    if highpass_hz > 0:
        b, a = butter(2, highpass_hz / (0.5 * sr), btype="highpass")
        mono = lfilter(b, a, mono).astype(np.float32)

    if sr != TARGET_SR:
        g = math.gcd(sr, TARGET_SR)
        mono = resample_poly(mono, TARGET_SR // g, sr // g).astype(np.float32)

    return mono, sr, ch, duration


def audio_stats(samples: np.ndarray):
    if len(samples) == 0:
        return -120.0, -120.0
    rms = float(np.sqrt(np.mean(samples ** 2)))
    peak = float(np.max(np.abs(samples)))
    rms_db = 20.0 * math.log10(max(rms, 1e-9))
    peak_db = 20.0 * math.log10(max(peak, 1e-9))
    return rms_db, peak_db


def compute_cer(ref: str, hyp: str) -> float:
    r = [c for c in ref.strip() if not c.isspace()]
    h = [c for c in hyp.strip() if not c.isspace()]
    if not r:
        return 0.0 if not h else 1.0
    dp = list(range(len(h) + 1))
    for i, rc in enumerate(r, 1):
        prev = dp[0]
        dp[0] = i
        for j, hc in enumerate(h, 1):
            cur = dp[j]
            cost = 0 if rc == hc else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return dp[-1] / len(r)


def transcribe_samples(recognizer, samples: np.ndarray):
    t0 = time.perf_counter()
    stream = recognizer.create_stream()
    stream.accept_waveform(TARGET_SR, samples)
    tail_paddings = np.zeros(int(0.6 * TARGET_SR), dtype=np.float32)
    stream.accept_waveform(TARGET_SR, tail_paddings)
    stream.input_finished()
    while recognizer.is_ready(stream):
        recognizer.decode_stream(stream)
    text = recognizer.get_result(stream).strip()
    elapsed = time.perf_counter() - t0
    return text, elapsed


def cmd_wav(args):
    recognizer = create_recognizer(args.model_dir, num_threads=args.threads, enable_endpoint=False)
    paths = args.files
    if not paths:
        paths = sorted(glob.glob(os.path.join(DEFAULT_RECORD_DIR, "*.wav")))
    if not paths:
        print(f"No WAV files found in {DEFAULT_RECORD_DIR}")
        return 1

    for p in paths:
        if not os.path.isfile(p):
            print(f"[SKIP] Not found: {p}")
            continue
        if os.path.getsize(p) <= 44:
            print(f"[SKIP] Empty WAV: {os.path.basename(p)}")
            continue
        samples, sr, ch, dur = load_wav_16k(p, channel=args.channel, highpass_hz=args.highpass)
        rms_db, peak_db = audio_stats(samples)
        text, elapsed = transcribe_samples(recognizer, samples)
        rtf = elapsed / dur if dur > 0 else 0.0
        line = (
            f"File: {os.path.basename(p)} | {dur:.2f}s ({sr}Hz {ch}ch) | "
            f"RMS={rms_db:.1f}dBFS Peak={peak_db:.1f}dBFS | "
            f"Time={elapsed:.3f}s (RTF={rtf:.3f})"
        )
        print(line)
        if args.ref:
            cer = compute_cer(args.ref, text) * 100.0
            print(f"  Text: {text or '(空)'}  [CER={cer:.1f}% vs {args.ref}]")
        else:
            print(f"  Text: {text or '(空)'}")

    rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"--- Peak RSS: {rss_mb:.1f} MB (threads={args.threads}) ---")
    return 0


def cmd_live(args):
    recognizer = create_recognizer(args.model_dir, num_threads=args.threads, enable_endpoint=True)
    stream = recognizer.create_stream()

    fan_was_on = False
    if args.pause_fan:
        try:
            out = subprocess.check_output(["/usr/local/bin/rdkdino-fan-ctl", "status"], text=True).strip()
            if "ON" in out.upper() or out.endswith("1"):
                fan_was_on = True
                subprocess.run(["/usr/local/bin/rdkdino-fan-ctl", "off"], check=False)
                print("Fan paused, waiting 1.0s for blades to stop...", flush=True)
                time.sleep(1.0)
        except Exception as e:
            print(f"Warning: could not pause fan: {e}", file=sys.stderr)

    capture_sr = 48000
    capture_ch = 2
    chunk_frames = 4800  # 100ms at 48kHz
    bytes_per_chunk = chunk_frames * capture_ch * 2

    arecord_cmd = [
        "/usr/bin/arecord",
        "-q",
        "-D", args.device,
        "-t", "raw",
        "-f", "S16_LE",
        "-r", str(capture_sr),
        "-c", str(capture_ch),
    ]

    p_arecord = None
    p_ffmpeg = None
    running = True

    def handle_sig(signum, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, handle_sig)
    signal.signal(signal.SIGTERM, handle_sig)

    try:
        if args.denoise:
            p_arecord = subprocess.Popen(arecord_cmd, stdout=subprocess.PIPE)
            ffmpeg_cmd = [
                "/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error",
                "-f", "s16le", "-ar", str(capture_sr), "-ac", str(capture_ch), "-i", "pipe:0",
                "-af", DENOISE_AF,
                "-f", "s16le", "-ar", str(capture_sr), "-ac", str(capture_ch), "pipe:1",
            ]
            p_ffmpeg = subprocess.Popen(ffmpeg_cmd, stdin=p_arecord.stdout, stdout=subprocess.PIPE)
            p_arecord.stdout.close()
            audio_stdout = p_ffmpeg.stdout
        else:
            p_arecord = subprocess.Popen(arecord_cmd, stdout=subprocess.PIPE)
            audio_stdout = p_arecord.stdout

        hp_b, hp_a, hp_zi = None, None, None
        if args.highpass > 0 and not args.denoise:
            hp_b, hp_a = butter(2, args.highpass / (0.5 * capture_sr), btype="highpass")
            hp_zi = lfilter_zi(hp_b, hp_a) * 0.0

        mode = "denoise" if args.denoise else (f"highpass={args.highpass}Hz" if args.highpass > 0 else "raw")
        print(f"Listening on {args.device} ({mode}, threads={args.threads})... Press Ctrl+C to stop.", flush=True)

        last_partial = ""
        while running:
            raw = audio_stdout.read(bytes_per_chunk)
            if not raw or len(raw) < 4:
                break
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            arr = arr.reshape(-1, capture_ch)
            if args.channel == "left":
                mono = arr[:, 0]
            elif args.channel == "right":
                mono = arr[:, 1]
            else:
                mono = arr.mean(axis=1)

            if hp_b is not None:
                mono, hp_zi = lfilter(hp_b, hp_a, mono, zi=hp_zi)
                mono = mono.astype(np.float32)

            samples_16k = resample_poly(mono, 1, 3).astype(np.float32)
            stream.accept_waveform(TARGET_SR, samples_16k)
            while recognizer.is_ready(stream):
                recognizer.decode_stream(stream)

            if recognizer.is_endpoint(stream):
                text = recognizer.get_result(stream).strip()
                if text:
                    print(f"\r[ASR] {text}                    ", flush=True)
                recognizer.reset(stream)
                last_partial = ""
            elif args.partial:
                text = recognizer.get_result(stream).strip()
                if text and text != last_partial:
                    print(f"\r[...] {text}", end="", flush=True)
                    last_partial = text

        tail = recognizer.get_result(stream).strip()
        if tail:
            print(f"\r[ASR] {tail}                    ", flush=True)
    finally:
        for p in (p_ffmpeg, p_arecord):
            if p is not None and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    p.kill()
        if fan_was_on:
            subprocess.run(["/usr/local/bin/rdkdino-fan-ctl", "on"], check=False)
            print("Fan restored ON.", flush=True)
    return 0


def main():
    parser = argparse.ArgumentParser(description="RDK X5 Sherpa-ONNX Chinese ASR tool")
    parser.add_argument("--model-dir", default=DEFAULT_MODEL_DIR, help="Sherpa-ONNX model directory")
    parser.add_argument("--threads", type=int, default=2, help="ONNX CPU threads (default: 2)")
    parser.add_argument("--channel", choices=["mix", "left", "right"], default="mix", help="Stereo channel selection")
    parser.add_argument("--highpass", type=float, default=0.0, help="Optional highpass filter Hz (e.g. 60)")

    sub = parser.add_subparsers(dest="cmd", required=True)

    p_wav = sub.add_parser("wav", help="Transcribe one or more WAV files (default: system-test recordings)")
    p_wav.add_argument("files", nargs="*", help="WAV file paths")
    p_wav.add_argument("--ref", default="", help="Reference ground-truth text to compute CER")

    p_live = sub.add_parser("live", help="Real-time microphone streaming ASR on RDK X5")
    p_live.add_argument("--device", default=DEFAULT_DEVICE, help=f"ALSA capture device (default: {DEFAULT_DEVICE})")
    p_live.add_argument("--denoise", action="store_true", help="Enable ffmpeg RNNoise + afftdn denoising")
    p_live.add_argument("--pause-fan", action="store_true", help="Pause cooling fan while listening")
    p_live.add_argument("--partial", action="store_true", default=True, help="Show live partial results")
    p_live.add_argument("--no-partial", action="store_false", dest="partial", help="Only print final utterances")

    args = parser.parse_args()
    if args.cmd == "wav":
        return cmd_wav(args)
    if args.cmd == "live":
        return cmd_live(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
