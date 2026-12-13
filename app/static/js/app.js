document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    window.lucide.createIcons();
  }

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 1. Cursor-following highlight on large glass cards (pointer devices)
  if (!prefersReducedMotion) {
    document.querySelectorAll(".glass-spotlight").forEach((card) => {
      card.addEventListener("mousemove", (e) => {
        const rect = card.getBoundingClientRect();
        card.style.setProperty("--mx", `${e.clientX - rect.left}px`);
        card.style.setProperty("--my", `${e.clientY - rect.top}px`);
      });
    });
  }

  // 2. Sidebar Gliding Active Indicator
  const sidebar = document.getElementById("app-sidebar");
  const navGlider = document.getElementById("sidebar-nav-glider");
  if (sidebar && navGlider) {
    const activeLink = sidebar.querySelector(".nav-link.active");
    const positionGlider = (target) => {
      if (!target) {
        navGlider.style.opacity = "0";
        return;
      }
      const sRect = sidebar.getBoundingClientRect();
      const tRect = target.getBoundingClientRect();
      const y = (tRect.top - sRect.top) + sidebar.scrollTop;
      navGlider.style.opacity = "1";
      navGlider.style.height = `${tRect.height}px`;
      navGlider.style.transform = `translateY(${y}px)`;
    };
    if (activeLink) {
      sidebar.classList.add("has-glider");
      requestAnimationFrame(() => positionGlider(activeLink));
      sidebar.querySelectorAll(".nav-link").forEach((link) => {
        link.addEventListener("mouseenter", () => positionGlider(link));
      });
      sidebar.addEventListener("mouseleave", () => positionGlider(activeLink));
      window.addEventListener("resize", () => positionGlider(activeLink));
    }
  }

  // 3. Seat rings & department bars animate when scrolled into view
  const seatArcs = document.querySelectorAll(".seat-ring-arc[data-target-offset]");
  const deptBars = document.querySelectorAll(".dept-bar-fill[data-target-width]");
  if (prefersReducedMotion || !("IntersectionObserver" in window)) {
    seatArcs.forEach((arc) => {
      arc.style.strokeDashoffset = arc.getAttribute("data-target-offset");
    });
    deptBars.forEach((bar) => {
      bar.style.width = bar.getAttribute("data-target-width");
    });
  } else {
    const ringObserver = new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const el = entry.target;
            requestAnimationFrame(() => {
              if (el.hasAttribute("data-target-offset")) {
                el.style.strokeDashoffset = el.getAttribute("data-target-offset");
              }
              if (el.hasAttribute("data-target-width")) {
                el.style.width = el.getAttribute("data-target-width");
              }
            });
            observer.unobserve(el);
          }
        });
      },
      { threshold: 0.15 }
    );
    seatArcs.forEach((arc) => ringObserver.observe(arc));
    deptBars.forEach((bar) => ringObserver.observe(bar));
  }

  // 3b. Department chart hover/focus readout
  const deptReadout = document.getElementById("dept-hover-readout");
  if (deptReadout) {
    document.querySelectorAll(".dept-bar-row[data-dept-label]").forEach((row) => {
      const update = () => {
        deptReadout.textContent = row.getAttribute("data-dept-label");
      };
      row.addEventListener("mouseenter", update);
      row.addEventListener("focus", update);
    });
  }

  // 3c. Student Dashboard: Live countdown & "This Week" club filter chips
  document.querySelectorAll("[data-countdown-target]").forEach((el) => {
    const targetMs = new Date(el.getAttribute("data-countdown-target")).getTime();
    const serverNowAttr = el.getAttribute("data-server-now");
    const offsetMs = serverNowAttr ? (new Date(serverNowAttr).getTime() - Date.now()) : 0;
    const labelEl = el.querySelector("[data-countdown-text]");
    if (!labelEl || isNaN(targetMs)) return;

    const updateCountdown = () => {
      const diffSec = Math.floor((targetMs - (Date.now() + offsetMs)) / 1000);
      if (diffSec <= 0) {
        labelEl.textContent = "Starting now";
        return false;
      }
      const days = Math.floor(diffSec / 86400);
      const hrs = Math.floor((diffSec % 86400) / 3600);
      const mins = Math.floor((diffSec % 3600) / 60);
      const secs = diffSec % 60;
      if (days > 0) {
        labelEl.textContent = `Starts in ${days}d ${String(hrs).padStart(2, "0")}h ${String(mins).padStart(2, "0")}m`;
      } else {
        labelEl.textContent = `Starts in ${String(hrs).padStart(2, "0")}h ${String(mins).padStart(2, "0")}m ${String(secs).padStart(2, "0")}s`;
      }
      return true;
    };

    if (updateCountdown() && !prefersReducedMotion) {
      const timer = setInterval(() => {
        if (!updateCountdown()) clearInterval(timer);
      }, 1000);
    }
  });

  const weekClubBtns = document.querySelectorAll("[data-week-club]");
  if (weekClubBtns.length) {
    const dayGroups = document.querySelectorAll("[data-day-group]");
    const emptyMsg = document.getElementById("week-empty-filter");
    weekClubBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        weekClubBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        const selected = btn.getAttribute("data-week-club");
        let totalVisible = 0;

        dayGroups.forEach((group) => {
          let groupVisible = 0;
          group.querySelectorAll(".week-event-row").forEach((row) => {
            const matches = selected === "all" || row.getAttribute("data-club-id") === selected;
            row.style.display = matches ? "flex" : "none";
            if (matches) {
              groupVisible++;
              totalVisible++;
            }
          });
          group.style.display = groupVisible > 0 ? "block" : "none";
        });

        if (emptyMsg) emptyMsg.style.display = totalVisible === 0 ? "block" : "none";
      });
    });
  }

  // 4. One-time number count-up on [data-count-up]
  document.querySelectorAll("[data-count-up]").forEach((el) => {
    const target = parseInt(el.getAttribute("data-count-up"), 10);
    const suffix = el.getAttribute("data-count-suffix") || "";
    if (isNaN(target) || prefersReducedMotion || target === 0) {
      el.textContent = `${target}${suffix}`;
      return;
    }
    const duration = 420;
    const start = performance.now();
    function tick(now) {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = `${Math.round(target * eased)}${suffix}`;
      if (progress < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });

  // 5. Mobile Glass Sidebar Drawer
  const overlay = document.getElementById("drawer-overlay");
  const openDrawerBtn = document.getElementById("open-drawer-btn");
  const closeDrawerBtn = document.getElementById("close-drawer-btn");

  const setDrawerOpen = (open) => {
    if (!sidebar || !overlay) return;
    sidebar.classList.toggle("open", open);
    overlay.classList.toggle("open", open);
    document.body.style.overflow = open ? "hidden" : "";
  };

  if (openDrawerBtn) openDrawerBtn.addEventListener("click", () => setDrawerOpen(true));
  if (closeDrawerBtn) closeDrawerBtn.addEventListener("click", () => setDrawerOpen(false));
  if (overlay) overlay.addEventListener("click", () => setDrawerOpen(false));

  // 6. Command Search Palette (Ctrl+K / Cmd+K)
  const searchModal = document.getElementById("search-modal");
  const paletteDialog = document.getElementById("palette-dialog");
  const inputWrap = document.getElementById("palette-input-wrap");
  const searchInput = document.getElementById("global-search-input");
  const searchResults = document.getElementById("global-search-results");
  const resultsHeading = document.getElementById("palette-results-heading");
  const recentSection = document.getElementById("palette-recent-section");
  const recentChips = document.getElementById("palette-recent-chips");
  const paletteGlider = document.getElementById("palette-glider");
  const searchTriggers = document.querySelectorAll("[data-open-search]");
  const closeSearchBtn = document.getElementById("close-search-btn");
  const catButtons = document.querySelectorAll("[data-palette-cat]");

  let lastTrigger = null;
  let activeCat = "All";
  let activeIndex = -1;
  let currentRows = [];
  const RECENT_KEY = "rvce_recent_searches";

  const placeholders = [
    "Search hackathons…",
    "Find a venue…",
    "What's on this Friday?",
  ];
  let placeholderIdx = 0;
  if (searchInput && !prefersReducedMotion) {
    setInterval(() => {
      placeholderIdx = (placeholderIdx + 1) % placeholders.length;
      searchInput.setAttribute("placeholder", placeholders[placeholderIdx]);
    }, 3200);
  }

  function getRecentSearches() {
    try {
      const raw = localStorage.getItem(RECENT_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.slice(0, 4) : [];
    } catch {
      return [];
    }
  }

  function saveRecentSearch(term) {
    const cleaned = (term || "").trim();
    if (!cleaned || cleaned.length < 2) return;
    try {
      const prev = getRecentSearches().filter((t) => t.toLowerCase() !== cleaned.toLowerCase());
      localStorage.setItem(RECENT_KEY, JSON.stringify([cleaned, ...prev].slice(0, 4)));
    } catch {
      // ignore storage errors
    }
  }

  // Safe DOM node builder for highlighting matched letters (never uses innerHTML)
  function appendHighlightedText(container, text, query) {
    const str = String(text || "");
    const q = (query || "").trim();
    if (!q) {
      container.appendChild(document.createTextNode(str));
      return;
    }
    const lowerStr = str.toLowerCase();
    const lowerQ = q.toLowerCase();
    let cursor = 0;
    let idx = lowerStr.indexOf(lowerQ, cursor);
    if (idx === -1) {
      container.appendChild(document.createTextNode(str));
      return;
    }
    while (idx !== -1) {
      if (idx > cursor) {
        container.appendChild(document.createTextNode(str.slice(cursor, idx)));
      }
      const mark = document.createElement("mark");
      mark.className = "search-hl";
      mark.textContent = str.slice(idx, idx + q.length);
      container.appendChild(mark);
      cursor = idx + q.length;
      idx = lowerStr.indexOf(lowerQ, cursor);
    }
    if (cursor < str.length) {
      container.appendChild(document.createTextNode(str.slice(cursor)));
    }
  }

  function movePaletteGlider(index) {
    if (!paletteGlider || !currentRows.length || index < 0 || index >= currentRows.length) {
      if (paletteGlider) paletteGlider.style.opacity = "0";
      activeIndex = -1;
      return;
    }
    activeIndex = index;
    const row = currentRows[index];
    paletteGlider.style.opacity = "1";
    paletteGlider.style.height = `${row.offsetHeight}px`;
    paletteGlider.style.transform = `translateY(${row.offsetTop}px)`;
    row.scrollIntoView({ block: "nearest" });
  }

  function renderRecentSection(query) {
    if (!recentSection || !recentChips) return;
    if (query) {
      recentSection.style.display = "none";
      return;
    }
    const recents = getRecentSearches();
    recentChips.textContent = "";
    if (!recents.length) {
      recentSection.style.display = "none";
      return;
    }
    recentSection.style.display = "block";
    recents.forEach((term) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "palette-recent-btn";
      btn.textContent = term;
      btn.addEventListener("click", () => {
        if (searchInput) {
          searchInput.value = term;
          runPaletteSearch(term);
          searchInput.focus();
        }
      });
      recentChips.appendChild(btn);
    });
  }

  function renderEmptyWithSuggestions(query) {
    const wrap = document.createElement("div");
    wrap.style.cssText = "text-align:center;padding:24px 12px;";

    const msg = document.createElement("p");
    msg.style.cssText = "margin:0 0 12px;color:var(--text-secondary);font-size:0.9rem;";
    msg.textContent = `No events matched "${query}". Try one of these:`;
    wrap.appendChild(msg);

    const suggWrap = document.createElement("div");
    suggWrap.style.cssText = "display:flex;flex-wrap:wrap;justify-content:center;gap:8px;";
    ["Hackathon", "Peepal", "Auditorium"].forEach((sugg) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "palette-recent-btn";
      btn.textContent = sugg;
      btn.addEventListener("click", () => {
        if (searchInput) {
          searchInput.value = sugg;
          runPaletteSearch(sugg);
          searchInput.focus();
        }
      });
      suggWrap.appendChild(btn);
    });
    wrap.appendChild(suggWrap);
    searchResults.appendChild(wrap);
  }

  async function runPaletteSearch(rawQuery) {
    if (!searchResults) return;
    const q = (rawQuery || "").trim();
    renderRecentSection(q);

    if (resultsHeading) {
      resultsHeading.textContent = q ? "Matching events" : "Upcoming on campus";
    }
    if (inputWrap) inputWrap.classList.add("is-loading");

    try {
      const params = new URLSearchParams({ q, category: activeCat });
      const res = await fetch(`/events/api/search?${params.toString()}`);
      if (!res.ok) return;
      const data = await res.json();

      searchResults.textContent = "";
      currentRows = [];
      activeIndex = -1;
      if (paletteGlider) paletteGlider.style.opacity = "0";

      if (!data.results.length) {
        renderEmptyWithSuggestions(q || activeCat);
        return;
      }

      data.results.forEach((ev, idx) => {
        const row = document.createElement("a");
        row.href = ev.url;
        row.className = "palette-row stagger-item";
        row.style.setProperty("--i", String(idx));
        row.addEventListener("click", () => {
          if (q) saveRecentSearch(q);
        });
        row.addEventListener("mouseenter", () => movePaletteGlider(idx));

        const left = document.createElement("div");
        left.className = "palette-row-left";

        const thumb = document.createElement("img");
        thumb.src = ev.cover_url;
        thumb.alt = "";
        thumb.className = "palette-thumb";

        const textCol = document.createElement("div");
        textCol.style.minWidth = "0";

        const titleEl = document.createElement("div");
        titleEl.style.cssText = "font-weight:600;font-size:0.9rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;";
        appendHighlightedText(titleEl, ev.title, q);

        const metaEl = document.createElement("div");
        metaEl.className = "tabular-nums";
        metaEl.style.cssText = "font-size:0.76rem;color:var(--text-secondary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;";
        metaEl.textContent = `${ev.date} · ${ev.venue}`;

        textCol.appendChild(titleEl);
        textCol.appendChild(metaEl);
        left.appendChild(thumb);
        left.appendChild(textCol);

        const right = document.createElement("span");
        right.className = `seat-indicator seat-indicator--${ev.seats_variant}`;
        right.title = ev.seats_tooltip;
        right.style.padding = "4px 10px";
        right.style.fontSize = "0.74rem";
        right.textContent = ev.seats_label;

        row.appendChild(left);
        row.appendChild(right);
        searchResults.appendChild(row);
        currentRows.push(row);
      });

      if (currentRows.length > 0) {
        requestAnimationFrame(() => movePaletteGlider(0));
      }
    } catch (err) {
      console.error(err);
    } finally {
      if (inputWrap) inputWrap.classList.remove("is-loading");
    }
  }

  const openSearch = (trigger) => {
    if (!searchModal) return;
    lastTrigger = trigger || document.activeElement;
    if (paletteDialog && trigger && typeof trigger.getBoundingClientRect === "function") {
      const rect = trigger.getBoundingClientRect();
      paletteDialog.style.setProperty("--origin-x", `${rect.left + rect.width / 2}px`);
      paletteDialog.style.setProperty("--origin-y", `${rect.top + rect.height / 2}px`);
    }
    searchModal.classList.add("open");
    runPaletteSearch(searchInput ? searchInput.value : "");
    if (searchInput) {
      setTimeout(() => searchInput.focus(), 50);
    }
  };

  const closeSearch = () => {
    if (!searchModal || !searchModal.classList.contains("open")) return;
    searchModal.classList.remove("open");
    if (lastTrigger && typeof lastTrigger.focus === "function") {
      lastTrigger.focus();
    }
  };

  searchTriggers.forEach((btn) => btn.addEventListener("click", () => openSearch(btn)));
  if (closeSearchBtn) closeSearchBtn.addEventListener("click", closeSearch);
  if (searchModal) {
    searchModal.addEventListener("click", (e) => {
      if (e.target === searchModal) closeSearch();
    });
  }

  catButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      catButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeCat = btn.getAttribute("data-palette-cat") || "All";
      runPaletteSearch(searchInput ? searchInput.value : "");
      if (searchInput) searchInput.focus();
    });
  });

  if (searchInput) {
    let debounceTimer;
    searchInput.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => runPaletteSearch(searchInput.value), 160);
    });

    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (currentRows.length) movePaletteGlider((activeIndex + 1) % currentRows.length);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (currentRows.length) {
          movePaletteGlider((activeIndex - 1 + currentRows.length) % currentRows.length);
        }
      } else if (e.key === "Enter" && activeIndex >= 0 && currentRows[activeIndex]) {
        e.preventDefault();
        saveRecentSearch(searchInput.value);
        window.location.href = currentRows[activeIndex].href;
      }
    });
  }

  // 7. Custom Glass Confirm Dialog for forms/buttons with [data-confirm]
  const confirmModal = document.getElementById("confirm-modal");
  const confirmMsg = document.getElementById("confirm-modal-message");
  const confirmOk = document.getElementById("confirm-ok-btn");
  const confirmCancel = document.getElementById("confirm-cancel-btn");
  const confirmCancelX = document.getElementById("confirm-cancel-x");
  let pendingForm = null;

  const closeConfirm = () => {
    if (confirmModal) confirmModal.classList.remove("open");
    pendingForm = null;
  };

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (form.dataset.confirmed === "true") return;
      e.preventDefault();
      pendingForm = form;
      if (confirmMsg) confirmMsg.textContent = form.getAttribute("data-confirm");
      if (confirmModal) confirmModal.classList.add("open");
      if (confirmOk) confirmOk.focus();
    });
  });

  if (confirmOk) {
    confirmOk.addEventListener("click", () => {
      if (pendingForm) {
        pendingForm.dataset.confirmed = "true";
        pendingForm.submit();
      }
      closeConfirm();
    });
  }
  if (confirmCancel) confirmCancel.addEventListener("click", closeConfirm);
  if (confirmCancelX) confirmCancelX.addEventListener("click", closeConfirm);
  if (confirmModal) {
    confirmModal.addEventListener("click", (e) => {
      if (e.target === confirmModal) closeConfirm();
    });
  }

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (searchModal && searchModal.classList.contains("open")) {
        closeSearch();
      } else {
        openSearch(document.querySelector("[data-open-search]"));
      }
    } else if (e.key === "Escape") {
      closeSearch();
      closeConfirm();
      setDrawerOpen(false);
    }
  });

  // 8. Toast dismiss & auto-hide
  document.querySelectorAll("[data-dismiss-toast]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const toast = btn.closest(".toast");
      if (toast) toast.remove();
    });
  });

  setTimeout(() => {
    document.querySelectorAll(".toast[data-auto-hide]").forEach((toast) => {
      toast.style.opacity = "0";
      setTimeout(() => toast.remove(), 250);
    });
  }, 5500);

  // 9. Custom Accessible Liquid Glass Dropdowns for all <select> elements
  const selectInstances = [];
  let openSelectInstance = null;

  function closeAllSelects(restoreFocus = false) {
    if (!openSelectInstance) return;
    openSelectInstance.close(restoreFocus);
    openSelectInstance = null;
  }

  document.querySelectorAll("select:not([data-native-select])").forEach((nativeSelect, idx) => {
    if (nativeSelect.dataset.glassInit === "true") return;
    nativeSelect.dataset.glassInit = "true";

    const wrap = document.createElement("div");
    wrap.className = "glass-select";
    if (nativeSelect.id === "calendar-view-select") wrap.classList.add("glass-select--pill");
    if (nativeSelect.closest(".inline-action-form")) wrap.classList.add("glass-select--compact");
    if (nativeSelect.style.flex) wrap.style.flex = nativeSelect.style.flex;
    if (nativeSelect.style.minWidth) wrap.style.minWidth = nativeSelect.style.minWidth;

    nativeSelect.parentNode.insertBefore(wrap, nativeSelect);
    wrap.appendChild(nativeSelect);
    nativeSelect.classList.add("glass-select-native");
    nativeSelect.tabIndex = -1;
    nativeSelect.setAttribute("aria-hidden", "true");

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "form-control glass-select-trigger";
    const menuId = `glass-select-menu-${idx}`;
    trigger.setAttribute("role", "combobox");
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    trigger.setAttribute("aria-controls", menuId);

    const associatedLabel = nativeSelect.id
      ? document.querySelector(`label[for="${CSS.escape(nativeSelect.id)}"]`)
      : null;
    if (associatedLabel) {
      if (!associatedLabel.id) associatedLabel.id = `glass-select-lbl-${idx}`;
      trigger.setAttribute("aria-labelledby", associatedLabel.id);
      associatedLabel.addEventListener("click", (e) => {
        e.preventDefault();
        trigger.focus();
      });
    } else if (nativeSelect.getAttribute("aria-label")) {
      trigger.setAttribute("aria-label", nativeSelect.getAttribute("aria-label"));
    }

    const valSpan = document.createElement("span");
    valSpan.className = "glass-select-value";

    const chevron = document.createElement("i");
    chevron.setAttribute("data-lucide", "chevron-down");
    chevron.className = "glass-select-chevron";

    trigger.appendChild(valSpan);
    trigger.appendChild(chevron);
    wrap.appendChild(trigger);

    const menu = document.createElement("ul");
    menu.id = menuId;
    menu.className = "glass-select-menu";
    menu.setAttribute("role", "listbox");
    menu.tabIndex = -1;
    if (associatedLabel) menu.setAttribute("aria-labelledby", associatedLabel.id);
    document.body.appendChild(menu);

    let optionItems = [];
    let highlightedIdx = -1;
    let typeBuffer = "";
    let typeTimer = null;

    function syncSelectedLabel() {
      const selectedOpt = nativeSelect.options[nativeSelect.selectedIndex];
      valSpan.textContent = selectedOpt ? selectedOpt.textContent : "";
      optionItems.forEach((li, i) => {
        const isSel = i === nativeSelect.selectedIndex;
        li.setAttribute("aria-selected", isSel ? "true" : "false");
      });
    }

    function buildOptions() {
      menu.textContent = "";
      optionItems = Array.from(nativeSelect.options).map((opt, optIdx) => {
        const li = document.createElement("li");
        li.id = `${menuId}-opt-${optIdx}`;
        li.className = "glass-select-option";
        li.setAttribute("role", "option");
        li.dataset.value = opt.value;
        li.setAttribute("aria-selected", opt.selected ? "true" : "false");

        const txt = document.createElement("span");
        txt.textContent = opt.textContent;
        const chk = document.createElement("i");
        chk.setAttribute("data-lucide", "check");
        chk.className = "glass-select-check";

        li.appendChild(txt);
        li.appendChild(chk);

        li.addEventListener("mouseenter", () => setHighlight(optIdx));
        li.addEventListener("click", (e) => {
          e.stopPropagation();
          chooseOption(optIdx);
        });
        menu.appendChild(li);
        return li;
      });
      syncSelectedLabel();
      if (window.lucide) window.lucide.createIcons();
    }

    function setHighlight(newIdx) {
      if (!optionItems.length) return;
      highlightedIdx = Math.max(0, Math.min(newIdx, optionItems.length - 1));
      optionItems.forEach((li, i) => li.classList.toggle("is-active", i === highlightedIdx));
      const activeLi = optionItems[highlightedIdx];
      if (activeLi) {
        menu.setAttribute("aria-activedescendant", activeLi.id);
        activeLi.scrollIntoView({ block: "nearest" });
      }
    }

    function positionMenu() {
      const rect = trigger.getBoundingClientRect();
      const menuHeight = Math.min(260, menu.scrollHeight || 220);
      const spaceBelow = window.innerHeight - rect.bottom - 12;
      const openUp = spaceBelow < Math.min(180, menuHeight) && rect.top > menuHeight + 12;

      menu.style.minWidth = `${Math.max(rect.width, 160)}px`;
      menu.style.maxWidth = `${Math.min(360, window.innerWidth - 24)}px`;
      const leftPos = Math.min(rect.left, window.innerWidth - Math.max(rect.width, 160) - 12);
      menu.style.left = `${Math.max(12, leftPos)}px`;

      if (openUp) {
        menu.style.top = "auto";
        menu.style.bottom = `${window.innerHeight - rect.top + 6}px`;
      } else {
        menu.style.bottom = "auto";
        menu.style.top = `${rect.bottom + 6}px`;
      }
    }

    function chooseOption(optIdx) {
      if (optIdx < 0 || optIdx >= nativeSelect.options.length) return;
      const changed = nativeSelect.selectedIndex !== optIdx;
      nativeSelect.selectedIndex = optIdx;
      syncSelectedLabel();
      closeAllSelects(true);
      if (changed) {
        nativeSelect.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }

    const instance = {
      open() {
        if (openSelectInstance && openSelectInstance !== instance) {
          closeAllSelects(false);
        }
        menu.classList.add("open");
        positionMenu();
        trigger.setAttribute("aria-expanded", "true");
        openSelectInstance = instance;
        setHighlight(nativeSelect.selectedIndex >= 0 ? nativeSelect.selectedIndex : 0);
        menu.focus();
      },
      close(restoreFocus = false) {
        menu.classList.remove("open");
        trigger.setAttribute("aria-expanded", "false");
        menu.removeAttribute("aria-activedescendant");
        if (openSelectInstance === instance) openSelectInstance = null;
        if (restoreFocus) trigger.focus();
      },
    };

    buildOptions();
    selectInstances.push(instance);

    nativeSelect.addEventListener("change", syncSelectedLabel);

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      if (menu.classList.contains("open")) {
        instance.close(false);
      } else {
        instance.open();
      }
    });

    trigger.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        instance.open();
      } else if (e.key.length === 1 && /\S/.test(e.key)) {
        instance.open();
        menu.dispatchEvent(new KeyboardEvent("keydown", { key: e.key, bubbles: false }));
      }
    });

    menu.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setHighlight(highlightedIdx + 1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setHighlight(highlightedIdx - 1);
      } else if (e.key === "Home") {
        e.preventDefault();
        setHighlight(0);
      } else if (e.key === "End") {
        e.preventDefault();
        setHighlight(optionItems.length - 1);
      } else if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        chooseOption(highlightedIdx);
      } else if (e.key === "Escape" || e.key === "Tab") {
        e.preventDefault();
        instance.close(e.key === "Escape");
      } else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        clearTimeout(typeTimer);
        typeBuffer += e.key.toLowerCase();
        typeTimer = setTimeout(() => { typeBuffer = ""; }, 600);
        const matchIdx = Array.from(nativeSelect.options).findIndex((opt) =>
          opt.textContent.trim().toLowerCase().startsWith(typeBuffer)
        );
        if (matchIdx !== -1) setHighlight(matchIdx);
      }
    });
  });

  document.addEventListener("click", (e) => {
    if (openSelectInstance && !e.target.closest(".glass-select") && !e.target.closest(".glass-select-menu")) {
      closeAllSelects(false);
    }
  });
  window.addEventListener("resize", () => closeAllSelects(false));
  window.addEventListener("scroll", () => {
    if (openSelectInstance) closeAllSelects(false);
  }, true);
});
