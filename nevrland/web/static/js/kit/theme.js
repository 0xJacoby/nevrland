/* The theme switch at the spine's foot: one attribute on <html> selects
   the token set, and this browser's storage remembers the choice — a look
   is the medium's own, so it is kept where the medium keeps things, not in
   the story's settings. Until the first click the page follows the OS and
   the attribute is absent; a click pins the other theme, "dark" or
   "light", whatever the OS says from then on. The knob shows the theme in
   FORCE — the pin when there is one, else what the OS chose — never the
   pin alone: on a dark OS an unpinned page is dark, and a knob reading
   light beside a dark page is a switch that does nothing. The head's
   inline line applies the stored pin before the first paint; this only
   keeps the switch true to it, and answers the click. The sun and the
   moon are labels, not lamps: the knob's position is the whole of the
   state, and both stay one colour. */

import { $ } from "./dom.js";

export function wireTheme() {
  const control = $("[data-theme-switch]");
  if (!control) return;
  const os = window.matchMedia("(prefers-color-scheme: dark)");
  const inForce = () => {
    const pin = document.documentElement.dataset.theme;
    if (pin === "dark" || pin === "light") return pin;
    return os.matches ? "dark" : "light";
  };
  const show = () => control.setAttribute("aria-checked", String(inForce() === "dark"));
  show();
  // an unpinned page turns with the OS, so the knob turns with it too
  os.addEventListener("change", show);
  control.addEventListener("click", () => {
    const theme = inForce() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("nevrland-theme", theme);
    } catch {
      /* private mode or storage refused: the choice holds for this page */
    }
    show();
  });
}
