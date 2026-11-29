// Tra cứu ngay trên trình duyệt, gõ có hoặc không dấu: thuật ngữ, chuyên đề, ý chính, lời giảng.
const input = document.getElementById("q");
const statusLine = document.getElementById("status");
const results = document.getElementById("results");
const glossary = document.getElementById("glossary");
const PER_LESSON = 3;
const PER_GROUP = 8;

// Bỏ dấu theo từng ký tự để vị trí trong chuỗi không đổi.
const foldCache = new Map();
function foldChar(ch) {
  let out = foldCache.get(ch);
  if (out === undefined) {
    out = ch === "đ" ? "d" : ch.normalize("NFD")[0];
    foldCache.set(ch, out);
  }
  return out;
}
const fold = (text) => Array.from(text, foldChar).join("");
const lower = (text) => text.normalize("NFC").toLowerCase();
const isLetter = (ch) => ch !== undefined && /[\p{L}\p{N}]/u.test(ch);
const escapeHtml = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const clock = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

// Mỗi chuỗi cần tìm giữ sẵn bản chữ thường và bản không dấu.
const field = (text) => ({ text, low: lower(text) });
const data = window.SEARCH_DATA;
const terms = data.terms.map((t) => ({
  ...t, name: field(t.ten), forms: t.mau.map(field), definition: field(t.dinh_nghia),
}));
const sections = data.topics.flatMap((topic) => {
  const title = field(topic.ten);
  return topic.muc.map(([k, head, text], i) => ({
    slug: topic.slug, k, first: i === 0, title, head: field(head), body: field(text),
  }));
});
const notes = data.notes.map((note) => ({ ...note, body: field(note.text) }));
const lessons = data.lessons.map((lesson) => ({
  ...lesson,
  p: lesson.p.map(([anchor, t, text]) => ({ anchor, t, body: field(text) })),
}));

// Hàm trả về các vị trí khớp [đầu, cuối] trong một chuỗi.
function matcher(query) {
  const q = lower(query).trim().replace(/\s+/g, " ");
  const phrases = q.split("|").map((s) => s.trim()).filter(Boolean);
  if (!phrases.length) return null;
  const exact = fold(q) !== q;
  const needles = exact ? phrases : phrases.map(fold);
  return (item) => {
    const hay = exact ? item.low : (item.folded ??= fold(item.low));
    const spans = [];
    for (const needle of needles) {
      for (let i = hay.indexOf(needle); i !== -1; i = hay.indexOf(needle, i + 1)) {
        const end = i + needle.length;
        if (!isLetter(hay[i - 1]) && !isLetter(hay[end])) spans.push([i, end]);
      }
    }
    return spans.sort((a, b) => a[0] - b[0]);
  };
}

function marked(text, spans, from = 0, to = text.length) {
  let html = "", at = from;
  for (const [s, e] of spans) {
    if (s < at || e > to) continue;
    html += escapeHtml(text.slice(at, s)) + "<mark>" + escapeHtml(text.slice(s, e)) + "</mark>";
    at = e;
  }
  return html + escapeHtml(text.slice(at, to));
}

// Đoạn trích quanh chỗ khớp đầu tiên; không khớp thì lấy phần đầu.
function snippet(text, spans) {
  const [start, end] = spans[0] || [0, 0];
  const from = Math.max(0, text.lastIndexOf(" ", Math.max(0, start - 110)));
  let to = text.indexOf(" ", end + 170);
  if (to === -1) to = text.length;
  return (from > 0 ? "… " : "") + marked(text, spans, from, to) + (to < text.length ? " …" : "");
}

// Thêm một khối kết quả: hiện `limit` mục đầu và nút "Xem thêm".
function append(parent, heading, items, limit, unit) {
  const block = document.createElement("section");
  block.innerHTML = heading + items.slice(0, limit).join("");
  if (items.length > limit) {
    const more = document.createElement("button");
    more.type = "button";
    more.className = "more";
    more.textContent = `Xem thêm ${items.length - limit} ${unit}`;
    more.onclick = () => {
      more.insertAdjacentHTML("beforebegin", items.slice(limit).join(""));
      more.remove();
    };
    block.append(more);
  }
  parent.append(block);
  return block;
}

const group = (name, count) => `<h2>${name} <small class="meta">${count}</small></h2>`;

