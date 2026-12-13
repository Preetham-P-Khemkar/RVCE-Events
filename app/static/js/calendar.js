document.addEventListener("DOMContentLoaded", () => {
  const dataEl = document.getElementById("calendar-day-events-data");
  const dayEvents = dataEl ? JSON.parse(dataEl.textContent || "{}") : {};

  const popover = document.getElementById("day-popover-modal");
  const popoverDialog = document.getElementById("day-popover-dialog");
  const popoverTitle = document.getElementById("day-popover-title");
  const popoverBody = document.getElementById("day-popover-body");
  const popoverClose = document.getElementById("close-day-popover");

  function formatIsoDate(iso) {
    const dt = new Date(iso + "T00:00:00");
    return dt.toLocaleDateString("en-IN", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  }

  function renderEventRow(ev) {
    const a = document.createElement("a");
    a.href = ev.url;
    a.className = "surface-inner";
    a.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;text-decoration:none;color:#fff;margin-bottom:8px;";

    const left = document.createElement("div");
    left.style.minWidth = "0";

    const titleWrap = document.createElement("div");
    titleWrap.style.cssText = "display:flex;align-items:center;gap:7px;font-weight:600;font-size:0.88rem;";
    const dot = document.createElement("span");
    dot.className = "cat-dot";
    dot.style.background = ev.color;
    const titleSpan = document.createElement("span");
    titleSpan.style.cssText = "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;";
    titleSpan.textContent = ev.title;
    titleWrap.appendChild(dot);
    titleWrap.appendChild(titleSpan);

    const meta = document.createElement("div");
    meta.className = "tabular-nums";
    meta.style.cssText = "font-size:0.76rem;color:var(--text-secondary);";
    meta.textContent = `${ev.time} · ${ev.venue}`;

    left.appendChild(titleWrap);
    left.appendChild(meta);

    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = ev.category;

    a.appendChild(left);
    a.appendChild(badge);
    return a;
  }

  function openDayPopover(iso, sourceEl) {
    const items = dayEvents[iso] || [];
    if (!popover || !popoverTitle || !popoverBody) return;
    if (popoverDialog && sourceEl && typeof sourceEl.getBoundingClientRect === "function") {
      const rect = sourceEl.getBoundingClientRect();
      popoverDialog.style.setProperty("--popover-origin-x", `${rect.left + rect.width / 2}px`);
      popoverDialog.style.setProperty("--popover-origin-y", `${rect.top + rect.height / 2}px`);
    }
    popoverTitle.textContent = formatIsoDate(iso);
    popoverBody.textContent = "";
    if (items.length) {
      items.forEach((ev) => popoverBody.appendChild(renderEventRow(ev)));
    } else {
      const p = document.createElement("p");
      p.style.cssText = "color:var(--text-secondary);font-size:0.88rem;";
      p.textContent = "No events scheduled on this day.";
      popoverBody.appendChild(p);
    }
    popover.classList.add("open");
  }

  // Desktop "N more..." popover or clicking any day cell with events
  document.querySelectorAll("[data-day-popover]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      openDayPopover(btn.getAttribute("data-day-popover"), btn.closest(".day-cell") || btn);
    });
  });

  document.querySelectorAll(".day-cell[data-iso]").forEach((cell) => {
    cell.addEventListener("click", (e) => {
      if (e.target.closest("a, button")) return;
      const iso = cell.getAttribute("data-iso");
      if (window.innerWidth > 767 && (dayEvents[iso] || []).length > 0) {
        openDayPopover(iso, cell);
      }
    });
  });

  if (popoverClose && popover) {
    popoverClose.addEventListener("click", () => popover.classList.remove("open"));
    popover.addEventListener("click", (e) => {
      if (e.target === popover) popover.classList.remove("open");
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && popover.classList.contains("open")) {
        popover.classList.remove("open");
      }
    });
  }

  // Mobile cell tap -> list day's events below grid
  const mobileTitle = document.getElementById("mobile-agenda-title");
  const mobileList = document.getElementById("mobile-agenda-list");

  function selectMobileDay(iso) {
    document.querySelectorAll(".day-cell.selected-day").forEach((c) => c.classList.remove("selected-day"));
    const cell = document.querySelector(`.day-cell[data-iso="${iso}"]`);
    if (cell) cell.classList.add("selected-day");

    if (!mobileTitle || !mobileList) return;
    mobileTitle.textContent = formatIsoDate(iso);
    const items = dayEvents[iso] || [];
    mobileList.textContent = "";
    if (items.length) {
      items.forEach((ev) => mobileList.appendChild(renderEventRow(ev)));
    } else {
      const p = document.createElement("p");
      p.style.cssText = "color:var(--text-secondary);font-size:0.85rem;margin:6px 0;";
      p.textContent = "No events on this day.";
      mobileList.appendChild(p);
    }
  }

  document.querySelectorAll(".day-cell[data-iso]").forEach((cell) => {
    cell.addEventListener("click", () => {
      if (window.innerWidth <= 767) {
        selectMobileDay(cell.getAttribute("data-iso"));
      }
    });
  });

  // Auto-select today on mobile if visible
  const todayIso = document.body.dataset.todayIso;
  if (todayIso && document.querySelector(`.day-cell[data-iso="${todayIso}"]`)) {
    selectMobileDay(todayIso);
  }

  // View switcher dropdown redirect
  const viewSelect = document.getElementById("calendar-view-select");
  if (viewSelect) {
    viewSelect.addEventListener("change", () => {
      const url = new URL(window.location.href);
      url.searchParams.set("view", viewSelect.value);
      window.location.href = url.toString();
    });
  }

  // Inline calendar search toggle
  const toggleCalSearch = document.getElementById("toggle-cal-search");
  const calSearchForm = document.getElementById("cal-inline-search-form");
  if (toggleCalSearch && calSearchForm) {
    toggleCalSearch.addEventListener("click", () => {
      const hidden = calSearchForm.style.display === "none";
      calSearchForm.style.display = hidden ? "flex" : "none";
      if (hidden) calSearchForm.querySelector("input")?.focus();
    });
  }
});
