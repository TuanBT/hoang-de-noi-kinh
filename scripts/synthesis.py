"""Phần tổng hợp: đọc data/tonghop/ và dựng các trang hệ thống kiến thức.

Dẫn nguồn trong file dữ liệu:
  {giây}      trong data/tonghop/bai/NN.md (mốc của chính bài đó)
  {bài:giây}  ở các file còn lại
Mốc không hợp lệ làm việc dựng web dừng lại.
"""
import re

from layout import DOCS, SITE_NAME, esc, page, watch_url, write
from transcript import ROOT, clock

DATA = ROOT / "data" / "tonghop"
CITE = re.compile(r"\{(?:(\d+):)?(\d+)\}")
NOTE = ("Phần tổng hợp do AI biên soạn từ bản chép lời, chưa được người có chuyên môn rà soát. "
        "Nội dung ghi lại quan niệm Đông y cổ truyền và ý kiến của người giảng, không phải khuyến cáo y khoa.")
SECTIONS = {"Ý chính": "y", "Chuyện lâm sàng và vị thuốc": "chuyen", "Cần thận trọng": "than_trong"}
# Sơ đồ hệ thống: từng chặng và các chuyên đề thuộc chặng đó.
MAP = (
    ("Nền tảng lý luận", ("am-duong", "ngu-hanh")),
    ("Cơ thể", ("tang-phu", "kinh-lac")),
    ("Bệnh sinh ra", ("nguyen-nhan",)),
    ("Nhận ra bệnh", ("vong-van", "mach")),
    ("Chữa và giữ gìn", ("tri-phap", "duong-sinh")),
)

_lessons = {}


# ---------- dẫn nguồn ----------

def paragraph_at(number, seconds):
    """Đoạn chép lời chứa mốc giây của một bài."""
    lesson = _lessons.get(number)
    if lesson is None or not 0 <= seconds <= lesson["thoi_luong"]:
        raise SystemExit(f"Dẫn nguồn không hợp lệ: bài {number}, giây {seconds}")
    found = lesson["paras"][0]
    for p in lesson["paras"]:
        if p["t"] > seconds + 2:
            break
        found = p
    return found


def refs(text, default=None):
    """Tách chữ và danh sách (bài, giây)."""
    found = []
    for number, seconds in CITE.findall(text):
        if not number and default is None:
            raise SystemExit(f"Thiếu số bài trong dẫn nguồn: {text}")
        found.append((int(number or default), int(seconds)))
    return CITE.sub("", text).strip(), found


def cite_link(number, seconds, base):
    p = paragraph_at(number, seconds)
    return (f'<a class="cite" href="{base}bai/{_lessons[number]["slug"]}.html#{p["anchor"]}" '
            f'title="Đọc đoạn này">B{number} {clock(p["t"])}</a>')


def inline(text, base):
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(text))

    def link(match):
        if not match[1]:
            raise SystemExit(f"Thiếu số bài trong dẫn nguồn: {text}")
        return cite_link(int(match[1]), int(match[2]), base)

    return CITE.sub(link, out)


# ---------- ý chính từng bài ----------

def load_notes(lessons):
    _lessons.clear()
    _lessons.update({l["so"]: l for l in lessons})
    for lesson in lessons:
        notes = {key: [] for key in SECTIONS.values()}
        path = DATA / "bai" / f"{lesson['slug']}.md"
        key = None
        for line in path.read_text().splitlines() if path.exists() else []:
            if line.startswith("## "):
                key = SECTIONS[line[3:].strip()]
            elif line.startswith("- "):
                claim, _, warning = line[2:].partition("=>")
                text, found = refs(claim, default=lesson["so"])
                if not found or (key == "than_trong" and not warning.strip()):
                    raise SystemExit(f"{path.name}: dòng thiếu mốc hoặc lời lưu ý: {line}")
                for ref in found:
                    paragraph_at(*ref)
                notes[key].append({"text": text, "refs": found, "luu_y": warning.strip()})
        lesson["ghi_chu"] = notes


