"""Dựng bản chép lời (transcripts/) và trang web tĩnh (docs/) từ dữ liệu trong data/.

Chạy: python3 scripts/build.py     (chỉ cần thư viện chuẩn)
"""
import html
import json
import re
import shutil
import unicodedata

from transcript import ROOT, clock, load_videos, paragraphs

DOCS = ROOT / "docs"
CHANNEL_URL = "https://www.youtube.com/@Coyky"
SITE_NAME = "Hoàng Đế Nội Kinh"
SITE_SUB = "Bản chép lời bài giảng của thầy Ni Hải Hạ"
DISCLAIMER = (
    "Chữ được chép tự động từ video và chưa hiệu đính, có thể sai tên huyệt, vị thuốc, "
    "liều lượng hoặc thuật ngữ. Nội dung chỉ để học tập, tham khảo, không thay thế việc "
    "thăm khám, chẩn đoán, kê đơn hay điều trị của người có chuyên môn."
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
            ("home", "index.html", "Mục lục"),
            ("search", "tim-kiem.html", "Tìm kiếm"),
            ("terms", "thuat-ngu.html", "Thuật ngữ"),
        )
    )
    tags = "".join(f'<script src="{base}assets/{s}" defer></script>' for s in scripts)
    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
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
<p><strong>Lưu ý.</strong> {DISCLAIMER}</p>
<p>Nguồn video: kênh <a href="{CHANNEL_URL}">Cổ Y Ký</a> trên YouTube.</p>
</footer>
</body>
</html>
"""


def lesson_data():
    outline = read("outline.json")
    chapters = read("thien.json")
    lessons = []
    for video in load_videos():
        # Bài mới chưa viết mục lục vẫn dựng được, với một mục chung.
        info = outline.get(str(video["so"]), {"tom_tat": f"Bài {video['so']}", "muc": [[0, "Toàn bài"]]})
        sections = info["muc"]
        paras = paragraphs(video, [t for t, _ in sections[1:]])
        # Gắn mỗi mục vào đoạn văn đầu tiên bắt đầu từ mốc của mục đó.
        heads = {}
        for start, name in sections:
            index = next((i for i, p in enumerate(paras) if p["t"] >= start - 2), None)
            if index is None or index in heads:
                raise SystemExit(f"Bài {video['so']}: mốc mục '{name}' ({start}s) không hợp lệ")
            heads[index] = name
        seen = set()
        for p in paras:
            anchor = p["t"]
            while anchor in seen:
                anchor += 1
            seen.add(anchor)
            p["anchor"] = f"t-{anchor}"
        lessons.append(
            {
                **video,
                "tom_tat": info["tom_tat"],
                "thien": [c for c in chapters if video["so"] in c["bai"]],
                "paras": paras,
                "heads": heads,
                "slug": f"{video['so']:02d}",
                "so_tu": sum(len(p["text"].split()) for p in paras),
            }
        )
    return lessons, chapters


def watch_url(video_id, seconds):
    return f"https://www.youtube.com/watch?v={video_id}&t={seconds}s"


def build_lesson(lesson, prev, nxt, count):
    n, vid = lesson["so"], lesson["id"]
    toc, body = [], []
    for i, p in enumerate(lesson["paras"]):
        if i in lesson["heads"]:
            name = lesson["heads"][i]
            sid = f"muc-{len(toc) + 1}"
            toc.append(f'<li><a href="#{sid}" data-seek="{p["t"]}"><time>{clock(p["t"])}</time>{esc(name)}</a></li>')
            body.append(f'<h2 id="{sid}">{esc(name)}</h2>')
        body.append(
            f'<p id="{p["anchor"]}"><a class="ts" href="{watch_url(vid, p["t"])}" data-seek="{p["t"]}" '
            f'title="Phát video từ đây">{clock(p["t"])}</a>{esc(p["text"])}</p>'
        )
    chips = "".join(
        f'<a class="chip" href="../index.html#thien-{c["so"]}">Thiên {c["so"]}: {esc(c["ten"])}</a>'
        for c in lesson["thien"]
    )

    def step(other, label, cls):
        if not other:
            return "<span></span>"
        return f'<a class="{cls}" href="{other["slug"]}.html"><small>{label}</small>Bài {other["so"]}</a>'

    pager = f'<nav class="pager">{step(prev, "← Bài trước", "prev")}{step(nxt, "Bài sau →", "next")}</nav>'
    content = f"""
<div class="lesson">
<aside>
<div class="player"><iframe id="player" src="https://www.youtube-nocookie.com/embed/{vid}?rel=0"
 data-video="{vid}" title="Video bài {n}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
 referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>
