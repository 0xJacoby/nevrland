/* What happened away from where the reader is looking — an image asked
   for, painted or refused — said on a card at the page's corner, the cards
   stacked, each going by itself. A leaf, so any page can say one. */

import { element } from "./dom.js";

const _SHOWN_MS = 6_000;
const _ERROR_MS = 30_000;

// In the page before its first card: a live region announces what is added
// to it, not what it arrives holding.
const region = element("div", "nvl-toasts");
region.setAttribute("role", "status");
region.setAttribute("aria-atomic", "false"); // the new card alone is read
document.body.append(region);

/** Say `text` on a card of its own; `kind` "error" reads as one, stands
    longer and can be closed. */
export function toast(text, kind = "") {
  const isError = kind === "error";
  const card = element("div", isError ? "nvl-toast nvl-toast--error" : "nvl-toast");
  card.append(element("span", "", text));
  if (isError) {
    const close = element("button", "nvl-toast__close", "\u00d7");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    close.onclick = () => card.remove();
    card.append(close);
  }
  region.append(card);
  setTimeout(() => card.remove(), isError ? _ERROR_MS : _SHOWN_MS);
}
