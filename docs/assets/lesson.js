// Bấm mốc thời gian để phát video đúng đoạn ngay trong trang.
const player = document.getElementById("player");
document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-seek]");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
  player.src = `https://www.youtube-nocookie.com/embed/${player.dataset.video}` +
    `?rel=0&autoplay=1&start=${link.dataset.seek}`;
  // Mốc ở đầu đoạn chỉ điều khiển video; mục lục thì vẫn cuộn tới mục.
  if (link.classList.contains("ts")) event.preventDefault();
});
if (window.matchMedia("(max-width: 900px)").matches) {
  document.querySelector(".toc").open = false;
}
