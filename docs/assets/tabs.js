// Mỗi nút [data-tab] trên thanh tab hiện khối [data-panel] cùng tên.
(() => {
  const bar = document.querySelector(".tabbar");
  if (!bar) return;
  const tabs = [...bar.querySelectorAll("[data-tab]")];
  const panels = [...document.querySelectorAll("[data-panel]")];

  function show(name) {
    for (const tab of tabs) tab.setAttribute("aria-selected", tab.dataset.tab === name);
    for (const panel of panels) panel.hidden = panel.dataset.panel !== name;
  }

  // Mở tab chứa phần tử mà "#..." trỏ tới; trả về phần tử đó.
  function reveal(hash) {
    const target = hash.length > 1 && document.getElementById(decodeURIComponent(hash.slice(1)));
    const panel = target && target.closest("[data-panel]");
    if (!panel) return null;
    show(panel.dataset.panel);
    return target;
  }

  bar.hidden = false;
  show(tabs[0].dataset.tab);
  const first = reveal(location.hash);
  if (first) {
    const jump = () => first.scrollIntoView({ behavior: "instant" });
    jump();
    window.addEventListener("load", jump); // phông chữ tải xong làm xê dịch vị trí
  }

  bar.addEventListener("click", (event) => {
    const tab = event.target.closest("[data-tab]");
    if (!tab) return;
    show(tab.dataset.tab);
    // Nếu đã cuộn qua đầu nội dung thì đưa về đầu tab mới.
    const panel = panels.find((p) => p.dataset.panel === tab.dataset.tab);
    if (panel.getBoundingClientRect().top < bar.getBoundingClientRect().bottom) {
      panel.scrollIntoView({ behavior: "instant" });
    }
  });
  document.addEventListener("click", (event) => {
    const link = event.target.closest('a[href^="#"]');
    if (link && !event.defaultPrevented) reveal(link.getAttribute("href"));
  });
  window.addEventListener("hashchange", () => reveal(location.hash)?.scrollIntoView());
})();
