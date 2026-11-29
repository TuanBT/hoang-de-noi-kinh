// Bấm mốc thời gian để phát video đúng đoạn ngay trong trang.
const player = document.getElementById("player");
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-seek]");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
  player.src = `https://www.youtube-nocookie.com/embed/${player.dataset.video}` +
    `?rel=0&playsinline=1&autoplay=1&start=${link.dataset.seek}`;
  // Mốc ở đầu đoạn và ở ý chính chỉ điều khiển video; mục lục thì còn cuộn tới mục.
  if (link.matches(".ts, .cite")) event.preventDefault();
});
// Màn hẹp: gập hộp cảnh báo để nội dung không bị đẩy xuống quá sâu.
if (window.matchMedia("(max-width: 900px)").matches) {
  document.querySelector(".warn")?.removeAttribute("open");
}
