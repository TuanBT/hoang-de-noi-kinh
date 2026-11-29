"""Phần tổng hợp: đọc data/tonghop/ và dựng các trang hệ thống kiến thức.

Dẫn nguồn trong file dữ liệu:
  {giây}      trong data/tonghop/bai/NN.md (mốc của chính bài đó)
  {bài:giây}  ở các file còn lại
Mốc không hợp lệ làm việc dựng web dừng lại.
"""
import re
import unicodedata

from layout import DOCS, SITE_NAME, esc, nfc, page, read, watch_url, write
from transcript import ROOT, clock

DATA = ROOT / "data" / "tonghop"
CORE = "Mười một điều cốt lõi"  # mục của tong-ket.md hiện ở trang Bắt đầu
OVERVIEW = ("Khoá giảng đi tới đâu", "Lập trường riêng của người giảng")  # các mục hiện ở trang Chuyên đề
CITE = re.compile(r"\{(?:(\d+):)?(\d+)\}")
REVIEW = "do AI biên soạn từ lời giảng, chưa được người có chuyên môn rà soát, không phải khuyến cáo y khoa."
NOTE = f"Phần chuyên đề và ý chính {REVIEW}"
SECTIONS = {"Ý chính": "y", "Chuyện lâm sàng và vị thuốc": "chuyen", "Cần thận trọng": "than_trong"}
# Sơ đồ hệ thống: từng chặng và các chuyên đề thuộc chặng đó.
MAP = (
    ("Nền tảng lý luận", ("am-duong", "ngu-hanh")),
    ("Cơ thể", ("tang-phu", "kinh-lac")),
    ("Bệnh sinh ra", ("nguyen-nhan",)),
    ("Nhận ra bệnh", ("vong-van", "mach")),
    ("Chữa và giữ gìn", ("tri-phap", "duong-sinh")),
)

NO_DEFINITION = ("Bệnh chứng", "Vị thuốc")  # nhóm thuật ngữ bài giảng không định nghĩa
MAX_DEFINITION = 35  # số chữ tối đa của một định nghĩa
# Cụm từ chứa tên tạng một chữ nhưng mang nghĩa khác: không nối.
NOT_TERMS = ("cẩn thận", "thận trọng", "trọng tâm", "tĩnh tâm", "trung tâm", "quan tâm", "tâm trạng",
             "can thiệp", "can đảm")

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
            f'title="Đọc đoạn này">Bài {number} · {clock(p["t"])}</a>')


def inline(text, base, linker=None):
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(text))
    if linker:  # trước khi chèn nhãn mốc, để không nối vào trong liên kết khác
        out = linker(out)

    def link(match):
        if not match[1]:
            raise SystemExit(f"Thiếu số bài trong dẫn nguồn: {text}")
        return cite_link(int(match[1]), int(match[2]), base)

    return CITE.sub(link, out)


# ---------- thuật ngữ ----------

def slugify(name):
    plain = unicodedata.normalize("NFD", name.lower().replace("đ", "d"))
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def term_regex(patterns):
    """Khớp nguyên từ một trong các cụm, không phân biệt hoa thường, cụm dài được thử trước."""
    ordered = sorted((nfc(x) for x in patterns), key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(x) for x in ordered) + r")(?!\w)", re.IGNORECASE)


def load_terms():
    """Các nhóm thuật ngữ trong data/terms.json, đã kiểm tra định nghĩa, dẫn nguồn và mục chuyên đề."""
    groups = read("terms.json")
    anchors = {f"{t['slug']}#muc-{k}" for t in load_topics() for k, _, _ in outline(t["body"]) if k}
    seen = set()
    for group in groups:
        for term in group["muc"]:
            name = term["ten"]
            term["id"] = f"tn-{slugify(name)}"
            if term["id"] in seen:
                raise SystemExit(f"Thuật ngữ trùng mốc neo: {name}")
            seen.add(term["id"])
            if "xem" in term and term["xem"] not in anchors:
                raise SystemExit(f"Thuật ngữ {name}: không có mục chuyên đề {term['xem']}")
            definition = term.get("dinh_nghia")
            if definition is None:
                if group["nhom"] not in NO_DEFINITION:
                    raise SystemExit(f"Thuật ngữ {name}: thiếu định nghĩa")
                continue
            text, found = refs(definition)
            if not found:
                raise SystemExit(f"Thuật ngữ {name}: định nghĩa thiếu dẫn nguồn")
            for ref in found:
                paragraph_at(*ref)
            if len(text.split()) > MAX_DEFINITION:
                raise SystemExit(f"Thuật ngữ {name}: định nghĩa dài quá {MAX_DEFINITION} chữ")
    return groups


