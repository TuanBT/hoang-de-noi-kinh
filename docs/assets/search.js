// Tìm kiếm toàn văn ngay trên trình duyệt, có hoặc không dấu.
const input = document.getElementById("q");
const statusLine = document.getElementById("status");
const results = document.getElementById("results");
const PER_LESSON = 3;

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

const lessons = window.SEARCH_INDEX.map((lesson) => ({
  ...lesson,
  p: lesson.p.map(([anchor, t, text]) => ({ anchor, t, text, low: lower(text) })),
}));

function findAll(haystack, needle) {
  const spans = [];
  for (let i = haystack.indexOf(needle); i !== -1; i = haystack.indexOf(needle, i + 1)) {
    const end = i + needle.length;
    if (!isLetter(haystack[i - 1]) && !isLetter(haystack[end])) spans.push([i, end]);
  }
  return spans;
}

function snippet(text, spans) {
  const from = Math.max(0, text.lastIndexOf(" ", Math.max(0, spans[0][0] - 110)));
  let to = text.indexOf(" ", spans[0][1] + 170);
  if (to === -1) to = text.length;
  let html = "", at = from;
  for (const [s, e] of spans) {
    if (s < at || e > to) continue;
    html += escapeHtml(text.slice(at, s)) + "<mark>" + escapeHtml(text.slice(s, e)) + "</mark>";
    at = e;
  }
  html += escapeHtml(text.slice(at, to));
  return (from > 0 ? "… " : "") + html + (to < text.length ? " …" : "");
}

const clock = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

function hitHtml(lesson, hit) {
  return `<div class="hit"><a class="ts" href="bai/${lesson.s}.html#${hit.anchor}">Bài ${lesson.n} · ${clock(hit.t)}</a>` +
    `<p>${snippet(hit.text, hit.spans)}</p></div>`;
}

function run(query) {
  results.textContent = "";
  const q = lower(query).trim().replace(/\s+/g, " ");
  const terms = q.split("|").map((s) => s.trim()).filter(Boolean);
  if (!terms.length) { statusLine.textContent = ""; return; }
  const exact = fold(q) !== q;
  const needles = exact ? terms : terms.map(fold);
  let total = 0, found = 0;
  for (const lesson of lessons) {
    const hits = [];
    for (const para of lesson.p) {
      const hay = exact ? para.low : (para.folded ??= fold(para.low));
      const spans = needles.flatMap((n) => findAll(hay, n)).sort((a, b) => a[0] - b[0]);
      if (spans.length) { hits.push({ ...para, spans }); total += spans.length; }
    }
    if (!hits.length) continue;
    found++;
    const block = document.createElement("section");
    block.innerHTML = `<h2>Bài ${lesson.n} <small class="meta">${hits.length} đoạn</small></h2>` +
      hits.slice(0, PER_LESSON).map((h) => hitHtml(lesson, h)).join("");
    if (hits.length > PER_LESSON) {
      const more = document.createElement("button");
      more.className = "more";
      more.textContent = `Xem thêm ${hits.length - PER_LESSON} đoạn`;
      more.onclick = () => {
        more.insertAdjacentHTML("beforebegin", hits.slice(PER_LESSON).map((h) => hitHtml(lesson, h)).join(""));
        more.remove();
      };
      block.append(more);
    }
    results.append(block);
  }
  statusLine.textContent = total
    ? `Thấy ${total} chỗ trong ${found} bài.`
    : "Không thấy đoạn nào khớp. Thử cụm từ ngắn hơn hoặc gõ không dấu.";
}

document.getElementById("form").addEventListener("submit", (event) => {
  event.preventDefault();
  const url = new URL(location.href);
  url.searchParams.set("q", input.value);
  history.replaceState(null, "", url);
  run(input.value);
});
let timer;
input.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(() => run(input.value), 250);
});
input.value = new URLSearchParams(location.search).get("q") || "";
run(input.value);
