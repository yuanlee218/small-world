(() => {
  const resume = document.querySelector("[data-auto-demo]");
  if (resume) {
    resume.requestSubmit();
    return;
  }
  const match = document.querySelector("[data-live-match]");
  if (
    !match ||
    !["matched", "intent_waiting", "mutual", "meeting_waiting"].includes(
      match.dataset.state,
    )
  )
    return;
  let timer;
  const check = async () => {
    if (document.hidden) return;
    try {
      const response = await fetch(location.pathname, {
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      if (
        !response.ok ||
        !response.headers.get("content-type")?.includes("application/json")
      ) {
        clearInterval(timer);
        return;
      }
      const update = await response.json();
      if (update.state !== match.dataset.state) location.reload();
    } catch {
      /* Keep the current card and the manual refresh link. */
    }
  };
  timer = setInterval(check, 5000);
  document.addEventListener("visibilitychange", check);
  window.addEventListener("pagehide", () => clearInterval(timer));
})();
