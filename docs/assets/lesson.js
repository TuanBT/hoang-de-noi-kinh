// Bấm mốc thời gian để phát video đúng đoạn ngay trong trang.
let player = document.getElementById("player");
const embed = (start) => `https://www.youtube-nocookie.com/embed/${player.dataset.video}` +
  `?rel=0&playsinline=1&start=${start}`;
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-seek]");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
  player.src = embed(link.dataset.seek) + "&autoplay=1";
  // Mốc ở đầu đoạn và ở ý chính chỉ điều khiển video; mục lục thì còn cuộn tới mục.
  if (link.matches(".ts, .cite")) event.preventDefault();
});
// Mở trang từ một mốc (#t-..., #muc-...): video đứng sẵn ở đúng giây, chưa phát.
function cue() {
  const id = decodeURIComponent(location.hash.slice(1));
  let target = id ? document.getElementById(id) : null;
  if (!target?.closest(".transcript")) return;
  if (target.matches("h2")) target = target.nextElementSibling;
  const start = target?.querySelector(".ts")?.dataset.seek;
  // Đã ở đúng giây (vừa bấm mục lục) thì giữ nguyên, để video đang phát không bị dừng.
  if (start === undefined || new URL(player.src).searchParams.get("start") === start) return;
  // Thay cả khung: đổi src của khung đã tải sẽ chen thêm một bước vào nút Back.
  const next = player.cloneNode();
  next.src = embed(start);
  player.replaceWith(next);
  player = next;
}
cue();
window.addEventListener("hashchange", cue);
// Màn hẹp: gập hộp cảnh báo để nội dung không bị đẩy xuống quá sâu.
if (window.matchMedia("(max-width: 900px)").matches) {
  document.querySelector(".warn")?.removeAttribute("open");
}
