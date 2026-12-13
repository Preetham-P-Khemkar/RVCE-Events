document.addEventListener("DOMContentLoaded", () => {
  const startBtn = document.getElementById("start-qr-btn");
  const stopBtn = document.getElementById("stop-qr-btn");
  const viewportEl = document.getElementById("scanner-viewport");
  const overlayEl = document.getElementById("scanner-overlay");
  const resultBox = document.getElementById("live-scan-result");
  const eventSelect = document.getElementById("scanner-event-select");
  const csrfToken =
    document.querySelector('meta[name="csrf-token"]')?.content ||
    document.querySelector('input[name="csrf_token"]')?.value ||
    "";

  if (eventSelect) {
    eventSelect.addEventListener("change", () => {
      window.location.href = `/checkin/scanner?event_id=${encodeURIComponent(eventSelect.value)}`;
    });
  }

  let html5QrCode = null;
  let lastScanned = "";
  let lastScanTime = 0;

  function setScannerUiActive(active) {
    if (viewportEl) viewportEl.style.display = active ? "block" : "none";
    if (overlayEl) overlayEl.style.display = active ? "block" : "none";
    if (startBtn) startBtn.style.display = active ? "none" : "inline-flex";
    if (stopBtn) stopBtn.style.display = active ? "inline-flex" : "none";
  }

  function renderScanOutcome(data) {
    if (!resultBox) return;
    const themes = {
      success: { cls: "checkin-state--success", icon: "check-circle-2", label: "Check-In Confirmed" },
      duplicate: { cls: "checkin-state--duplicate", icon: "alert-triangle", label: "Duplicate Ticket" },
      invalid: { cls: "checkin-state--invalid", icon: "x-circle", label: "Invalid Ticket" },
      permission_denied: { cls: "checkin-state--duplicate", icon: "camera-off", label: "Camera Permission Needed" },
      not_confirmed: { cls: "checkin-state--invalid", icon: "clock", label: "Not Confirmed" },
      forbidden: { cls: "checkin-state--invalid", icon: "shield-alert", label: "Forbidden" },
    };
    const theme = themes[data.outcome] || themes.invalid;
    resultBox.style.display = "block";
    resultBox.textContent = "";

    const card = document.createElement("div");
    card.className = `checkin-state-card ${theme.cls}`;

    const iconWrap = document.createElement("div");
    iconWrap.className = "checkin-state-icon";
    const icon = document.createElement("i");
    icon.setAttribute("data-lucide", theme.icon);
    icon.style.width = "20px";
    icon.style.height = "20px";
    iconWrap.appendChild(icon);

    const body = document.createElement("div");
    body.style.minWidth = "0";

    const title = document.createElement("div");
    title.style.cssText = "font-weight:700;font-size:1rem;margin-bottom:4px;color:#fff;";
    title.textContent = theme.label;

    const msg = document.createElement("div");
    msg.style.cssText = "font-size:0.88rem;color:var(--text-primary);line-height:1.45;";
    msg.textContent = data.message || "";

    body.appendChild(title);
    body.appendChild(msg);

    if (data.attendee) {
      const meta = document.createElement("div");
      meta.style.cssText = "margin-top:6px;font-size:0.78rem;color:var(--text-secondary);";
      meta.textContent = data.usn ? `${data.attendee} · ${data.usn}` : data.attendee;
      body.appendChild(meta);
    }

    card.appendChild(iconWrap);
    card.appendChild(body);
    resultBox.appendChild(card);
    if (window.lucide) window.lucide.createIcons();
  }

  async function submitToken(token) {
    const selectedEventId = eventSelect ? eventSelect.value : null;
    try {
      const res = await fetch("/checkin/api/scan", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify({ token, event_id: selectedEventId }),
      });
      const data = await res.json();
      renderScanOutcome(data);
      if (data.outcome === "success") {
        setTimeout(() => window.location.reload(), 1200);
      }
    } catch (err) {
      renderScanOutcome({ outcome: "invalid", message: "Network error while verifying ticket." });
    }
  }

  if (startBtn && viewportEl && typeof Html5Qrcode !== "undefined") {
    startBtn.addEventListener("click", async () => {
      try {
        html5QrCode = new Html5Qrcode("qr-reader");
        setScannerUiActive(true);
        await html5QrCode.start(
          { facingMode: "environment" },
          { fps: 10, qrbox: { width: 220, height: 220 } },
          (decodedText) => {
            const now = Date.now();
            if (decodedText === lastScanned && now - lastScanTime < 2500) return;
            lastScanned = decodedText;
            lastScanTime = now;
            submitToken(decodedText);
          },
          () => {}
        );
      } catch (err) {
        setScannerUiActive(false);
        const errName = err && err.name ? String(err.name) : "";
        const errMsg = String(err || "").toLowerCase();
        const isDenied =
          errName === "NotAllowedError" ||
          errName === "PermissionDeniedError" ||
          errMsg.includes("permission") ||
          errMsg.includes("denied");

        renderScanOutcome({
          outcome: isDenied ? "permission_denied" : "invalid",
          message: isDenied
            ? "Camera access was blocked. Allow camera permission from the lock/camera icon in your browser address bar, then click Start Camera Scanner again — or type/paste the ticket token below."
            : "Camera unavailable (requires localhost/HTTPS and an attached camera). Use Manual Ticket Code Entry or the attendee roster below.",
        });
      }
    });
  }

  if (stopBtn) {
    stopBtn.addEventListener("click", async () => {
      if (html5QrCode) {
        try {
          await html5QrCode.stop();
        } catch (e) {
          // ignore
        }
      }
      setScannerUiActive(false);
    });
  }
});
