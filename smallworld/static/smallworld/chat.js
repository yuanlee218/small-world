(() => {
  const form = document.querySelector("[data-chat-form]");
  if (!form) return;
  const input = form.elements.body;
  const log = document.querySelector("[data-chat-log]");
  const messages = document.querySelector("[data-chat-messages]");
  const typing = document.querySelector("[data-chat-typing]");
  const error = document.querySelector("[data-chat-error]");
  const send = form.querySelector("button[type=submit]");
  const starters = document.querySelector("[data-chat-starters]");
  let busy = false;
  starters.hidden = false;
  starters.querySelectorAll("button").forEach((button) =>
    button.addEventListener("click", () => {
      input.value = button.dataset.starter;
      input.focus();
    }),
  );
  const scrollToEnd = () => {
    log.scrollTop = log.scrollHeight;
  };
  scrollToEnd();
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return;
    if (!input.value.trim()) {
      input.focus();
      return;
    }
    busy = true;
    send.disabled = true;
    input.readOnly = true;
    typing.hidden = false;
    error.hidden = true;
    form.setAttribute("aria-busy", "true");
    scrollToEnd();
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!response.headers.get("content-type")?.includes("application/json"))
        throw Error(
          "Your session may have expired. Refresh and sign in again; your draft is still here.",
        );
      const result = await response.json();
      if (!response.ok)
        throw Error(result.error || "Couldn’t send. Please try again.");
      result.messages.forEach((message) => {
        if (messages.querySelector(`[data-message-id="${message.id}"]`)) return;
        const bubble = document.createElement("div");
        bubble.className = `chat-message ${message.mine ? "mine" : "theirs"}`;
        bubble.dataset.messageId = message.id;
        const author = document.createElement("span");
        author.className = "message-author";
        author.textContent = message.mine
          ? "You"
          : form.dataset.partnerName;
        const body = document.createElement("p");
        body.textContent = message.body;
        bubble.append(author, body);
        messages.append(bubble);
      });
      form.elements.client_id.value = result.client_id;
      input.value = "";
    } catch (failure) {
      error.textContent =
        failure.message ||
        "Couldn’t send. Your draft is still here; try again.";
      error.hidden = false;
    } finally {
      busy = false;
      send.disabled = false;
      input.readOnly = false;
      typing.hidden = true;
      form.removeAttribute("aria-busy");
      scrollToEnd();
      input.focus({ preventScroll: true });
    }
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
})();