function findTerms(find) {
  const found = [];
  for (const term of terms) {
    const inName = find(term.name);
    if (!inName.length && !term.forms.some((form) => find(form).length)) continue;
    const see = term.xem ? `<a class="chip see" href="he-thong/${term.xem.replace("#", ".html#")}">Xem chuyên đề</a>` : "";
    found.push({
      // Khớp ngay ở tên thì đứng trước.
      rank: inName.length ? 0 : 1,
      html: `<div class="hit"><h3><a href="tra-cuu.html#${term.id}">${marked(term.ten, inName)}</a></h3>` +
        (term.dinh_nghia ? `<p>${marked(term.dinh_nghia, find(term.definition))}</p>` : "") +
        `<div class="chips">${see}</div></div>`,
    });
  }
  return found.sort((a, b) => a.rank - b.rank).map((f) => f.html);
}

function findSections(find) {
  const found = [];
  for (const s of sections) {
    // Tên chuyên đề chỉ tính một lần, ở mục đầu tiên.
    const inTitle = s.first ? find(s.title) : [];
    const inHead = find(s.head);
    const inBody = find(s.body);
    if (!inTitle.length && !inHead.length && !inBody.length) continue;
    // Khớp tên chuyên đề đứng trước, rồi tới tiêu đề mục, rồi nội dung.
    const rank = inTitle.length ? 0 : inHead.length ? 1 : 2;
    const anchor = s.k && !inTitle.length ? `#muc-${s.k}` : "";
    const head = inTitle.length || !s.head.text
      ? marked(s.title.text, inTitle)
      : `${escapeHtml(s.title.text)} · ${marked(s.head.text, inHead)}`;
    found.push({
      rank,
      html: `<div class="hit"><h3><a href="he-thong/${s.slug}.html${anchor}">${head}</a></h3>` +
        `<p>${snippet(s.body.text, inBody)}</p></div>`,
    });
  }
  return found.sort((a, b) => a.rank - b.rank).map((f) => f.html);
}

function findNotes(find) {
  return notes.flatMap((note) => {
    const spans = find(note.body);
    return spans.length
      ? [`<div class="hit"><a class="ts" href="bai/${note.s}.html#y-${note.k}">Bài ${note.n}</a>` +
        `<p>${marked(note.text, spans)}</p></div>`]
      : [];
  });
}

function findLessons(find) {
  return lessons.flatMap((lesson) => {
    const hits = lesson.p.flatMap((para) => {
      const spans = find(para.body);
      return spans.length
        ? [`<div class="hit"><a class="ts" href="bai/${lesson.s}.html#${para.anchor}">Bài ${lesson.n} · ${clock(para.t)}</a>` +
          `<p>${snippet(para.body.text, spans)}</p></div>`]
        : [];
    });
    return hits.length ? [{ n: lesson.n, hits }] : [];
  });
}

function run(query) {
  const find = matcher(query);
  results.textContent = "";
  glossary.hidden = Boolean(find);
  if (!find) { statusLine.textContent = ""; return; }
  const foundTerms = findTerms(find);
  const foundSections = findSections(find);
  const foundNotes = findNotes(find);
  const foundLessons = findLessons(find);
  const paragraphs = foundLessons.reduce((sum, l) => sum + l.hits.length, 0);

  if (foundTerms.length) append(results, group("Thuật ngữ", foundTerms.length), foundTerms, foundTerms.length, "");
  if (foundSections.length) append(results, group("Chuyên đề", foundSections.length), foundSections, PER_GROUP, "mục");
  if (foundNotes.length) append(results, group("Ý chính", foundNotes.length), foundNotes, PER_GROUP, "ý");
  if (paragraphs) {
    const all = append(results, group("Lời giảng", `${paragraphs} đoạn · ${foundLessons.length} bài`), [], 0, "");
    for (const { n, hits } of foundLessons) {
      append(all, `<h3>Bài ${n} <small class="meta">${hits.length} đoạn</small></h3>`, hits, PER_LESSON, "đoạn");
    }
  }
  statusLine.textContent = results.childElementCount
    ? ""
    : "Không thấy kết quả nào khớp. Thử cụm từ ngắn hơn hoặc gõ không dấu.";
}

// Ghi từ đang tìm lên địa chỉ trang, để bấm Back từ kết quả vẫn còn.
function search() {
  const url = new URL(location.href);
  if (input.value.trim()) url.searchParams.set("q", input.value);
  else url.searchParams.delete("q");
  url.hash = "";
  history.replaceState(null, "", url);
  run(input.value);
}

let timer;
document.getElementById("form").addEventListener("submit", (event) => {
  event.preventDefault();
  clearTimeout(timer);
  search();
});
input.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(search, 250);
});
input.value = new URLSearchParams(location.search).get("q") || "";
run(input.value);

// Mở từ "#tn-...": phông chữ tải xong làm xê dịch vị trí nên cuộn lại.
const target = location.hash.startsWith("#tn-") && !input.value && document.getElementById(location.hash.slice(1));
if (target) window.addEventListener("load", () => target.scrollIntoView({ behavior: "instant" }));
