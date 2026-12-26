#!/usr/bin/env python3
"""按实测人声为中文口播原稿对时。仅使用本地 faster-whisper 模型。

python align.py recording.wav cuts.json cues.json
cuts.json 是按口播顺序排列的中文短句字符串数组。保留原稿、标点和停顿。
可用 FLORA_ASR_HOME 指向含 asr-deps、asr-models 的目录，或用
FLORA_ASR_MODEL 指定本机已解压的 CTranslate2 Whisper 模型目录。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

from local_settings import ASR_HOME as BASE
DEPS = BASE / "asr-deps"
RATE = 16000


def local_runtime():
    if DEPS.is_dir() and sys.version_info[:2] == (3, 12):
        sys.path.insert(0, str(DEPS))
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        import numpy as np
        from faster_whisper import WhisperModel
        from faster_whisper.audio import decode_audio
    except ImportError as exc:
        raise RuntimeError("未能加载离线识别依赖，请检查 FLORA_ASR_HOME 与 Python 3.12。") from exc
    model_dir = os.environ.get("FLORA_ASR_MODEL")
    if not model_dir:
        files = sorted((BASE / "asr-models").glob("models--Systran--faster-whisper-*/snapshots/*/model.bin"))
        model_dir = str(files[0].parent) if files else ""
    if not model_dir or not (Path(model_dir).expanduser() / "model.bin").is_file():
        raise RuntimeError("找不到本地语音识别模型，请设置 FLORA_ASR_MODEL。不会联网下载。")
    return np, WhisperModel, decode_audio, str(Path(model_dir).expanduser())


def mandarin_digits(match):
    digits = "零一二三四五六七八九"
    s = match[0]
    if len(s) > 3 or s.startswith("0"):
        return "".join(digits[int(c)] for c in s)
    n = int(s)
    hundreds, tens, ones = n // 100, n // 10 % 10, n % 10
    prefix = digits[hundreds] + "百" if hundreds else ""
    if tens:
        prefix += ("" if 10 <= n < 20 else digits[tens]) + "十"
    elif hundreds and ones:
        prefix += "零"
    return prefix + (digits[ones] if ones else "")


def normalize(items):
    # Keep word boundaries intact when simplifying traditional ASR output.
    joined = "\n".join(unicodedata.normalize("NFKC", s).lower().replace("\n", " ") for s in items)
    converter = shutil.which("uconv") or "/opt/homebrew/opt/icu4c/bin/uconv"
    if Path(converter).is_file():
        proc = subprocess.run([converter, "-x", "Traditional-Simplified"], input=joined,
                              capture_output=True, text=True, check=True)
        joined = proc.stdout
    return [re.sub(r"[0-9]+", mandarin_digits, "".join(c for c in line if c.isalnum()))
            for line in joined.split("\n")]


def match_script(source, heard):
    """Global edit alignment. Return the positions of corresponding ASR characters."""
    n, m = len(source), len(heard)
    if not n or not m or min(n, m) / max(n, m) < .57:
        raise ValueError("录音和稿件不匹配，识别字数差距过大。请检查是否选错录音或缺少段落。")
    if n * m > 40_000_000:
        raise ValueError("稿件过长，请按章节拆开录音并分别对齐。")
    # Byte traceback, rolling cost rows. Prefer substitutions over equally costly gaps.
    trace = [bytearray(m + 1)]
    last = list(range(m + 1))
    for i, c in enumerate(source, 1):
        row = [i]
        moves = bytearray(m + 1)
        for j, k in enumerate(heard, 1):
            diag, up, left = last[j-1] + (c != k), last[j] + 1, row[-1] + 1
            best = min(diag, up, left)
            row.append(best)
            moves[j] = 0 if best == diag else 1 if best == up else 2
        trace.append(moves)
        last = row
    score = 1 - last[-1] / max(n, m)
    if score < .55:
        raise ValueError(f"录音和稿件不匹配，全文识别相似度仅 {score:.1%}。请核对录音版本。")
    mapping = [None] * n
    i, j = n, m
    while i and j:
        move = trace[i][j]
        if move == 0:
            mapping[i-1] = j-1
            i -= 1
            j -= 1
        elif move == 1:
            i -= 1
        else:
            j -= 1
    return mapping, score


def timeline(cuts, words, waveform, np):
    # ASR supplies time anchors only. Prompting with the expected script would
    # undermine detection of an incorrect recording.
    strings = normalize(cuts + [w.word for w in words])
    phrases, decoded = strings[:len(cuts)], strings[len(cuts):]
    if not all(phrases):
        raise ValueError("每条字幕都应含有可朗读的文字。")
    expected, actual = "".join(phrases), "".join(decoded)
    mapping, score = match_script(expected, actual)
    cells = []
    for w, text in zip(words, decoded):
        for j in range(len(text)):
            d = (w.end - w.start) / len(text)
            cells.append((w.start + j * d, w.start + (j+1) * d))

    anchors = []
    pos = 0
    for index, line in enumerate(phrases):
        slots = mapping[pos:pos+len(line)]
        matched = [j for j in slots if j is not None]
        exact = sum(j is not None and actual[j] == c for c, j in zip(line, slots))
        if not matched or len(matched) < len(line) * .45 or (len(line) >= 5 and exact < .20 * len(line)):
            raise ValueError(f"第 {index+1} 句无法可靠对齐，请检查漏读、录音版本或识别结果。")
        if anchors and matched[0] - anchors[-1][1] > 8:
            raise ValueError(f"第 {index+1} 句前疑似存在稿外语音，请检查是否多读了一段。")
        anchors.append((matched[0], matched[-1]))
        pos += len(line)
    if anchors[0][0] > 7 or len(cells) - anchors[-1][1] > 8:
        raise ValueError("录音开头或末尾疑似有额外语音。请核对完整稿件。")
    duration = len(waveform) / RATE
    frame = RATE // 100
    samples = waveform[:len(waveform)//frame*frame].reshape(-1, frame)
    db = 20 * np.log10(np.sqrt(np.mean(samples ** 2, axis=1)) + 1e-8)
    energy = np.convolve(db, np.ones(3) / 3, mode="same")
    threshold = max(-62., float(np.percentile(db, 90)) - 16)
    changes = np.diff(np.r_[False, energy < threshold, False].astype("int8"))
    gaps = [(a / 100., b / 100.) for a, b in zip(np.where(changes == 1)[0],
                                                np.where(changes == -1)[0]) if b - a >= 12]
    voiced = np.flatnonzero(energy >= threshold)
    if len(voiced) < 12:
        raise ValueError("录音中没有足够的有效语音。")
    first = max(0., voiced[0] / 100. - .04)
    last = min(duration, (voiced[-1] + 1) / 100. + .06)
    starts, ends = [first], []
    snapped = 0
    for (_, prev), (nxt, _) in zip(anchors, anchors[1:]):
        center = (cells[prev][1] + cells[nxt][0]) / 2
        # Word timestamps often split a long pause in half. Use the energy
        # envelope to recover both edges instead of showing a subtitle in silence.
        candidates = []
        for lo, hi in gaps:
            distance = max(0., lo - center, center - hi)
            if distance <= .22 and lo > starts[-1] + .12 and hi < last - .12:
                cost = distance + .10 * abs((lo + hi) / 2 - center) - .09 * min(.65, hi - lo)
                candidates.append((cost, lo, hi))
        if candidates:
            _, lo, hi = min(candidates)
            ends.append(lo + .06)
            starts.append(hi - .04)
            snapped += 1
        else:
            # Continuous speech. Refine only within the immediate phoneme,
            # favoring a local drop in energy near the aligned word boundary.
            k = int(round(center * 100))
            window = np.arange(max(0, k - 6), min(len(energy), k + 7))
            if not len(window):
                raise ValueError("识别词位超出录音时长。")
            valley = window[np.argmin(energy[window] + .65 * np.abs(window - k))]
            boundary = (valley + .5) / 100
            ends.append(boundary)
            starts.append(boundary)
    ends.append(last)
    cues = [dict(text=text, start=round(float(a), 3), end=round(float(b), 3))
            for text, a, b in zip(cuts, starts, ends)]
    for i, cue in enumerate(cues):
        if cue["end"] - cue["start"] < .12 or (i and cue["start"] < cues[i-1]["end"]):
            raise ValueError(f"第 {i+1} 句时间异常，请检查录音与文稿是否一致。")
    print(f"录音 {duration:.3f} 秒，{len(cues)} 句，识别文本相似度 {score:.1%}，"
          f"{snapped} 个边界按停顿校准，{len(cues)-1-snapped} 个按连续语音词位定位。", file=sys.stderr)
    return cues


def align(recording, cuts):
    if not isinstance(cuts, list) or not cuts or not all(isinstance(s, str) and s.strip() for s in cuts):
        raise ValueError("cuts.json 应为非空的中文短句字符串数组。")
    np, WhisperModel, decode_audio, model = local_runtime()
    path = Path(recording)
    if not path.is_file():
        raise ValueError("录音文件不存在。")
    with path.open("rb") as stream:
        samples = decode_audio(stream, sampling_rate=RATE)
    if len(samples) < .25 * RATE or float(np.max(np.abs(samples))) < .001:
        raise ValueError("录音过短或无有效语音。")
    engine = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=5, local_files_only=True)
    segments, _ = engine.transcribe(samples, language="zh", word_timestamps=True,
                                    condition_on_previous_text=False, beam_size=4, temperature=0.0)
    words = [w for s in segments for w in s.words or []]
    return timeline(cuts, words, samples, np)


def main():
    parser = argparse.ArgumentParser(description="离线对齐中文短句字幕并检查录音是否匹配")
    parser.add_argument("audio", type=Path)
    parser.add_argument("cuts", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.out.resolve() in {args.audio.resolve(), args.cuts.resolve()}:
        raise ValueError("输出文件会覆盖输入，请另选路径。")
    result = align(args.audio, json.loads(args.cuts.read_text(encoding="utf-8-sig")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if DEPS.is_dir() and sys.version_info[:2] != (3, 12):
        runtime = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12"
        if runtime.is_file():
            os.execv(str(runtime), [str(runtime), "-B", *sys.argv])
    try:
        main()
    except (ValueError, OSError, RuntimeError) as e:
        raise SystemExit(f"字幕对齐失败。{e}") from None
