/* What happened away from where the reader is looking — an image asked
   for, painted or refused — said on a card at the page's corner, the cards
   stacked, each going by itself. A leaf, so any page can say one.

   The cards stand over a modal dialog and are pressed there: their region
   is a popover, for the top layer, and it stands INSIDE the dialog on top,
   since a modal dialog makes everything outside it inert. */

import { element } from "./dom.js";

const _SHOWN_MS = 6_000;
const _LASTING_MS = 30_000;

// In the page before its first card: a live region announces what is added
// to it, not what it arrives holding.
const region = element("div", "nvl-toasts");
region.setAttribute("role", "status");
region.setAttribute("aria-atomic", "false"); // the new card alone is read
region.popover = "manual";
// Enter on a card's button is that button's alone: a dialog takes the key
// for its own action (`browser.ask`), a delete among them.
region.addEventListener("keydown", (event) => {
  if (event.key === "Enter") event.stopPropagation();
});

// The modal dialogs open, the one on top last.
const modals = [];
// a dialog drawn again under the cards takes them out with its old content
const redrawn = new MutationObserver(raise);

new MutationObserver((records) => {
  const dialogs = records.map(({ target }) => target).filter((node) => node.localName === "dialog");
  for (const dialog of dialogs) {
    const at = modals.indexOf(dialog);
    if (at >= 0) modals.splice(at, 1);
    if (dialog.matches(":modal")) modals.push(dialog);
  }
  if (dialogs.length) raise();
}).observe(document.body, { subtree: true, attributeFilter: ["open"] });

raise();

/** Say `text` on a card of its own; `kind` "error" reads as one and
    "warning" as a refusal — either stands longer and can be closed. */
export function toast(text, kind = "") {
  raise();
  const card = element("div", kind ? `nvl-toast nvl-toast--${kind}` : "nvl-toast");
  card.append(element("span", "", text));
  if (kind) {
    const close = element("button", "nvl-toast__close", "×");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    close.onclick = () => card.remove();
    card.append(close);
  }
  region.append(card);
  setTimeout(() => card.remove(), kind ? _LASTING_MS : _SHOWN_MS);
}

/* The region where it can be read and pressed. A move takes it out of the
   top layer, so showing it again also puts it above the newest dialog. */
function raise() {
  const home = modals.at(-1) ?? document.body;
  if (region.parentNode !== home) {
    home.append(region);
    redrawn.disconnect();
    if (home !== document.body) redrawn.observe(home, { childList: true });
  }
  // a browser without popovers keeps the cards in the page's corner
  if (region.showPopover && !region.matches(":popover-open")) region.showPopover();
}
