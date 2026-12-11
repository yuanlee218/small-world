(() => {
  const form = document.querySelector("[data-find-match]");
  if (!form) return;
  let submitting = false;
  form.addEventListener("submit", (event) => {
    if (submitting) {
      event.preventDefault();
      return;
    }
    submitting = true;
    if (event.submitter?.value !== "join") return;
    const progress = document.querySelector("[data-matching-progress]");
    progress.hidden = false;
    form.setAttribute("aria-busy", "true");
    event.submitter.textContent = "Finding your connection…";
    event.submitter.setAttribute("aria-disabled", "true");
    progress.focus();
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) location.reload();
  });
})();
