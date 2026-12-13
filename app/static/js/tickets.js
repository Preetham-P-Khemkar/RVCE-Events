document.addEventListener("DOMContentLoaded", () => {
  function syncFaceAccessibility(flipper) {
    const flipped = flipper.classList.contains("is-flipped");
    const front = flipper.querySelector(".ticket-face--front");
    const back = flipper.querySelector(".ticket-face--back");
    if (front) {
      front.setAttribute("aria-hidden", flipped ? "true" : "false");
      front.querySelectorAll("a, button, input").forEach((el) => {
        el.tabIndex = flipped ? -1 : 0;
      });
    }
    if (back) {
      back.setAttribute("aria-hidden", flipped ? "false" : "true");
      back.querySelectorAll("a, button, input").forEach((el) => {
        el.tabIndex = flipped ? 0 : -1;
      });
    }
    flipper.querySelectorAll("[data-flip-ticket]").forEach((btn) => {
      btn.setAttribute("aria-pressed", flipped ? "true" : "false");
    });
  }

  function toggleFlip(flipper, returnFocusToOtherFace = false) {
    if (!flipper) return;
    const willFlip = !flipper.classList.contains("is-flipped");
    flipper.classList.toggle("is-flipped", willFlip);
    syncFaceAccessibility(flipper);
    if (returnFocusToOtherFace) {
      const targetBtn = flipper.querySelector(
        willFlip ? ".ticket-face--back [data-flip-ticket]" : ".ticket-face--front [data-flip-ticket]"
      );
      if (targetBtn) {
        setTimeout(() => targetBtn.focus(), 80);
      }
    }
  }

  document.querySelectorAll(".ticket-flipper").forEach((flipper) => {
    syncFaceAccessibility(flipper);

    flipper.addEventListener("click", (e) => {
      const flipBtn = e.target.closest("[data-flip-ticket]");
      if (flipBtn) {
        e.preventDefault();
        toggleFlip(flipper, true);
        return;
      }
      if (e.target.closest("a, button, form, input")) return;
      toggleFlip(flipper, false);
    });

    flipper.addEventListener("keydown", (e) => {
      if (e.target !== flipper) return;
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        toggleFlip(flipper, true);
      }
    });
  });
});
