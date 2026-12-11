// Progressive enhancement: the complete Django form works without JavaScript.
(() => {
  const form = document.querySelector("[data-questionnaire]");
  if (!form) return;
  const answers = [...form.querySelectorAll("[data-answer]")];
  const editors = [...form.querySelectorAll("[data-question]")];
  const picks = [...form.querySelectorAll("[data-prompt]")];
  let dirty = false;
  let active = editors[0]?.dataset.question;
  const count = () => answers.filter((field) => field.value.trim()).length;
  const showPrompt = (key, focus = false) => {
    active = key;
    editors.forEach((editor) => {
      editor.hidden = editor.dataset.question !== key;
    });
    picks.forEach((pick) =>
      pick.setAttribute("aria-expanded", String(pick.dataset.prompt === key)),
    );
    const editor = editors.find((item) => item.dataset.question === key);
    if (focus) {
      editor?.querySelector("textarea").focus({ preventScroll: true });
      if (window.matchMedia("(max-width: 760px)").matches)
        editor?.scrollIntoView({ block: "center" });
    }
  };
  const steps = [...form.querySelectorAll("[data-step]")];
  const showStep = (name, focus = false) => {
    steps.forEach((step) => {
      step.hidden = step.dataset.step !== name;
    });
    form
      .querySelectorAll("[data-journey-nav] [data-step-go]")
      .forEach((button) => {
        if (button.dataset.stepGo === name)
          button.setAttribute("aria-current", "step");
        else button.removeAttribute("aria-current");
      });
    if (focus) {
      if (name === "campus")
        document.getElementById("campus-title").focus({ preventScroll: true });
      else
        picks
          .find((pick) => pick.dataset.prompt === active)
          ?.focus({ preventScroll: true });
      form
        .querySelector("[data-journey-nav]")
        .scrollIntoView({ block: "start" });
    }
  };
  const update = () => {
    answers.forEach((field) => {
      const counter = form.querySelector(`[data-count-for="${field.id}"]`);
      if (counter) counter.textContent = `${[...field.value].length} / 200`;
      const key = field.closest("[data-question]").dataset.question;
      const pick = picks.find((item) => item.dataset.prompt === key);
      const filled = Boolean(field.value.trim());
      pick.classList.toggle("answered", filled);
      pick.querySelector(".prompt-check").textContent = filled ? "✓" : "+";
      pick.querySelector("[data-answer-status]").textContent = filled
        ? "Answered"
        : "Not answered";
    });
    const answered = count();
    form.querySelector("[data-answer-progress]").textContent =
      answered >= 2
        ? `${answered} answered. Looking like you!`
        : `${answered} of 2 little things added`;
    form
      .querySelectorAll(".progress-petals i")
      .forEach((petal, i) => petal.classList.toggle("filled", answered > i));
    if (answered >= 2)
      form.querySelector("[data-minimum-message]").hidden = true;
  };
  picks.forEach((pick) =>
    pick.addEventListener("click", () => showPrompt(pick.dataset.prompt, true)),
  );
  form.querySelectorAll("[data-next-prompt]").forEach((button) =>
    button.addEventListener("click", () => {
      const next =
        (editors.findIndex((editor) => editor.dataset.question === active) +
          1) %
        editors.length;
      showPrompt(editors[next].dataset.question, true);
    }),
  );
  form.querySelectorAll("[data-step-go]").forEach((button) =>
    button.addEventListener("click", () => {
      if (button.dataset.stepGo === "campus" && count() < 2) {
        form.querySelector("[data-minimum-message]").hidden = false;
        form.querySelector("[data-minimum-message]").focus();
        return;
      }
      showStep(button.dataset.stepGo, true);
    }),
  );
  // Native fields remain the source of truth; these buttons are an accessible visual picker.
  const enhanceChoice = (selector, searchable) => {
    const wrapper = form.querySelector(selector);
    const select = wrapper.querySelector("select");
    const label = wrapper.querySelector("label");
    const group = document.createElement("div");
    group.className = searchable ? "school-picker" : "year-picker";
    group.setAttribute("role", "group");
    label.id = `${select.id}-label`;
    group.setAttribute("aria-labelledby", label.id);
    const buttons = [...select.options]
      .filter((option) => option.value)
      .map((option) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "choice-chip";
        button.textContent = option.text;
        button.dataset.value = option.value;
        button.addEventListener("click", () => {
          select.value = option.value;
          select.dispatchEvent(new Event("change", { bubbles: true }));
          sync();
        });
        group.append(button);
        return button;
      });
    const sync = () =>
      buttons.forEach((button) =>
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.value === select.value),
        ),
      );
    if (searchable) {
      const search = document.createElement("input");
      search.type = "search";
      search.placeholder = "Find your school…";
      search.id = `${select.id}-search`;
      search.setAttribute("aria-label", "Find your school");
      search.autocomplete = "off";
      label.htmlFor = search.id;
      const empty = document.createElement("p");
      empty.className = "help";
      empty.hidden = true;
      empty.textContent = "No school found. Try a different word.";
      empty.setAttribute("role", "status");
      search.addEventListener("input", () => {
        buttons.forEach((button) => {
          button.hidden = !button.textContent
            .toLowerCase()
            .includes(search.value.trim().toLowerCase());
        });
        empty.hidden = buttons.some((button) => !button.hidden);
      });
      wrapper.append(search, group, empty);
    } else {
      label.removeAttribute("for");
      wrapper.append(group);
    }
    // Server validation still requires these fields, without hiding a native invalid control.
    select.hidden = true;
    select.required = false;
    sync();
  };
  enhanceChoice("[data-school-field]", true);
  enhanceChoice("[data-year-field]", false);
  answers.forEach((field) => field.addEventListener("input", update));
  form.addEventListener("change", () => {
    dirty = true;
  });
  form.addEventListener("input", (event) => {
    if (!event.target.name) return;
    dirty = true;
    form.querySelector("[data-unsaved-status]").textContent =
      "Unsaved changes · save to continue to the weekly drop.";
  });
  // Reveal the right card before the browser focuses an overlong legacy answer.
  form.addEventListener(
    "invalid",
    (event) => {
      const editor = event.target.closest("[data-question]");
      showStep(editor ? "interests" : "campus");
      if (editor) showPrompt(editor.dataset.question);
    },
    true,
  );
  form.querySelectorAll("[data-form-errors] a").forEach((link) =>
    link.addEventListener("click", () => {
      const target = document.getElementById(link.hash.slice(1));
      const editor = target?.closest("[data-question]");
      showStep(editor ? "interests" : "campus");
      if (editor) showPrompt(editor.dataset.question, true);
      else if (target?.hidden)
        target
          .closest(".field")
          ?.querySelector(
            'input:not([hidden]), button[aria-pressed="true"], button',
          )
          ?.focus();
    }),
  );
  form.addEventListener("submit", (event) => {
    if (count() < 2) {
      event.preventDefault();
      showStep("interests");
      const message = form.querySelector("[data-minimum-message]");
      message.hidden = false;
      message.focus();
      return;
    }
    if (!form.elements.school.value || !form.elements.class_year.value) {
      event.preventDefault();
      showStep("campus");
      const message = form.querySelector("[data-campus-save-message]");
      message.hidden = false;
      message.focus();
      return;
    }
    dirty = false;
  });
  window.addEventListener("beforeunload", (event) => {
    if (dirty) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  form.classList.add("enhanced");
  form
    .querySelectorAll(
      "[data-journey-nav], [data-prompt-collection], [data-step-go], [data-next-prompt]",
    )
    .forEach((el) => {
      el.hidden = false;
    });
  const errorEditor = editors.find((editor) =>
    editor.querySelector(".errorlist"),
  );
  showPrompt(
    (
      errorEditor ||
      editors.find((editor) => editor.querySelector("textarea").value.trim()) ||
      editors[0]
    ).dataset.question,
  );
  showStep(
    !errorEditor && form.querySelector('[data-step="campus"] .errorlist')
      ? "campus"
      : "interests",
  );
  update();
})();
