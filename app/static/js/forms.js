document.addEventListener("DOMContentLoaded", () => {
  // 1. Vendored Flatpickr Date/Time Picker (Monday first, no past dates, end > start)
  const startInput = document.querySelector('[data-flatpickr="start"]');
  const endInput = document.querySelector('[data-flatpickr="end"]');
  let startPicker = null;
  let endPicker = null;

  if (typeof window.flatpickr === "function" && startInput && endInput) {
    const isEdit = startInput.getAttribute("data-is-edit") === "1";
    const nowIstStr = startInput.getAttribute("data-min-date") || new Date();
    const minStart = isEdit && startInput.value && new Date(startInput.value) < new Date(nowIstStr)
      ? startInput.value
      : nowIstStr;

    const baseOpts = {
      enableTime: true,
      time_24hr: false,
      minuteIncrement: 5,
      dateFormat: "Y-m-d\\TH:i",
      altInput: true,
      altFormat: "D, d M Y · h:i K",
      altInputClass: "form-control flatpickr-alt-input",
      disableMobile: true,
      locale: { firstDayOfWeek: 1 },
    };

    endPicker = window.flatpickr(endInput, {
      ...baseOpts,
      minDate: startInput.value || minStart,
      onChange: () => {
        endInput.dispatchEvent(new Event("change", { bubbles: true }));
      },
    });

    startPicker = window.flatpickr(startInput, {
      ...baseOpts,
      minDate: minStart,
      onChange: (selectedDates) => {
        if (selectedDates && selectedDates[0] && endPicker) {
          const minEnd = new Date(selectedDates[0].getTime() + 5 * 60000);
          endPicker.set("minDate", minEnd);
          const currentEnd = endPicker.selectedDates[0];
          if (!currentEnd || currentEnd <= selectedDates[0]) {
            endPicker.setDate(new Date(selectedDates[0].getTime() + 2 * 3600000), true);
          }
        }
        startInput.dispatchEvent(new Event("change", { bubbles: true }));
      },
    });
  }

  // 2. Glass Drag-and-Drop Cover Uploader
  const dropzone = document.getElementById("cover-dropzone");
  const fileInput = document.getElementById("cover-file-input");
  const promptEl = document.getElementById("dropzone-prompt");
  const previewEl = document.getElementById("dropzone-preview");
  const thumbEl = document.getElementById("dropzone-thumb");
  const nameEl = document.getElementById("dropzone-filename");
  const sizeEl = document.getElementById("dropzone-filesize");
  const removeBtn = document.getElementById("cover-remove-btn");

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function showFileError(msg) {
    const group = dropzone ? dropzone.closest(".form-group") : null;
    if (!group) return;
    let errEl = group.querySelector(".inline-validation-msg");
    if (!errEl) {
      errEl = document.createElement("span");
      errEl.className = "inline-validation-msg";
      errEl.setAttribute("aria-live", "polite");
      group.appendChild(errEl);
    }
    errEl.textContent = msg;
    dropzone.classList.toggle("is-invalid", Boolean(msg));
  }

  function handleSelectedFile(file) {
    if (!file) return;
    const allowed = ["png", "jpg", "jpeg", "webp"];
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    if (!allowed.includes(ext)) {
      if (fileInput) fileInput.value = "";
      showFileError("Only PNG, JPG, JPEG, or WEBP images are allowed.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      if (fileInput) fileInput.value = "";
      showFileError("Cover image must be 2 MB or smaller.");
      return;
    }

    showFileError("");
    if (nameEl) nameEl.textContent = file.name;
    if (sizeEl) sizeEl.textContent = `${formatBytes(file.size)} · Ready to upload`;
    const reader = new FileReader();
    reader.onload = (ev) => {
      if (thumbEl && ev.target && typeof ev.target.result === "string") {
        thumbEl.src = ev.target.result;
      }
      if (promptEl) promptEl.style.display = "none";
      if (previewEl) previewEl.style.display = "flex";
    };
    reader.readAsDataURL(file);
  }

  if (dropzone && fileInput) {
    dropzone.addEventListener("click", (e) => {
      if (e.target.closest("#cover-remove-btn")) return;
      fileInput.click();
    });

    dropzone.addEventListener("keydown", (e) => {
      if (e.target !== dropzone) return;
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fileInput.click();
      }
    });

    fileInput.addEventListener("change", () => {
      if (fileInput.files && fileInput.files[0]) {
        handleSelectedFile(fileInput.files[0]);
      }
    });

    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.add("is-dragover");
      });
    });

    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.remove("is-dragover");
      });
    });

    dropzone.addEventListener("drop", (e) => {
      const files = e.dataTransfer && e.dataTransfer.files;
      if (files && files[0]) {
        try {
          const dt = new DataTransfer();
          dt.items.add(files[0]);
          fileInput.files = dt.files;
        } catch {
          // fallback: validate preview cleanly even if DataTransfer assignment unsupported
        }
        handleSelectedFile(files[0]);
      }
    });

    if (removeBtn) {
      removeBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        fileInput.value = "";
        if (thumbEl) thumbEl.removeAttribute("src");
        if (nameEl) nameEl.textContent = "";
        if (sizeEl) sizeEl.textContent = "";
        if (previewEl) previewEl.style.display = "none";
        if (promptEl) promptEl.style.display = "flex";
        showFileError("");
        dropzone.focus();
      });
    }
  }

  // 3. Inline Form Field Validation
  document.querySelectorAll("[data-validate-form]").forEach((form) => {
    function getOrCreateMsgEl(field) {
      const group = field.closest(".form-group");
      if (!group) return null;
      let msgEl = group.querySelector(".inline-validation-msg");
      if (!msgEl) {
        msgEl = document.createElement("span");
        msgEl.className = "inline-validation-msg";
        msgEl.setAttribute("aria-live", "polite");
        group.appendChild(msgEl);
      }
      return msgEl;
    }

    function setFieldState(field, errorText) {
      const visualTarget = field._flatpickr && field._flatpickr.altInput ? field._flatpickr.altInput : field;
      const msgEl = getOrCreateMsgEl(field);
      if (errorText) {
        visualTarget.classList.add("is-invalid");
        visualTarget.classList.remove("is-valid");
        visualTarget.setAttribute("aria-invalid", "true");
        if (msgEl) msgEl.textContent = errorText;
      } else {
        visualTarget.classList.remove("is-invalid");
        if (field.value && field.type !== "file") visualTarget.classList.add("is-valid");
        visualTarget.removeAttribute("aria-invalid");
        if (msgEl) msgEl.textContent = "";
      }
    }

    function validateField(field) {
      if (field.type === "hidden" || field.type === "submit" || field.type === "file") return true;

      const val = (field.value || "").trim();
      if (field.hasAttribute("required") && !val) {
        setFieldState(field, "This field is required.");
        return false;
      }
      const minLen = parseInt(field.getAttribute("data-minlength") || field.getAttribute("minlength") || "0", 10);
      if (minLen && val.length > 0 && val.length < minLen) {
        setFieldState(field, `Enter at least ${minLen} characters.`);
        return false;
      }
      if (field.type === "number" && field.hasAttribute("min")) {
        const minVal = parseFloat(field.getAttribute("min"));
        if (val && parseFloat(val) < minVal) {
          setFieldState(field, `Value must be at least ${minVal}.`);
          return false;
        }
      }

      if (field.name === "end_at" || field.name === "start_at") {
        const sField = form.querySelector('[name="start_at"]');
        const eField = form.querySelector('[name="end_at"]');
        if (sField && eField && sField.value && eField.value) {
          if (new Date(eField.value) <= new Date(sField.value)) {
            setFieldState(eField, "End date and time must be after start date and time.");
            return false;
          }
          if (eField !== field) setFieldState(eField, "");
        }
      }

      setFieldState(field, "");
      return true;
    }

    form.querySelectorAll("input.form-control, textarea.form-control, select.form-control").forEach((field) => {
      if (field.classList.contains("flatpickr-alt-input")) return;
      field.addEventListener("blur", () => validateField(field));
      field.addEventListener("change", () => validateField(field));
    });
  });
});
