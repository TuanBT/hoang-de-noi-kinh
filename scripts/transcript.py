"""Đọc phụ đề YouTube / kết quả Whisper và chia thành đoạn văn có mốc thời gian."""
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SENTENCE_END = re.compile(r"[.?!…][\"”')\]]*$")
NOISE = re.compile(r"\[[^\]]*\]|>>")
# Câu Whisper hay tự bịa ra khi gặp đoạn nhạc hoặc im lặng.
HALLUCINATION = re.compile(r"(?i)subscribe cho kênh|đăng ký kênh|video hấp dẫn|^Bài giảng Đông y")

MIN_WORDS = 55   # đủ dài thì ngắt ở cuối câu
MAX_WORDS = 130  # quá dài thì ngắt dù chưa hết câu
PAUSE = 2.5      # khoảng lặng (giây) được coi là chỗ chuyển ý


def load_videos():
    return json.loads((ROOT / "data" / "videos.json").read_text())


def load_corrections():
    path = ROOT / "data" / "corrections.json"
    if not path.exists():
        return []
    return [(re.compile(r"(?<!\w)" + re.escape(old) + r"(?!\w)"), new)
            for old, new in json.loads(path.read_text()).items()]


def _youtube_tokens(video_id):
    """Phụ đề YouTube, cộng các đoạn bị sót đã chép bù trong gaps.json."""
    extra_path = ROOT / "data" / "whisper" / "gaps.json"
    extra = json.loads(extra_path.read_text()).get(video_id, []) if extra_path.exists() else []
    fix_path = ROOT / "data" / "caption_fixes.json"
    drop = json.loads(fix_path.read_text()).get(video_id, {}).get("bo", []) if fix_path.exists() else []
    kept = [t for t in caption_tokens(video_id) if not any(a <= t[0] <= b for a, b in drop)]
    yield from sorted([*kept, *map(tuple, extra)], key=lambda token: token[0])


def caption_tokens(video_id):
    """Trả về danh sách (giây, chữ) theo từng từ."""
    data = json.loads((ROOT / "data" / "subs" / f"{video_id}.vi-orig.json3").read_text())
    for event in data["events"]:
        for seg in event.get("segs", []):
            at = (event["tStartMs"] + seg.get("tOffsetMs", 0)) / 1000
            for word in NOISE.sub(" ", seg.get("utf8", "")).split():
                yield at, word


def _whisper_tokens(video_id):
    data = json.loads((ROOT / "data" / "whisper" / f"{video_id}.json").read_text())
    for seg in data["segments"]:
        if HALLUCINATION.search(seg["text"]):
            continue
        words = NOISE.sub(" ", seg["text"]).split()
        step = (seg["end"] - seg["start"]) / max(len(words), 1)
        for i, word in enumerate(words):
            yield seg["start"] + i * step, word


def paragraphs(video, breaks=()):
    """Danh sách {"t": giây bắt đầu, "text": đoạn văn}.

    `breaks` là các mốc giây bắt đầu mục mới: đoạn văn luôn được ngắt tại đó
    (dời tới đầu câu kế tiếp nếu mốc rơi vào giữa câu).
    """
    source = _youtube_tokens if video["nguon_loi"] == "youtube" else _whisper_tokens
    tokens = [(t, unicodedata.normalize("NFC", w)) for t, w in source(video["id"])]
    pending = sorted(breaks)
    out, current = [], []

    def flush():
        if current:
            out.append({"t": int(current[0][0]), "text": " ".join(w for _, w in current)})
            current.clear()

    for i, (at, word) in enumerate(tokens):
        sentence_start = not current or SENTENCE_END.search(current[-1][1])
        if pending and at >= pending[0] - 0.5 and (sentence_start or at >= pending[0] + 12):
            flush()
            while pending and at >= pending[0] - 0.5:
                pending.pop(0)
        current.append((at, word))
        gap = tokens[i + 1][0] - at if i + 1 < len(tokens) else 0
        size = len(current)
        if SENTENCE_END.search(word) and (size >= MIN_WORDS or (gap >= PAUSE and size >= 25)):
            flush()
        elif size >= MAX_WORDS and (word.endswith(",") or gap >= 0.8 or size >= MAX_WORDS + 25):
            flush()
    flush()

    for old, new in load_corrections():
        for p in out:
            p["text"] = old.sub(new, p["text"])
    for p in out:
        p["text"] = p["text"][0].upper() + p["text"][1:]
    return out


def clock(seconds):
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