<details class="toc" open><summary>Mục trong bài</summary><ol>{''.join(toc)}</ol></details>
</aside>
<article>
<p class="eyebrow">Bài {n} / {count} · {hours(lesson['thoi_luong'])}</p>
<h1>Hoàng Đế Nội Kinh, bài {n}</h1>
<div class="chips">{chips}</div>
<p class="lead">{esc(lesson['tom_tat'])}</p>
<p class="meta">Nguồn chữ: {SOURCE_LABEL[lesson['nguon_loi']]} ·
<a href="{watch_url(vid, 0)}">Xem trên YouTube</a> ·
<a href="../text/bai-{lesson['slug']}.txt" download>Tải bản chữ (.txt)</a></p>
<div class="transcript">
{chr(10).join(body)}
</div>
{pager}
</article>
</div>
"""
    write(DOCS / "bai" / f"{lesson['slug']}.html",
          page(f"Bài {n} · {SITE_NAME}", content, depth=1, scripts=("lesson.js",)))


def plain_text(lesson, markdown):
    n = lesson["so"]
    title = f"Hoàng Đế Nội Kinh, bài {n}"
    link = watch_url(lesson["id"], 0).removesuffix("&t=0s")
    out = [f"# {title}" if markdown else title.upper(), ""]
    chapters = "; ".join(f"Thiên {c['so']}: {c['ten']}" for c in lesson["thien"])
    out += [chapters, "", lesson["tom_tat"], "", f"Video: {link}",
            f"Nguồn chữ: {SOURCE_LABEL[lesson['nguon_loi']]}", "",
            f"> {DISCLAIMER}" if markdown else f"Lưu ý: {DISCLAIMER}", ""]
    for i, p in enumerate(lesson["paras"]):
        if i in lesson["heads"]:
            name = lesson["heads"][i]
            out += [f"## {name}" if markdown else f"--- {name} ---", ""]
        stamp = clock(p["t"])
        if markdown:
            out += [f"[`{stamp}`]({watch_url(lesson['id'], p['t'])}) {p['text']}", ""]
        else:
            out += [f"[{stamp}] {p['text']}", ""]
    return "\n".join(out)


def build_home(lessons, chapters):
    total = sum(l["thoi_luong"] for l in lessons)
    words = sum(l["so_tu"] for l in lessons)
    by_number = {l["so"]: l for l in lessons}
    blocks = []
    for c in chapters:
        links = "".join(
            f'<a class="chip" href="bai/{by_number[n]["slug"]}.html">Bài {n}</a>' for n in c["bai"]
        )
        blocks.append(
            f'<li id="thien-{c["so"]}"><span class="num">{c["so"]}</span><div>'
            f'<h3>{esc(c["ten"])} <span class="han" lang="zh">{c["han"]}</span></h3>'
            f'<p>{esc(c["y"])}</p><div class="chips">{links}</div></div></li>'
        )
    cards = []
    for l in lessons:
        sections = " · ".join(esc(name) for name in l["heads"].values())
        names = ", ".join(esc(c["ten"]) for c in l["thien"])
        eyebrow = " · ".join(filter(None, [names, hours(l["thoi_luong"])]))
        cards.append(
            f'<a class="card" href="bai/{l["slug"]}.html"><span class="num">{l["so"]}</span><div>'
            f'<p class="eyebrow">{eyebrow}</p>'
            f'<h3>{esc(l["tom_tat"])}</h3><p class="sections">{sections}</p></div></a>'
        )
    content = f"""
<section class="hero">
<h1>{SITE_NAME}</h1>
<p class="lead">{SITE_SUB} về phần Tố Vấn, xếp theo từng thiên, kèm mốc thời gian để nghe lại đúng đoạn.</p>
<p class="meta">{len(lessons)} bài · {hours(total)} · khoảng {round(words / 1000)} nghìn chữ</p>
<form class="searchbar" action="tim-kiem.html">
<input type="search" name="q" placeholder="Tìm trong toàn bộ bài giảng, ví dụ: âm dương, mạch huyền" aria-label="Từ cần tìm">
<button>Tìm</button>
</form>
<p class="meta"><a href="text/toan-bo.txt" download>Tải toàn bộ bản chữ (.txt)</a></p>
</section>
<div class="tabs" role="tablist"><a href="#theo-thien">Theo thiên</a><a href="#theo-bai">Theo bài giảng</a></div>
<section id="theo-thien"><h2>Theo thiên trong sách Tố Vấn</h2><ol class="chapters">{''.join(blocks)}</ol></section>
<section id="theo-bai"><h2>Theo bài giảng</h2><div class="cards">{''.join(cards)}</div></section>
"""
    write(DOCS / "index.html", page(f"{SITE_NAME} · {SITE_SUB}", content, active="home"))


def build_search(lessons):
    data = [
        {"n": l["so"], "s": l["slug"], "p": [[p["anchor"], p["t"], p["text"]] for p in l["paras"]]}
        for l in lessons
    ]
    write(DOCS / "assets" / "search-index.js",
          "window.SEARCH_INDEX=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    content = """
