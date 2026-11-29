"""Dựng bản chép lời (transcripts/) và trang web tĩnh (docs/) từ dữ liệu trong data/.

Chạy: python3 scripts/build.py     (chỉ cần thư viện chuẩn)
"""
import json
import re
import shutil

import synthesis
from layout import (DISCLAIMER, DOCS, SITE_NAME, SITE_SUB, SOURCE_LABEL, esc, hours, nfc, page, read,
                    watch_url, write, write_redirect)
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


def build_lesson(lesson, prev, nxt, count, topics):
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
        f'<a class="chip" href="../he-thong/theo-thien.html#thien-{c["so"]}">Thiên {c["so"]}: {esc(c["ten"])}</a>'
        for c in lesson["thien"]
    )
    links = "".join(
        f'<a class="chip" href="../he-thong/{slug}.html{f"#muc-{k}" if k else ""}">{esc(name)}</a>'
        for slug, name, k, _ in topics
    )
    in_topics = f'<div class="chips in-topics"><span>Có trong chuyên đề:</span>{links}</div>' if links else ""

    def step(other, label, cls):
        if not other:
            return "<span></span>"
        return f'<a class="{cls}" href="{other["slug"]}.html"><small>{label}</small>Bài {other["so"]}</a>'

    pager = f'<nav class="pager">{step(prev, "← Bài trước", "prev")}{step(nxt, "Bài sau →", "next")}</nav>'
    warning, summary = synthesis.lesson_blocks(lesson)
    names = ([("y", "Ý chính", "")] if summary else []) + [("chu", "Lời giảng", ""), ("muc", "Các mục", "narrow")]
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
{in_topics}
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
          page(f"Bài {n} · {SITE_NAME}", content, depth=1, active="lessons", scripts=("lesson.js", "tabs.js")))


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


def build_start(lessons):
    total = sum(l["thoi_luong"] for l in lessons)
    topics = sum(len(slugs) for _, slugs in synthesis.MAP)
    warnings = sum(len(l["ghi_chu"]["than_trong"]) for l in lessons)
    core = synthesis.sections((synthesis.DATA / "tong-ket.md").read_text())[synthesis.CORE]
    entries = "".join(
        f'<a href="{href}"><strong>{name}</strong><span>{desc}</span></a>'
        for href, name, desc in (
            ("chuyen-de.html", "Học theo hệ thống", f"Sơ đồ {len(synthesis.MAP)} chặng, {topics} chuyên đề."),
            ("bai-giang.html", "Nghe theo bài", f"{len(lessons)} bài, kèm video và ý chính."),
            ("tra-cuu.html", "Tra cứu", "Thuật ngữ và tìm trong toàn bộ nội dung."),
        )
    )
    content = f"""
<section class="hero">
<h1>{SITE_NAME}</h1>
<p class="lead">{SITE_SUB} về sách Tố Vấn: {len(lessons)} bài, {round(total / 3600)} giờ.</p>
<form class="searchbar" action="tra-cuu.html">
<input type="search" name="q" placeholder="Tìm: âm dương, mạch huyền…" aria-label="Từ cần tìm">
<button>Tìm</button>
</form>
</section>
<div class="shortcuts entries">{entries}</div>
<article class="doc">
<h2>11 điều cốt lõi</h2>
{synthesis.note_box("he-thong/")}
{synthesis.render(core, "")}
<a class="alert" href="he-thong/than-trong.html"><strong>Cần thận trọng:</strong> {warnings} điều nên đọc trước khi áp dụng.</a>
</article>
"""
    write(DOCS / "index.html", page(f"{SITE_NAME} · {SITE_SUB}", content, active="start"))