def term_linker(groups, slug):
    """Hàm nối lần xuất hiện đầu tiên trên trang của mỗi thuật ngữ sang trang Tra cứu.

    Mỗi trang dùng một hàm riêng. Thuật ngữ được giải thích ngay ở chuyên đề `slug` thì không nối.
    """
    terms = [term for group in groups for term in group["muc"]]
    # "mau_noi": mẫu chỉ dùng để nối (tên tạng một chữ), không dùng để đếm và tìm.
    owner = {nfc(p).lower(): term for term in terms for p in term["mau"] + term.get("mau_noi", [])}
    owner.update({phrase: None for phrase in NOT_TERMS})
    regex = term_regex(owner)
    done = {term["id"] for term in terms if term.get("xem", "").split("#")[0] == slug}

    def wrap(match):
        term = owner[match[0].lower()]
        if term is None or term["id"] in done:
            return match[0]
        done.add(term["id"])
        return f'<a class="term" href="../tra-cuu.html#{term["id"]}">{match[0]}</a>'

    return lambda text: regex.sub(wrap, nfc(text))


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

    def items(rows, prefix=""):
        # Ý chính có mốc neo riêng để kết quả tìm kiếm dẫn thẳng tới.
        ids = [f' id="{prefix}-{k}"' if prefix else "" for k in range(1, len(rows) + 1)]
        return "".join(
            f'<li{i}>{esc(r["text"])} {"".join(_seek_link(*ref) for ref in r["refs"])}</li>'
            for i, r in zip(ids, rows))

    warning, out = "", []
    if notes["than_trong"]:
        rows = "".join(_warning(r, "".join(_seek_link(*ref) for ref in r["refs"])) for r in notes["than_trong"])
        warning = (f'<details class="warn" open><summary>Cần thận trọng ({len(notes["than_trong"])})</summary>'
                   f'<ul>{rows}</ul></details>')
    if notes["y"]:
        out.append(f'<section class="summary" id="y-chinh"><ul>{items(notes["y"], "y")}</ul></section>')
    if notes["chuyen"]:
        out.append(f'<section class="summary"><h2>Chuyện lâm sàng và vị thuốc</h2>'
                   f'<p class="meta">Lời kể của người giảng, không phải hướng dẫn điều trị.</p>'
                   f'<ul>{items(notes["chuyen"])}</ul></section>')
    return warning, "\n".join(out)


# ---------- chuyên đề ----------

def table_html(head, body, base, linker=None):
    """Bảng từ 4 cột trở lên được xếp thành thẻ trên điện thoại, nên mỗi ô mang tên cột."""
    def attr(i, text=" "):
        names = [name for name, on in (("refs", head[i] == "Dẫn"), ("empty", not text)) if on]
        return f' class="{" ".join(names)}"' if names else ""

    def cell(i, text):
        return f'<td data-label="{esc(head[i])}"{attr(i, text)}><span>{inline(text, base, linker)}</span></td>'

    cls = "table wide" if len(head) >= 4 else "table"
    if len(head) >= 7:  # quá nhiều cột: cho hai mốc dẫn nguồn xuống dòng
        cls += " dense"
    return (f'<div class="{cls}"><table><thead><tr>' +
            "".join(f"<th{attr(i)}>{inline(c, base)}</th>" for i, c in enumerate(head)) + "</tr></thead><tbody>" +
            "".join("<tr>" + "".join(cell(i, c) for i, c in enumerate(r)) + "</tr>" for r in body) +
            "</tbody></table></div>")


def outline(markdown):
    """Cắt theo các dòng "## ": [(k, tiêu đề, [dòng])]. Phần trước tiêu đề đầu tiên có k = 0.

    k là số trong mốc neo #muc-k, nên mọi chỗ cần số này đều dùng chung hàm này.
    """
    parts = [(0, "", [])]
    for line in markdown.splitlines():
        if line.startswith("## "):
            parts.append((len(parts), line[3:], []))
        else:
            parts[-1][2].append(line)
    return parts


def sections(markdown):
    """{tiêu đề mục: nội dung}."""
    return {head: "\n".join(lines).strip() for k, head, lines in outline(markdown) if k}


def render(markdown, base, linker=None):
    """Bộ chuyển Markdown tối giản: tiêu đề, đoạn, danh sách, bảng.

    `linker` (từ term_linker) nối thuật ngữ trong đoạn, danh sách và ô bảng.
    """
    out, items, rows = [], [], []

    def flush():
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i, base, linker)}</li>" for i in items) + "</ul>")
            items.clear()
        if rows:
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            head, body = cells[0], cells[2:]
            if any(len(r) != len(head) for r in body):
                raise SystemExit(f"Bảng lệch số cột: {rows[0]}")
            out.append(table_html(head, body, base, linker))
            rows.clear()

    for k, head, lines in outline(markdown):
        if k:
            flush()
            out.append(f'<h2 id="muc-{k}">{inline(head, base)}</h2>')
        for line in lines:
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
                if line.strip():
                    out.append(f"<p>{inline(line, base, linker)}</p>")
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
    # Xếp theo thứ tự trên sơ đồ.
    by_slug = {t["slug"]: t for t in topics}
    return [by_slug[slug] for _, slugs in MAP for slug in slugs]


