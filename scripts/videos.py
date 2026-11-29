"""Tạo data/videos.json (danh sách bài giảng) từ metadata yt-dlp trong data/meta/.

Chỉ giữ các trường cần dùng: file .info.json gốc chứa URL tải có địa chỉ IP
nên không được đưa lên git.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

videos = []
for path in sorted((ROOT / "data" / "meta").glob("*.info.json")):
    info = json.loads(path.read_text())
    if info.get("_type") == "playlist":
        continue
    number = re.search(r"(?:Bài|Lesson)\s*0*(\d+)", info["title"])
    if not number:
        raise SystemExit(f"Không đọc được số bài: {info['title']}")
    vid = info["id"]
    videos.append(
        {
            "so": int(number.group(1)),
            "id": vid,
            "tieu_de_goc": info["title"],
            "thoi_luong": info["duration"],
            "ngay_dang": info["upload_date"],
            "nguon_loi": "youtube" if (ROOT / "data" / "subs" / f"{vid}.vi-orig.json3").exists() else "whisper",
        }
    )

videos.sort(key=lambda v: v["so"])
numbers = [v["so"] for v in videos]
if len(set(numbers)) != len(numbers):
    raise SystemExit(f"Trùng số bài: {numbers}")
(ROOT / "data" / "videos.json").write_text(json.dumps(videos, ensure_ascii=False, indent=1) + "\n")
print(len(videos), "bài:", numbers)
print("whisper:", [v["so"] for v in videos if v["nguon_loi"] == "whisper"])
