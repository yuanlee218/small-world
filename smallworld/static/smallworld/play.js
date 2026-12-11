(() => {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  // A small, bounded response to the pointer. No looping motion or scroll hijacking.
  document.querySelectorAll("[data-tilt]").forEach((sticker) => {
    sticker.addEventListener("pointermove", (event) => {
      if (reduced.matches || event.pointerType !== "mouse") return;
      const box = sticker.getBoundingClientRect();
      sticker.style.setProperty(
        "--tilt-x",
        `${((event.clientY - box.top) / box.height - 0.5) * -12}deg`,
      );
      sticker.style.setProperty(
        "--tilt-y",
        `${((event.clientX - box.left) / box.width - 0.5) * 12}deg`,
      );
    });
    sticker.addEventListener("pointerleave", () => {
      sticker.style.setProperty("--tilt-x", "0deg");
      sticker.style.setProperty("--tilt-y", "0deg");
    });
  });
  const auth = document.querySelector(".auth-panel");
  if (auth) {
    const friends = auth.querySelector(".auth-friends");
    auth.addEventListener("focusin", (event) => {
      friends?.classList.toggle(
        "is-shy",
        event.target.matches('input[type="password"]'),
      );
    });
    auth.addEventListener("focusout", () =>
      friends?.classList.remove("is-shy"),
    );
    auth.addEventListener("pointermove", (event) => {
      if (reduced.matches || event.pointerType !== "mouse") return;
      const box = auth.getBoundingClientRect();
      friends?.style.setProperty(
        "--look",
        `${Math.max(-2, Math.min(2, (event.clientX - box.left - box.width / 2) / 60))}px`,
      );
    });
    auth.addEventListener("pointerleave", () =>
      friends?.style.setProperty("--look", "0px"),
    );
  }
  const demo = document.querySelector("[data-overlap]");
  if (!demo) return;
  const stories = [
    [
      "I rescue old film cameras.",
      "My weekends are spent fixing a Pentax.",
      "Old cameras, new friends.",
    ],
    [
      "I collect Japanese jazz records.",
      "I’m always digging for a Ryo Fukui LP.",
      "Different playlists. Same deep cut.",
    ],
    [
      "I keep a very demanding sourdough starter.",
      "My Sunday ritual? Baking a sourdough loaf.",
      "A friendship with a little starter.",
    ],
    [
      "I could talk about vintage transit maps for hours.",
      "My wall is covered in old subway maps.",
      "A new stop on the same line.",
    ],
  ];
  let current = 0;
  const shuffle = demo.querySelector("[data-demo-shuffle]");
  shuffle.hidden = false;
  shuffle.addEventListener("click", () => {
    current = (current + 1) % stories.length;
    ["a", "b", "result"].forEach((key, i) => {
      demo.querySelector(`[data-demo-${key}]`).textContent =
        stories[current][i];
    });
    if (!reduced.matches && demo.animate) {
      demo.querySelectorAll(".person-note").forEach((note, i) =>
        note.animate(
          [
            {
              transform: `translateX(${i ? 18 : -18}px) rotate(${i ? 4 : -4}deg)`,
            },
            { transform: "translateX(0) rotate(0deg)", opacity: 1 },
          ],
          { duration: 420, easing: "cubic-bezier(.2,.8,.2,1)" },
        ),
      );
      demo
        .querySelector(".overlap-result")
        .animate([{ transform: "scale(.92)" }, { transform: "scale(1)" }], {
          duration: 350,
        });
    }
  });
})();