def _seek_link(number, seconds):
    """Liên kết trên trang của chính bài đó: phát video và cuộn tới đoạn chữ."""
    p = paragraph_at(number, seconds)
    return (f'<a class="cite" href="#{p["anchor"]}" data-seek="{p["t"]}" '
            f'title="Nghe và đọc đoạn này">{clock(p["t"])}</a>')


def _warning(item, links):
    return (f'<li><p><span class="said">Lời giảng:</span> {esc(item["text"].removeprefix("Lời giảng "))} {links}</p>'
            f'<p><span class="note">Lưu ý:</span> {esc(item["luu_y"])}</p></li>')


def lesson_blocks(lesson):
    notes, n = lesson["ghi_chu"], lesson["so"]

    def items(rows):
        return "".join(
            f'<li>{esc(r["text"])} {"".join(_seek_link(*ref) for ref in r["refs"])}</li>' for r in rows)

    out = []
    if notes["than_trong"]:
        warnings = "".join(_warning(r, "".join(_seek_link(*ref) for ref in r["refs"])) for r in notes["than_trong"])
        out.append(f'<details class="warn" open><summary>Cần thận trọng ({len(notes["than_trong"])})</summary>'
                   f'<ul>{warnings}</ul></details>')
    if notes["y"]:
        out.append(f'<section class="summary" id="y-chinh"><h2>Ý chính của bài</h2><ul>{items(notes["y"])}</ul></section>')
    if notes["chuyen"]:
        out.append(f'<section class="summary"><h2>Chuyện lâm sàng và vị thuốc</h2>'
                   f'<p class="meta">Lời kể và cách làm của người giảng, không phải hướng dẫn điều trị.</p>'
                   f'<ul>{items(notes["chuyen"])}</ul></section>')
    return "\n".join(out)


# ---------- chuyên đề ----------

def render(markdown, base):
    """Bộ chuyển Markdown tối giản: tiêu đề, đoạn, danh sách, bảng."""
    out, items, rows = [], [], []

    def flush():
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i, base)}</li>" for i in items) + "</ul>")
            items.clear()
        if rows:
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            head, body = cells[0], cells[2:]
            if any(len(r) != len(head) for r in body):
                raise SystemExit(f"Bảng lệch số cột: {rows[0]}")
            out.append('<div class="table"><table><thead><tr>' +
                       "".join(f"<th>{inline(c, base)}</th>" for c in head) + "</tr></thead><tbody>" +
                       "".join("<tr>" + "".join(f"<td>{inline(c, base)}</td>" for c in r) + "</tr>" for r in body) +
                       "</tbody></table></div>")
            rows.clear()

    heading = 0
    for line in markdown.splitlines():
        if line.startswith("- "):
            if rows:
                flush()
            items.append(line[2:])
        elif line.startswith("|"):
            if items:
                flush()
            rows.append(line)
        else:
            flush()
            if line.startswith("## "):
                heading += 1
                out.append(f'<h2 id="muc-{heading}">{inline(line[3:], base)}</h2>')
            elif line.strip():
                out.append(f"<p>{inline(line, base)}</p>")
    flush()
    return "\n".join(out)


def load_topics():
    topics = []
    for path in sorted((DATA / "chu-de").glob("*.md")):
        title, desc, *body = path.read_text().split("\n")
        body = "\n".join(body)
        topics.append({"slug": path.stem.split("-", 1)[1], "ten": title.removeprefix("# "),
                       "mo_ta": desc.removeprefix("> "), "body": body, "so_dan": len(CITE.findall(body))})
    missing = {t["slug"] for t in topics} ^ {slug for _, slugs in MAP for slug in slugs}
    if missing:
        raise SystemExit(f"Sơ đồ và chuyên đề không khớp: {missing}")
    return topics


def load_chapters(chapters):
    blocks = {}
    current = None
    for line in (DATA / "thien.md").read_text().splitlines():
        if line.startswith("## "):
            current = blocks.setdefault(int(line[3:]), [])
        elif line.startswith("- "):
            current.append(line[2:])
    return [(c, blocks.get(c["so"], [])) for c in chapters]


