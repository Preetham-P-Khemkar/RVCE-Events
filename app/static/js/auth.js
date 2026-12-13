document.addEventListener("DOMContentLoaded", () => {
  // Password show/hide toggles
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isPassword = input.type === "password";
      input.type = isPassword ? "text" : "password";
      btn.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
      btn.innerHTML = isPassword
        ? '<i data-lucide="eye-off" style="width:18px;height:18px;"></i>'
        : '<i data-lucide="eye" style="width:18px;height:18px;"></i>';
      if (window.lucide) window.lucide.createIcons();
    });
  });

  // Sync floating labels when values exist or browser autofill activates
  function syncFloatingState(input) {
    const wrap = input.closest(".floating-field");
    if (!wrap) return;
    let isAutofilled = false;
    try {
      isAutofilled = input.matches(":-webkit-autofill") || input.matches(":autofill");
    } catch {
      // ignore selector unsupported
    }
    wrap.classList.toggle("is-filled", Boolean(input.value) || isAutofilled);
  }

  document.querySelectorAll(".floating-field input.form-control").forEach((input) => {
    syncFloatingState(input);
    input.addEventListener("input", () => syncFloatingState(input));
    input.addEventListener("change", () => syncFloatingState(input));
    input.addEventListener("animationstart", (e) => {
      if (e.animationName === "onAutoFillStart") {
        input.closest(".floating-field")?.classList.add("is-filled");
      }
    });
  });

  [150, 550].forEach((delay) => {
    setTimeout(() => {
      document.querySelectorAll(".floating-field input.form-control").forEach(syncFloatingState);
    }, delay);
  });

  // Reset submit buttons if restored via back-forward cache
  window.addEventListener("pageshow", () => {
    document.querySelectorAll(".floating-field input.form-control").forEach(syncFloatingState);
    document.querySelectorAll("[data-auth-form] button[type='submit']").forEach((btn) => {
      if (btn.dataset.originalHtml) {
        btn.classList.remove("is-loading");
        btn.innerHTML = btn.dataset.originalHtml;
      }
    });
  });

  function triggerShake(panel) {
    if (!panel) return;
    panel.classList.remove("has-auth-error");
    void panel.offsetWidth;
    panel.classList.add("has-auth-error");
  }

  // Loading state on auth forms
  document.querySelectorAll("[data-auth-form]").forEach((form) => {
    const panel = form.closest(".auth-form-panel");
    form.addEventListener("submit", () => {
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn) {
        if (!submitBtn.dataset.originalHtml) {
          submitBtn.dataset.originalHtml = submitBtn.innerHTML;
        }
        submitBtn.classList.add("is-loading");
        submitBtn.textContent = "";
        const spinner = document.createElement("span");
        spinner.className = "btn-spinner";
        spinner.setAttribute("aria-hidden", "true");
        const label = document.createElement("span");
        label.textContent = submitBtn.dataset.loadingText || "Please wait...";
        submitBtn.appendChild(spinner);
        submitBtn.appendChild(label);
      }
    });

    // Live inline blur validation on required auth fields
    form.querySelectorAll("input.form-control").forEach((input) => {
      input.addEventListener("blur", () => {
        const val = input.value.trim();
        if (!val && input.hasAttribute("required")) {
          input.classList.add("is-invalid");
          triggerShake(panel);
        } else {
          input.classList.remove("is-invalid");
        }
      });
    });
  });

  // Forgot password modal
  const forgotOpen = document.getElementById("forgot-password-btn");
  const forgotModal = document.getElementById("forgot-modal");
  const forgotClose = document.getElementById("close-forgot-btn");
  if (forgotOpen && forgotModal) {
    forgotOpen.addEventListener("click", (e) => {
      e.preventDefault();
      forgotModal.classList.add("open");
    });
    if (forgotClose) {
      forgotClose.addEventListener("click", () => forgotModal.classList.remove("open"));
    }
    forgotModal.addEventListener("click", (e) => {
      if (e.target === forgotModal) forgotModal.classList.remove("open");
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && forgotModal.classList.contains("open")) {
        forgotModal.classList.remove("open");
      }
    });
  }

  // Password strength meter on registration
  const regPw = document.getElementById("reg-password");
  const fill = document.getElementById("strength-fill");
  const label = document.getElementById("strength-label");
  if (regPw && fill && label) {
    regPw.addEventListener("input", () => {
      const val = regPw.value;
      let score = 0;
      if (val.length >= 8) score++;
      if (/[A-Z]/.test(val) && /[a-z]/.test(val)) score++;
      if (/\d/.test(val)) score++;
      if (/[^A-Za-z0-9]/.test(val)) score++;

      const states = [
        { pct: "0%", color: "transparent", text: "Enter at least 8 characters" },
        { pct: "28%", color: "#F87171", text: "Weak — add uppercase, numbers & symbols" },
        { pct: "55%", color: "#FBBF24", text: "Fair — getting stronger" },
        { pct: "80%", color: "#60A5FA", text: "Good password" },
        { pct: "100%", color: "#34D399", text: "Strong password" },
      ];
      const state = val.length === 0 ? states[0] : states[Math.max(1, score)];
      fill.style.width = state.pct;
      fill.style.backgroundColor = state.color;
      label.textContent = state.text;
    });
  }
});
