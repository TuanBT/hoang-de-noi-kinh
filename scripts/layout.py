"""Khung trang và hàm tiện ích dùng chung cho các trang web."""
import html
import json
import unicodedata

from transcript import ROOT

DOCS = ROOT / "docs"
CHANNEL_URL = "https://www.youtube.com/@Coyky"
SITE_NAME = "Hoàng Đế Nội Kinh"
SITE_SUB = "Bài giảng của thầy Ni Hải Hạ"
DISCLAIMER = (
    "Chữ chép tự động từ video nên có thể sai. Nội dung để tham khảo, "
    "không thay thế việc khám và chữa bệnh."
)
SOURCE_LABEL = {"youtube": "phụ đề tự động của YouTube", "whisper": "Whisper large-v3-turbo"}
# Nút đổi giao diện: hiện mặt trăng khi đang sáng, mặt trời khi đang tối.
THEME_BUTTON = (
    '<button type="button" class="theme" id="theme" aria-label="Đổi giao diện sáng, tối">'
    '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'
    '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/>'
    '<path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4"/>'
    '</svg></button>'
)


def esc(text):
    return html.escape(str(text), quote=True)


def read(name):
    return json.loads((ROOT / "data" / name).read_text())


def nfc(text):
    return unicodedata.normalize("NFC", text)


def hours(seconds):
    h, m = divmod(round(seconds / 60), 60)
    return f"{h} giờ {m:02d} phút" if h else f"{m} phút"


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def page(title, body, depth=0, active="", scripts=()):
    base = "../" * depth
    nav = "".join(
        f'<a href="{base}{href}"{" aria-current=page" if key == active else ""}>{label}</a>'
        for key, href, label in (
            ("start", "index.html", "Bắt đầu"),
            ("topics", "chuyen-de.html", "Chuyên đề"),
            ("lessons", "bai-giang.html", "Bài giảng"),
            ("lookup", "tra-cuu.html", "Tra cứu"),
        )
    )
    tags = "".join(f'<script src="{base}assets/{s}" defer></script>' for s in scripts)
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<script src="{base}assets/theme.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,400;0,600;0,700;1,400&family=Lora:wght@600;700&display=swap">
<link rel="stylesheet" href="{base}assets/style.css">
{tags}
</head>
<body>
<header class="top">
<a class="brand" href="{base}index.html"><span class="seal" aria-hidden="true">內經</span>{SITE_NAME}</a>
<div class="actions"><nav>{nav}</nav>{THEME_BUTTON}</div>
</header>
<main>
{body}
</main>
<footer>
<p>{DISCLAIMER} Nguồn video: <a href="{CHANNEL_URL}">kênh Cổ Y Ký</a>.</p>
</footer>
</body>
</html>
"""


def write_redirect(path, target):
    """Trang giữ đường dẫn cũ: chuyển ngay sang trang mới, giữ nguyên "?..." và "#..."."""
    write(path, f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="robots" content="noindex">
<title>{SITE_NAME}</title>
<script>location.replace("{target}" + location.search + location.hash)</script>
<meta http-equiv="refresh" content="0; url={target}">
</head>
<body>
<p><a href="{target}">Chuyển sang trang mới</a></p>
</body>
</html>
""")


def watch_url(video_id, seconds):
    return f"https://www.youtube.com/watch?v={video_id}&t={seconds}s"