def _shell(title, content, path, depth=1):
    note = f'<p class="note-box">{NOTE} <a href="{"" if depth else "he-thong/"}than-trong.html">Xem trang Cần thận trọng</a>.</p>'
    write(DOCS / path, page(f"{title} · {SITE_NAME}", note + content, depth=depth, active="summary"))


def build(lessons, chapters):
    topics = load_topics()
    by_slug = {t["slug"]: t for t in topics}
    order = [by_slug[slug] for _, slugs in MAP for slug in slugs]

    for i, topic in enumerate(order):
        heads = re.findall(r"^## (.+)$", topic["body"], re.M)
        toc = "".join(f'<a class="chip" href="#muc-{k}">{esc(h)}</a>' for k, h in enumerate(heads, 1))
        step = []
        for other, label, cls in ((order[i - 1] if i else None, "← Trước", "prev"),
                                  (order[i + 1] if i + 1 < len(order) else None, "Tiếp →", "next")):
            step.append(f'<a class="{cls}" href="{other["slug"]}.html"><small>{label}</small>{esc(other["ten"])}</a>'
                        if other else "<span></span>")
        _shell(topic["ten"], f"""<article class="doc">
<p class="eyebrow"><a href="../tong-hop.html">Tổng hợp</a> · Chuyên đề {i + 1} / {len(order)}</p>
<h1>{esc(topic["ten"])}</h1>
<p class="lead">{esc(topic["mo_ta"])}</p>
<div class="chips">{toc}</div>
{render(topic["body"], "../")}
<nav class="pager">{''.join(step)}</nav>
</article>""", f"he-thong/{topic['slug']}.html")

    # Tóm tắt theo thiên
    parts = []
    for c, points in load_chapters(chapters):
        links = "".join(f'<a class="chip" href="../bai/{_lessons[n]["slug"]}.html">Bài {n}</a>' for n in c["bai"])
        bullets = "".join("<li>" + inline(point, "../") + "</li>" for point in points)
        parts.append(f'<h2 id="thien-{c["so"]}">Thiên {c["so"]}. {esc(c["ten"])} '
                     f'<span class="han" lang="zh">{c["han"]}</span></h2><div class="chips">{links}</div>'
                     f'<ul>{bullets}</ul>')
    _shell("Tóm tắt theo thiên", f'<article class="doc"><p class="eyebrow"><a href="../tong-hop.html">Tổng hợp</a></p>'
           f'<h1>Tóm tắt 19 thiên</h1>{"".join(parts)}</article>', "he-thong/theo-thien.html")

    # Hai trang gom từ ghi chú từng bài
    def gathered(key, title, lead, path, as_warning):
        parts, total = [], 0
        for lesson in lessons:
            rows = lesson["ghi_chu"][key]
            if not rows:
                continue
            total += len(rows)
            lis = []
            for r in rows:
                links = "".join(cite_link(*ref, "../") for ref in r["refs"])
                lis.append(_warning(r, links) if as_warning else f'<li>{esc(r["text"])} {links}</li>')
            parts.append(f'<h2>Bài {lesson["so"]}</h2><ul>{"".join(lis)}</ul>')
        cls = "doc warnings" if as_warning else "doc"
        _shell(title, f'<article class="{cls}"><p class="eyebrow"><a href="../tong-hop.html">Tổng hợp</a></p>'
               f'<h1>{title}</h1><p class="lead">{lead}</p>{"".join(parts)}</article>', path)
        return total

    cases = gathered("chuyen", "Chuyện lâm sàng và vị thuốc",
                     "Lời kể và cách làm của người giảng, gom theo bài. Không phải hướng dẫn điều trị.",
                     "he-thong/ca-benh.html", False)
    warnings = gathered("than_trong", "Cần thận trọng",
                        "Những điều trong bài giảng trái với y học hiện đại hoặc có thể gây hại nếu làm theo. "
                        "Danh sách này chưa chắc đầy đủ. Đang dùng thuốc thì đừng tự ý bỏ; cấp cứu thì đến bệnh viện.",
                        "he-thong/than-trong.html", True)

    # Trang tổng
    stages = []
    for step, (name, slugs) in enumerate(MAP, 1):
        cards = "".join(f'<a href="he-thong/{s}.html"><strong>{esc(by_slug[s]["ten"])}</strong>'
                        f'<span>{esc(by_slug[s]["mo_ta"])}</span></a>' for s in slugs)
        stages.append(f'<li><h3><span>{step}</span>{name}</h3><div>{cards}</div></li>')
    ideas = sum(len(l["ghi_chu"]["y"]) for l in lessons)
    overview = (DATA / "tong-ket.md").read_text().replace(
        "trang **Cần thận trọng**", "trang **Cần thận trọng** bên dưới")
    _shell("Tổng hợp", f"""<article class="doc wide">
<h1>Tổng hợp và hệ thống kiến thức</h1>
<p class="lead">{len(lessons)} bài giảng, {ideas} ý chính, mỗi ý dẫn về đúng đoạn trong video.</p>
<p><a href="text/tong-hop.md" download>Tải toàn bộ phần tổng hợp (.md)</a></p>
<h2>Sơ đồ hệ thống</h2>
<ol class="map">{''.join(stages)}</ol>
<div class="shortcuts">
<a href="he-thong/theo-thien.html"><strong>Tóm tắt 19 thiên</strong><span>Đi theo trình tự sách Tố Vấn.</span></a>
<a href="he-thong/ca-benh.html"><strong>Chuyện lâm sàng và vị thuốc</strong><span>{cases} mục gom từ các bài.</span></a>
<a class="danger" href="he-thong/than-trong.html"><strong>Cần thận trọng</strong><span>{warnings} điều nên đọc trước khi áp dụng.</span></a>
</div>
{render(overview, "")}
<h2>Ý chính từng bài</h2>
<ol class="lesson-list">{''.join(f'<li><a href="bai/{l["slug"]}.html#y-chinh">Bài {l["so"]}</a> {esc(l["tom_tat"])}</li>' for l in lessons)}</ol>
</article>""", "tong-hop.html", depth=0)

    export(lessons, chapters, order)