def build_lessons_index(lessons, chapters):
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
<h1>Bài giảng</h1>
<div class="tabbar" role="tablist" hidden><button type="button" role="tab" data-tab="bai">Theo bài</button><button type="button" role="tab" data-tab="thien">Theo thiên</button></div>
<section data-panel="bai"><div class="cards">{''.join(cards)}</div></section>
<section data-panel="thien"><ol class="chapters">{''.join(blocks)}</ol></section>
"""
    write(DOCS / "bai-giang.html",
          page(f"Bài giảng · {SITE_NAME}", content, active="lessons", scripts=("tabs.js",)))


def plain_text(lines):
    """Chữ thuần của một mục chuyên đề: bỏ dẫn nguồn, dấu định dạng, hàng kẻ và cột "Dẫn" của bảng."""
    out = []
    for line in lines:
        if line.startswith("|"):
            cells = [synthesis.CITE.sub("", c).strip() for c in line.strip().strip("|").split("|")]
            line = " · ".join(c for c in cells if c and c != "Dẫn" and not re.fullmatch(r":?-+:?", c))
        else:
            line = synthesis.CITE.sub("", line.removeprefix("- ")).replace("**", "").strip()
        if line:
            out.append(line if line[-1] in ".?!:" else line + ".")
    return nfc(" ".join(out))


def build_search_data(lessons, groups):
    terms = []
    for group in groups:
        for term in group["muc"]:
            definition = synthesis.refs(term.get("dinh_nghia", ""))[0]
            terms.append({"id": term["id"], "ten": term["ten"], "mau": term["mau"],
                          "dinh_nghia": " ".join(definition.split()), "xem": term.get("xem", ""),
                          "nhom": group["nhom"]})
    topics = [
        {"slug": t["slug"], "ten": t["ten"],
         "muc": [[k, head, plain_text(lines)] for k, head, lines in synthesis.outline(t["body"])
                 if k or plain_text(lines)]}
        for t in synthesis.load_topics()
    ]
    notes = [
        {"n": l["so"], "s": l["slug"], "k": k, "text": r["text"]}
        for l in lessons for k, r in enumerate(l["ghi_chu"]["y"], 1)
    ]
    paras = [
        {"n": l["so"], "s": l["slug"], "p": [[p["anchor"], p["t"], p["text"]] for p in l["paras"]]}
        for l in lessons
    ]
    data = {"terms": terms, "topics": topics, "notes": notes, "lessons": paras}
    write(DOCS / "assets" / "search-index.js",
          "window.SEARCH_DATA=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")


def mentions(term, lessons):
    """[(số lần, bài, đoạn đầu tiên có nhắc)] của một thuật ngữ trong lời giảng."""
    regex = synthesis.term_regex(term["mau"])
    hits = []
    for l in lessons:
        found = [(p, len(regex.findall(p["text"]))) for p in l["paras"]]
        count = sum(c for _, c in found)
        if count:
            first = next(p for p, c in found if c)
            hits.append((count, l, first))
    return hits


def term_card(term, hits):
    """Một thuật ngữ trên trang Tra cứu: định nghĩa, chuyên đề và các bài nhắc nhiều nhất."""
    top = sorted(sorted(hits, key=lambda h: -h[0])[:6], key=lambda h: h[1]["so"])
    chips = []
    if "xem" in term:
        slug, anchor = term["xem"].split("#")
        chips.append(f'<a class="chip see" href="he-thong/{slug}.html#{anchor}">Xem chuyên đề</a>')
    if term.get("canh_bao"):
        chips.append('<a class="chip danger" href="he-thong/than-trong.html">Cần thận trọng</a>')
    chips += [f'<a class="chip" href="bai/{l["slug"]}.html#{p["anchor"]}">Bài {l["so"]} <small>{c}</small></a>'
              for c, l, p in top]
    name = esc(term["ten"])
    if hits:  # bấm tên để xem mọi đoạn có nhắc
        query = esc("|".join(nfc(x) for x in term["mau"]))
        count = f'<small>{sum(h[0] for h in hits)} lần · {len(hits)} bài</small>'
        name = f'<a href="tra-cuu.html?q={query}">{name}</a> {count}'
    definition = f'<p>{synthesis.inline(term["dinh_nghia"], "")}</p>' if "dinh_nghia" in term else ""
    return f'<div id="{term["id"]}"><h3>{name}</h3>{definition}<div class="chips">{"".join(chips)}</div></div>'


def build_lookup(lessons, groups):
    shown = []
    for group in groups:
        rows = [(term, mentions(term, lessons)) for term in group["muc"]]
        # Thuật ngữ không có định nghĩa mà cũng không bài nào nhắc thì không có gì để hiện.
        rows = [(term, hits) for term, hits in rows if hits or "dinh_nghia" in term]
        shown.append((group["nhom"], rows))
    build_search_data(lessons, [{"nhom": name, "muc": [term for term, _ in rows]} for name, rows in shown])
    glossary = "".join(
        f'<section><h2>{esc(name)}</h2><div class="terms">'
        f'{"".join(term_card(term, hits) for term, hits in rows)}</div></section>'
        for name, rows in shown
    )
    note = synthesis.note_box("he-thong/", f"Định nghĩa, chuyên đề và ý chính {synthesis.REVIEW}")
    content = f"""
<h1>Tra cứu</h1>
<form class="searchbar" id="form" action="tra-cuu.html">
<input type="search" id="q" name="q" placeholder="Gõ có dấu hoặc không dấu" aria-label="Từ cần tìm">
<button>Tìm</button>
</form>
{note}
<noscript><p>Tìm kiếm cần bật JavaScript.</p></noscript>
<p id="status" aria-live="polite"></p>
<div id="results"></div>
<div id="glossary">{glossary}</div>
"""
    write(DOCS / "tra-cuu.html", page(f"Tra cứu · {SITE_NAME}", content, active="lookup",
                                      scripts=("search-index.js", "search.js")))


def main():
    lessons, chapters = lesson_data()
    synthesis.load_notes(lessons)
    for folder in (DOCS / "bai", DOCS / "text", DOCS / "he-thong", ROOT / "transcripts"):
        shutil.rmtree(folder, ignore_errors=True)
    terms = synthesis.load_terms()
    backlinks = synthesis.topic_backlinks()
    for i, lesson in enumerate(lessons):
        build_lesson(lesson, lessons[i - 1] if i else None, lessons[i + 1] if i + 1 < len(lessons) else None,
                     len(lessons), backlinks.get(lesson["so"], []))
        write(ROOT / "transcripts" / f"bai-{lesson['slug']}.md", transcript_markdown(lesson))
    build_start(lessons)
    build_lessons_index(lessons, chapters)
    build_lookup(lessons, terms)
    synthesis.build(lessons, chapters, terms)
    for old, new in (("tong-hop.html", "chuyen-de.html"), ("tim-kiem.html", "tra-cuu.html"),
                     ("thuat-ngu.html", "tra-cuu.html")):
        write_redirect(DOCS / old, new)
    write(DOCS / ".nojekyll", "")
    print(f"Xong: {len(lessons)} bài, {sum(len(l['paras']) for l in lessons)} đoạn, "
          f"{sum(l['so_tu'] for l in lessons)} chữ")


if __name__ == "__main__":
    main()