<h1>Tìm kiếm</h1>
<form class="searchbar" id="form">
<input type="search" id="q" name="q" placeholder="Gõ có dấu hoặc không dấu" aria-label="Từ cần tìm" autofocus>
<button>Tìm</button>
</form>
<p class="meta">Gõ không dấu sẽ khớp mọi dấu. Gõ có dấu sẽ khớp đúng dấu. Dùng dấu <code>|</code> để tìm một trong nhiều cụm từ.</p>
<p id="status" aria-live="polite"></p>
<div id="results"></div>
<noscript><p>Trang tìm kiếm cần bật JavaScript.</p></noscript>
"""
    write(DOCS / "tim-kiem.html", page(f"Tìm kiếm · {SITE_NAME}", content, active="search",
                                       scripts=("search-index.js", "search.js")))


def build_terms(lessons):
    groups = []
    for group in read("terms.json"):
        rows = []
        for term in group["muc"]:
            patterns = [nfc(x) for x in term["mau"]]
            regex = re.compile(
                r"(?<!\w)(?:" + "|".join(re.escape(x) for x in sorted(patterns, key=len, reverse=True)) + r")(?!\w)",
                re.IGNORECASE,
            )
            hits = []
            for l in lessons:
                found = [(p, len(regex.findall(p["text"]))) for p in l["paras"]]
                count = sum(c for _, c in found)
                if count:
                    first = next(p for p, c in found if c)
                    hits.append((count, l, first))
            if not hits:
                continue
            total = sum(h[0] for h in hits)
            top = sorted(sorted(hits, key=lambda h: -h[0])[:6], key=lambda h: h[1]["so"])
            chips = "".join(
                f'<a class="chip" href="bai/{l["slug"]}.html#{p["anchor"]}">Bài {l["so"]} <small>{c}</small></a>'
                for c, l, p in top
            )
            query = esc("|".join(patterns))
            rows.append(
                f'<li><h3><a href="tim-kiem.html?q={query}">{esc(term["ten"])}</a> '
                f'<small>{total} lần · {len(hits)} bài</small></h3><div class="chips">{chips}</div></li>'
            )
        groups.append(f'<section><h2>{esc(group["nhom"])}</h2><ul class="terms">{"".join(rows)}</ul></section>')
    content = (
        "<h1>Thuật ngữ</h1><p class=\"lead\">Mỗi thuật ngữ kèm những bài nhắc đến nhiều nhất. "
        "Bấm tên thuật ngữ để xem mọi đoạn có nhắc.</p>"
        "<p class=\"meta\">Số lần đếm trên chữ chép tự động nên chỉ gần đúng.</p>" + "".join(groups)
    )
    write(DOCS / "thuat-ngu.html", page(f"Thuật ngữ · {SITE_NAME}", content, active="terms"))


def main():
    lessons, chapters = lesson_data()
    for folder in (DOCS / "bai", DOCS / "text", ROOT / "transcripts"):
        shutil.rmtree(folder, ignore_errors=True)
    for i, lesson in enumerate(lessons):
        build_lesson(lesson, lessons[i - 1] if i else None, lessons[i + 1] if i + 1 < len(lessons) else None,
                     len(lessons))
        write(ROOT / "transcripts" / f"bai-{lesson['slug']}.md", plain_text(lesson, markdown=True))
        write(DOCS / "text" / f"bai-{lesson['slug']}.txt", plain_text(lesson, markdown=False))
    write(DOCS / "text" / "toan-bo.txt",
          "\n\n".join(plain_text(l, markdown=False) for l in lessons))
    build_home(lessons, chapters)
    build_search(lessons)
    build_terms(lessons)
    write(DOCS / ".nojekyll", "")
    print(f"Xong: {len(lessons)} bài, {sum(len(l['paras']) for l in lessons)} đoạn, "
          f"{sum(l['so_tu'] for l in lessons)} chữ")


if __name__ == "__main__":
    main()
