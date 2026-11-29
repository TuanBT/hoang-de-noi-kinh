// Giao diện sáng/tối: theo hệ thống cho tới khi người xem tự bấm chọn.
// Nạp ngay trong <head> (không defer) để trang không nháy sai màu.
(() => {
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  let choice = null;

  const theme = () =>
    choice === "dark" || choice === "light" ? choice : system.matches ? "dark" : "light";

  function apply() {
    const dark = theme() === "dark";
    document.documentElement.dataset.theme = theme();
    const button = document.getElementById("theme");
    if (!button) return;
    const label = dark ? "Chuyển sang giao diện sáng" : "Chuyển sang giao diện tối";
    button.setAttribute("aria-label", label);
    button.title = label;
  }

  // localStorage có thể bị chặn; khi đó lựa chọn chỉ giữ trong trang đang mở.
  function sync() {
    try { choice = localStorage.getItem("theme"); } catch {}
    apply();
  }

  sync();
  system.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", apply);
  window.addEventListener("pageshow", sync); // quay lại bằng nút Back
  window.addEventListener("storage", sync);  // đổi ở thẻ khác
  document.addEventListener("click", (event) => {
    if (!event.target.closest("#theme")) return;
    choice = theme() === "dark" ? "light" : "dark";
    try { localStorage.setItem("theme", choice); } catch {}
    apply();
  });
})();
