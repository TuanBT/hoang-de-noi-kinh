"""Chép lời bằng Whisper cho các video không có phụ đề tiếng Việt gốc của YouTube.

Dùng: python scripts/whisper_transcribe.py VIDEO_ID [VIDEO_ID ...]
Kết quả: data/whisper/<id>.json
"""
import glob
import importlib
import json
import sys
from pathlib import Path

import mlx_whisper
from mlx_whisper.tokenizer import get_tokenizer

ROOT = Path(__file__).resolve().parent.parent
MODEL = "mlx-community/whisper-large-v3-turbo"
PROMPT = (
    "Bài giảng Đông y về Hoàng Đế Nội Kinh của thầy Ni Hải Hạ. Hoàng Đế hỏi, Kỳ Bá đáp. "
    "Âm dương, ngũ hành, khí huyết, tạng phủ, kinh lạc, châm cứu, Tố Vấn, Linh Khu, "
    "Thượng Cổ Thiên Chân Luận, thái dương, thiếu âm, quyết âm, tỳ vị, tam tiêu."
)

# mlx-whisper chỉ đưa initial_prompt vào cửa sổ 30 giây đầu tiên khi
# condition_on_previous_text=False, nên gắn gợi ý thuật ngữ cho mọi cửa sổ.
engine = importlib.import_module("mlx_whisper.transcribe")
_Options = engine.DecodingOptions
_prompt_tokens = get_tokenizer(True, language="vi", task="transcribe").encode(" " + PROMPT)


def _options_with_prompt(*args, **kwargs):
    if not kwargs.get("prompt"):
        kwargs["prompt"] = _prompt_tokens
    return _Options(*args, **kwargs)


engine.DecodingOptions = _options_with_prompt

def main():
    for video_id in sys.argv[1:]:
        audio = glob.glob(str(ROOT / "data" / "audio" / f"{video_id}.*"))[0]
        result = mlx_whisper.transcribe(
            audio,
            path_or_hf_repo=MODEL,
            language="vi",
            condition_on_previous_text=False,
        )
        segments = [
            {"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"].strip()}
            for s in result["segments"]
            if s["text"].strip()
        ]
        out = ROOT / "data" / "whisper" / f"{video_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"model": MODEL, "segments": segments}, ensure_ascii=False, indent=1))
        print(video_id, len(segments), "đoạn, tới giây", segments[-1]["end"], flush=True)


if __name__ == "__main__":
    main()