# ---------- một file Markdown để tải, in hoặc đọc trên GitHub ----------

def export(lessons, chapters, order):
    def link(match, default=None):
        number, seconds = int(match[1] or default), int(match[2])
        p = paragraph_at(number, seconds)
        return f"[B{number} {clock(p['t'])}]({watch_url(_lessons[number]['id'], p['t'])}) "

    def convert(text, default=None):
        return CITE.sub(lambda m: link(m, default), text)

    out = [f"# {SITE_NAME}: tổng hợp bài giảng", "", f"> {NOTE}", "", "# Tổng kết", "",
           convert((DATA / "tong-ket.md").read_text())]
    for topic in order:
        out += [f"# {topic['ten']}", "", f"> {topic['mo_ta']}", convert(topic["body"]), ""]
    out += ["# Tóm tắt theo thiên", ""]
    for c, points in load_chapters(chapters):
        out += [f"## Thiên {c['so']}. {c['ten']}", ""] + [f"- {convert(p)}" for p in points] + [""]
    out += ["# Ý chính từng bài", ""]
    for lesson in lessons:
        out += [f"## Bài {lesson['so']}", "", lesson["tom_tat"], ""]
        for title, key in SECTIONS.items():
            rows = lesson["ghi_chu"][key]
            if not rows:
                continue
            out += [f"### {title}", ""]
            for r in rows:
                cites = " ".join(
                    f"[{clock(paragraph_at(*ref)['t'])}]({watch_url(lesson['id'], paragraph_at(*ref)['t'])})"
                    for ref in r["refs"])
                tail = f" **Lưu ý:** {r['luu_y']}" if r["luu_y"] else ""
                out.append(f"- {r['text']} {cites}{tail}")
            out.append("")
    text = "\n".join(out) + "\n"
    write(DOCS / "text" / "tong-hop.md", text)
    write(ROOT / "TONG-HOP.md", text)
