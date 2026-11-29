"""Dựng bản chép lời (transcripts/) và trang web tĩnh (docs/) từ dữ liệu trong data/.

Chạy: python3 scripts/build.py     (chỉ cần thư viện chuẩn)
"""
import json
import re
import shutil

import synthesis
from layout import (DISCLAIMER, DOCS, SITE_NAME, SITE_SUB, SOURCE_LABEL, esc, hours, nfc, page, read,
                    watch_url, write)
from transcript import ROOT, clock, load_videos, paragraphs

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
    warning, summary = synthesis.lesson_blocks(lesson)
    names = ([("y", "Ý chính", "")] if summary else []) + [("chu", "Lời giảng", ""), ("muc", "Mục lục", "narrow")]
    tabs = "".join(f'<button type="button" role="tab" class="{cls}" data-tab="{key}">{label}</button>'
                   for key, label, cls in names)
    summary_panel = f'<div data-panel="y">{summary}</div>' if summary else ""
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
{warning}
<div class="tabbar" role="tablist" hidden>{tabs}</div>
{summary_panel}
<div class="transcript" data-panel="chu">
{chr(10).join(body)}
</div>
<ol class="toc-list" data-panel="muc" hidden>{''.join(toc)}</ol>
{pager}
</article>
</div>
"""
    write(DOCS / "bai" / f"{lesson['slug']}.html",
          page(f"Bài {n} · {SITE_NAME}", content, depth=1, scripts=("lesson.js", "tabs.js")))


def transcript_markdown(lesson):
    link = watch_url(lesson["id"], 0).removesuffix("&t=0s")
    chapters = "; ".join(f"Thiên {c['so']}: {c['ten']}" for c in lesson["thien"])
    out = [f"# Hoàng Đế Nội Kinh, bài {lesson['so']}", "", chapters, "", lesson["tom_tat"], "", f"Video: {link}",
           f"Nguồn chữ: {SOURCE_LABEL[lesson['nguon_loi']]}", "", f"> {DISCLAIMER}", ""]
    for i, p in enumerate(lesson["paras"]):
        if i in lesson["heads"]:
            out += [f"## {lesson['heads'][i]}", ""]
        out += [f"[`{clock(p['t'])}`]({watch_url(lesson['id'], p['t'])}) {p['text']}", ""]
    return "\n".join(out)


def build_home(lessons, chapters):
    total = sum(l["thoi_luong"] for l in lessons)
    by_number = {l["so"]: l for l in lessons}
    blocks = []
    for c in chapters:
        links = "".join(
            f'<a class="chip" href="bai/{by_number[n]["slug"]}.html">Bài {n}</a>' for n in c["bai"]
        )
        blocks.append(
            f'<li id="thien-{c["so"]}"><span class="num">{c["so"]}</span><div>'
            f'<h3>{esc(c["ten"])} <span class="han" lang="zh">{c["han"]}</span></h3>'
            f'<p>{esc(c["y"])}</p><div class="chips">{links}'
            f'<a class="more-link" href="he-thong/theo-thien.html#thien-{c["so"]}">Đọc tóm tắt thiên →</a></div></div></li>'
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
<p class="meta">{len(lessons)} bài · {hours(total)}</p>
<form class="searchbar" action="tim-kiem.html">
<input type="search" name="q" placeholder="Tìm: âm dương, mạch huyền…" aria-label="Từ cần tìm">
<button>Tìm</button>
</form>
</section>
<a class="feature" href="tong-hop.html"><strong>Tổng hợp và hệ thống kiến thức →</strong>
<span>Sơ đồ, 9 chuyên đề, bảng tra, tóm tắt từng thiên.</span></a>
<div class="tabbar" role="tablist" hidden><button type="button" role="tab" data-tab="bai">Theo bài giảng</button><button type="button" role="tab" data-tab="thien">Theo thiên</button></div>
<section data-panel="bai"><div class="cards">{''.join(cards)}</div></section>
<section data-panel="thien"><ol class="chapters">{''.join(blocks)}</ol></section>
"""
    write(DOCS / "index.html", page(f"{SITE_NAME} · {SITE_SUB}", content, active="home", scripts=("tabs.js",)))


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
<input type="search" id="q" name="q" placeholder="Gõ có dấu hoặc không dấu" aria-label="Từ cần tìm">
<button>Tìm</button>
</form>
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
        "<h1>Thuật ngữ</h1><p class=\"lead\">Bấm tên thuật ngữ để xem mọi đoạn có nhắc.</p>" + "".join(groups)
    )
    write(DOCS / "thuat-ngu.html", page(f"Thuật ngữ · {SITE_NAME}", content, active="terms"))


def main():
    lessons, chapters = lesson_data()
    synthesis.load_notes(lessons)
    for folder in (DOCS / "bai", DOCS / "text", DOCS / "he-thong", ROOT / "transcripts"):
        shutil.rmtree(folder, ignore_errors=True)
    for i, lesson in enumerate(lessons):
        build_lesson(lesson, lessons[i - 1] if i else None, lessons[i + 1] if i + 1 < len(lessons) else None,
                     len(lessons))
        write(ROOT / "transcripts" / f"bai-{lesson['slug']}.md", transcript_markdown(lesson))
    build_home(lessons, chapters)
    build_search(lessons)
    build_terms(lessons)
    synthesis.build(lessons, chapters)
    write(DOCS / ".nojekyll", "")
    print(f"Xong: {len(lessons)} bài, {sum(len(l['paras']) for l in lessons)} đoạn, "
          f"{sum(l['so_tu'] for l in lessons)} chữ")


if __name__ == "__main__":
    main()
