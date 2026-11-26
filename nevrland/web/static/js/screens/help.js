/* The help docket: the language, the keys that go with it, and what
   the transcript answers to.

   What a reader needs written down is what they cannot see on the page:
   the words a line may open or close with, the verbs that have a key
   (ctrl+y here alone, the hints under the box having no room for it),
   and the double click that opens a message — no button says so. Everything else IS on the page — a row in the contents, a
   button on its panel, a hint under the box — which is what the footer
   says.

   Every token, argument shape and group name is read from `language.js`,
   the language's one home on this side. What each row MEANS is written
   here, lowercase: a sheet has room for a caption, not for the table's
   full sentence. */

import { popups, wiring } from "../kit/browser.js";
import { $, element, span } from "../kit/dom.js";
import { opens, prose, rows as syntaxRows } from "../play/language.js";

/* The keys the PAGE answers to. They belong beside the language they
   are used on, which is why they are grouped by the language's own
   halves and not listed apart. */
/* What the two halves of the language are called on the sheet. The
   medium's own headings: where a word is drawn, and under what, is the
   page's business. */
const _GROUPS = { playing: "Playing", inline: "Inside a prompt" };

const _KEYS = {
  playing: [
    [["ctrl", "r"], "re-run the last prompt"],
    [["ctrl", "u"], "take back the last exchange"],
    [["ctrl", "y"], "put back what the last undo or re-run took"],
  ],
};

/* What the transcript answers to, in a section of its own after the
   language: the page's gestures, not a word typed. */
const _TRANSCRIPT = [["double-click", "edit a message in place"]];

/* What each row of the language means, by its token. */
const _MEANS = {
  "/me": "send the message as a character",
  "/you": "ask the model to play a character",
  "/ooc": "talk to the model out of character",
  "/roll": "roll real dice (1d20+5) — the model narrates exactly what fell",
  "/chapter": "start a new chapter at the end of the story",
  "… /ooc": "an aside out of character",
  "… /cue": "steer just the next reply — not kept in context afterwards",
};

export function openHelp() {
  const popup = popups.get("/help");
  const body = $("[data-help-body]", popup);
  const scroller = $(".nvl-docket__body", popup);
  wiring(popup);

  const blocks = [];
  let group = null;
  let grid = null;
  // The story's own language and nothing else: a command is a row in the
  // contents and a button on the panel it belongs to, and a sheet that
  // repeats the menu is a sheet nobody reads.
  for (const row of syntaxRows()) {
    const half = opens(row.token) ? "playing" : "inline";
    if (half !== group) {
      group = half;
      if (blocks.length) blocks.push(element("div", "nvl-rule--double"));
      const block = element("div", "nvl-v nvl-v--md");
      block.append(span("nvl-label", _GROUPS[half]));
      // The row that is not a word: what typing anything else does.
      if (half === "playing") {
        block.append(element("p", "nvl-prose nvl-prose--lead", prose()));
      }
      grid = element("div", "nvl-keys-grid");
      for (const [chord, meaning] of _KEYS[half] ?? []) {
        grid.append(keys(...chord.map((key) => span("nvl-key", key))), span("nvl-keys__meaning", meaning));
      }
      block.append(grid);
      blocks.push(block);
    }
    const label = keys(span("nvl-key", row.token));
    if (row.args) label.append(span("nvl-keys__plus", row.args));
    grid.append(label, span("nvl-keys__meaning", _MEANS[row.token] ?? ""));
  }

  const gestures = element("div", "nvl-keys-grid");
  for (const [gesture, meaning] of _TRANSCRIPT) {
    gestures.append(keys(span("nvl-key", gesture)), span("nvl-keys__meaning", meaning));
  }
  const transcript = element("div", "nvl-v nvl-v--md");
  transcript.append(span("nvl-label", "Transcript"), gestures);
  blocks.push(element("div", "nvl-rule--double"), transcript);

  body.replaceChildren(...blocks);
  /* `showModal` focuses the first focusable descendant unless something
     claims it with `autofocus`. The sheet is what the reader came for,
     so the slip's body takes the focus and the keys scroll it. */
  if (!popup.open) popup.showModal();
  scroller.focus();
}

function keys(...parts) {
  /* One chord, or one typed token: the same box either way, joined by
     the same `+`. */
  const box = element("span", "nvl-keys");
  parts.forEach((part, i) => {
    if (i) box.append(span("nvl-keys__plus", "+"));
    box.append(part);
  });
  return box;
}
