// Progressive enhancement; Django validation remains authoritative without JavaScript.
(() => {
  const form = document.querySelector("[data-questionnaire]");
  if (!form) return;
  const answers = [...form.querySelectorAll("[data-answer]")];
  const update = () => {
    let answered = 0;
    for (const field of answers) {
      if (field.value.trim()) answered += 1;
      const counter = form.querySelector(`[data-count-for="${field.id}"]`);
      // Count Unicode code points to match Django/Python's length check.
      if (counter) counter.textContent = `${[...field.value].length} / 200`;
    }
    const progress = form.querySelector("[data-answer-progress]");
    if (progress)
      progress.textContent = `${answered} answered · ${Math.max(0, 2 - answered)} more required`;
  };
  answers.forEach((field) => field.addEventListener("input", update));
  form.addEventListener("submit", () => {
    // Keep enabled: native validation or a failed request must not strand the user.
    form.setAttribute("aria-busy", "true");
  });
  window.addEventListener("pageshow", () => form.removeAttribute("aria-busy"));
  update();
})();