def topic_backlinks():
    """Mỗi bài được những chuyên đề nào dẫn.

    {số bài: [(slug, tên chuyên đề, k của mục đầu tiên dẫn bài đó, số lần)]}, nhiều lần nhất đứng trước.
    """
    found = {}
    for topic in load_topics():
        for k, head, lines in outline(topic["body"]):
            for number, _ in CITE.findall("\n".join([head, *lines])):
                if not number:
                    raise SystemExit(f"Thiếu số bài trong dẫn nguồn ở chuyên đề {topic['ten']}")
                entry = found.setdefault(int(number), {}).setdefault(topic["slug"], [topic["ten"], k, 0])
                entry[2] += 1
    return {number: sorted(((slug, *entry) for slug, entry in topics.items()), key=lambda row: -row[3])
            for number, topics in found.items()}


def load_chapters(chapters):
    blocks = {}
    current = None
    for line in (DATA / "thien.md").read_text().splitlines():
        if line.startswith("## "):
            current = blocks.setdefault(int(line[3:]), [])
        elif line.startswith("- "):
            current.append(line[2:])
    return [(c, blocks.get(c["so"], [])) for c in chapters]


def note_box(base="", text=NOTE):
    """Ghi chú "do AI biên soạn"; `base` là đường dẫn từ trang đang dựng tới he-thong/."""
    return f'<p class="note-box">{text} <a href="{base}than-trong.html">Xem trang Cần thận trọng</a>.</p>'


def _shell(title, content, path, depth=1):
    note = note_box("" if depth else "he-thong/")
    write(DOCS / path, page(f"{title} · {SITE_NAME}", note + content, depth=depth, active="topics"))


def build(lessons, chapters, terms):
    order = load_topics()
    by_slug = {t["slug"]: t for t in order}

    for i, topic in enumerate(order):
        heads = re.findall(r"^## (.+)$", topic["body"], re.M)
        toc = "".join(f'<a class="chip" href="#muc-{k}">{esc(h)}</a>' for k, h in enumerate(heads, 1))
        step = []
        for other, label, cls in ((order[i - 1] if i else None, "← Trước", "prev"),
                                  (order[i + 1] if i + 1 < len(order) else None, "Tiếp →", "next")):
            step.append(f'<a class="{cls}" href="{other["slug"]}.html"><small>{label}</small>{esc(other["ten"])}</a>'
                        if other else "<span></span>")
        _shell(topic["ten"], f"""<article class="doc">
<p class="eyebrow"><a href="../chuyen-de.html">Chuyên đề</a> · {i + 1}/{len(order)}</p>
<h1>{esc(topic["ten"])}</h1>
<p class="lead">{esc(topic["mo_ta"])}</p>
<div class="chips">{toc}</div>
{render(topic["body"], "../", term_linker(terms, topic["slug"]))}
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
    _shell("Tóm tắt thiên", f'<article class="doc"><p class="eyebrow"><a href="../chuyen-de.html">Chuyên đề</a></p>'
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
        _shell(title, f'<article class="{cls}"><p class="eyebrow"><a href="../chuyen-de.html">Chuyên đề</a></p>'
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
    overview = sections((DATA / "tong-ket.md").read_text())
    parts = "\n".join(f"## {name}\n\n{overview[name]}" for name in OVERVIEW)
    _shell("Chuyên đề", f"""<article class="doc wide">
<h1>Chuyên đề</h1>
<h2>Sơ đồ 5 chặng</h2>
<ol class="map">{''.join(stages)}</ol>
<div class="shortcuts">
<a href="he-thong/theo-thien.html"><strong>Tóm tắt 19 thiên</strong><span>Đi theo trình tự sách Tố Vấn.</span></a>
<a href="he-thong/ca-benh.html"><strong>Chuyện lâm sàng và vị thuốc</strong><span>{cases} mục gom từ các bài.</span></a>
<a class="danger" href="he-thong/than-trong.html"><strong>Cần thận trọng</strong><span>{warnings} điều nên đọc trước khi áp dụng.</span></a>
</div>
{render(parts, "")}
</article>""", "chuyen-de.html", depth=0)

    export(lessons, chapters, order)


# ---------- một file Markdown để đọc trên GitHub ----------

def export(lessons, chapters, order):
    def link(match, default=None):
        number, seconds = int(match[1] or default), int(match[2])
        p = paragraph_at(number, seconds)
        return f"[Bài {number} · {clock(p['t'])}]({watch_url(_lessons[number]['id'], p['t'])}) "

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
    write(ROOT / "TONG-HOP.md", text)
