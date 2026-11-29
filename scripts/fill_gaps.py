"""Chép bù bằng Whisper những khoảng phụ đề YouTube bỏ sót.

Chạy: .venv/bin/python scripts/fill_gaps.py
Kết quả: data/whisper/gaps.json  ({video_id: [[giây, từ], ...]})
"""
import glob
import json
import subprocess
import tempfile

import mlx_whisper

import whisper_transcribe as engine  # dùng chung mô hình và gợi ý thuật ngữ
from transcript import HALLUCINATION, ROOT, caption_tokens, load_videos

MIN_GAP = 14     # giây không có phụ đề thì coi là nghi bị sót
MIN_WORDS = 6    # ít hơn thường chỉ là tiếng đệm


def audio_path(video_id):
    pattern = str(ROOT / "data" / "audio" / f"{video_id}.*")
    if not glob.glob(pattern):
        subprocess.run(
            [str(ROOT / ".venv/bin/yt-dlp"), "--js-runtimes", "node", "-f", "140/251/bestaudio",
             "-o", str(ROOT / "data/audio/%(id)s.%(ext)s"), "--", video_id], check=True)
    return glob.glob(pattern)[0]


def gaps(video):
    previous = 0
    for at, _ in caption_tokens(video["id"]):
        if at - previous > MIN_GAP:
            yield previous, at
        previous = at
    if video["thoi_luong"] - previous > MIN_GAP:
        yield previous, video["thoi_luong"]


def main():
    out_path = ROOT / "data" / "whisper" / "gaps.json"
    done = json.loads(out_path.read_text()) if out_path.exists() else {}
    for video in load_videos():
        if video["nguon_loi"] != "youtube" or video["id"] in done:
            continue
        words = []
        for start, end in gaps(video):
            with tempfile.NamedTemporaryFile(suffix=".wav") as clip:
                subprocess.run(
                    ["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-t", str(end - start + 1),
                     "-i", audio_path(video["id"]), "-ac", "1", "-ar", "16000", clip.name], check=True)
                result = mlx_whisper.transcribe(
                    clip.name, path_or_hf_repo=engine.MODEL, language="vi",
                    condition_on_previous_text=False, word_timestamps=True)
            found = []
            for segment in result["segments"]:
                if HALLUCINATION.search(segment["text"]) or segment.get("no_speech_prob", 0) > 0.6:
                    continue
                for w in segment.get("words", []):
                    at = start + w["start"]
                    # chỉ lấy phần nằm hẳn trong khoảng trống để không lặp chữ đã có
                    if start + 0.7 < at < end - 0.15:
                        found.append([round(at, 2), w["word"].strip()])
            # bỏ vòng lặp vô nghĩa Whisper sinh ra trên đoạn nhạc hoặc im lặng
            if len({w.lower() for _, w in found}) < len(found) * 0.35:
                found = []
            if len(found) >= MIN_WORDS:
                words += found
            print(f"bài {video['so']} {int(start)}-{int(end)}s: {len(found)} từ |",
                  " ".join(w for _, w in found)[:160], flush=True)
        done[video["id"]] = words
        out_path.write_text(json.dumps(done, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
