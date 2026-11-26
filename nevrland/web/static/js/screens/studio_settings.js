/* The image studio's settings: one form, drawn into the studio's own
   window (`studio.js`) and into the settings slip (`settings.js`), in the
   slip's lines. Each control writes itself and nothing else is drawn
   again, so a field half typed survives a write beside it; the reference
   photos alone are read back and redrawn. */

import { api } from "../api/index.js";
import {
  editable,
  editableLeader,
  footnote,
  guard,
  ladder,
  leader,
  report,
  toggle,
} from "../kit/browser.js";
import { $$, actionButton, element, encodeFile, pickFiles, span } from "../kit/dom.js";

const _COUNT = /^\d*$/;

// The three texts added to a prompt, and the two switches, each with its
// name on the form.
const _TEXTS = [
  ["art_style", "art style"],
  ["positive", "positive"],
  ["negative", "negative"],
];
const _SWITCHES = [
  ["with_last_image", "last image", "the story's newest image rides with a scene"],
  ["with_avatars", "avatars", "the portraits of a scene's characters ride along"],
];

export async function drawStudioSettings(box) {
  let [held, references] = await Promise.all([api.studio.get(), api.studio.references.list()]);

  const said = (answer) => footnote(box.closest("dialog"), answer.notice);

  /* One write, answered in the foot of whichever window the form stands
     in. A refusal is the caller's to say: a field's is the field's own
     (`browser.editable`). */
  const save = async (fields) => {
    const answer = await api.studio.update(fields);
    if (!answer.refused) {
      held = answer.value;
      said(answer);
    }
    return answer;
  };

  /* A value among those the backend lists, or on / off: the word pressed
     is marked where it stands, the focus staying on it. */
  const write = async (control, fields, word) => {
    const answer = await save(fields);
    if (answer.refused) return report(answer.notice);
    for (const button of $$("button", control)) {
      button.setAttribute("aria-checked", String(button.textContent === word));
    }
  };
  const named = (control, label, role) => {
    control.setAttribute("role", role);
    control.setAttribute("aria-label", label);
    return leader(label, control);
  };
  const choice = (name, label, values) => {
    const control = ladder(values, held[name], (value) => write(control, { [name]: value }, value));
    return named(control, label, "radiogroup");
  };
  const onOff = ([name, label, about]) => {
    const control = toggle(held[name], (word) => write(control, { [name]: word === "on" }, word));
    const line = element("div", "nvl-v nvl-v--xs");
    line.append(named(control, label, "group"), element("p", "nvl-note", about));
    return line;
  };

  // emptied, the URL is the default again, which the answer spells out
  const url = editable("nvl-field nvl-field--mono", {
    text: held.url,
    line: true,
    save: async (typed) => {
      const answer = await save({ url: typed });
      if (!answer.refused) url._settle(held.url);
      return answer;
    },
  });

  /* The key goes in and never comes back, so its field is saved by its
     button (or Enter) alone: an empty save forgets the saved one, which
     a field merely left must never do. */
  const key = element("input", "nvl-field nvl-field--mono");
  key.type = "password";
  key.placeholder = "optional";
  key.autocomplete = "new-password";
  const source = span("", held.key_source || "none");
  const saveKey = guard(async () => {
    const answer = await save({ api_key: key.value });
    if (answer.refused) return report(answer.notice);
    key.value = "";
    source.textContent = held.key_source || "none";
  });
  key.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    saveKey();
  });
  const keyed = element("div", "nvl-v nvl-v--xs");
  keyed.append(
    labelled("API key", key),
    leader("key from", source),
    actionButton("Save key", { onclick: saveKey }),
    element("p", "nvl-note", "saved empty, the saved key is forgotten"),
  );

  const count = editableLeader(
    "scene messages",
    String(held.scene_messages),
    async (typed, field) => {
      const answer = await save({ scene_messages: Number(typed.trim() || "0") });
      if (!answer.refused) field._settle(String(held.scene_messages));
      return answer;
    },
    _COUNT,
  );

  const texts = _TEXTS.map(([name, label]) => {
    const field = editable("nvl-field", { text: held[name], save: (typed) => save({ [name]: typed }) });
    field.rows = 3;
    return labelled(label, field);
  });

  // ---------- the reference photos ----------

  const strip = element("div", "nvl-studio__refs");
  const drawReferences = () =>
    strip.replaceChildren(
      ...references.map((reference, at) => {
        const tile = element("span", "nvl-thumb");
        const picture = element("img");
        picture.alt = `reference photo ${at + 1}`;
        picture.src = api.studio.references.url(reference.id);
        const drop = element("button", "nvl-thumb__drop", "×");
        drop.type = "button";
        drop.setAttribute("aria-label", `Remove reference photo ${at + 1}`);
        drop.onclick = guard(async () => {
          const answer = await api.studio.references.delete(reference.id);
          if (answer.refused) report(answer.notice);
          else said(answer);
          await readReferences();
          // the focus went with the tile: on to the one in its place
          ($$("button", strip)[at] ?? add).focus();
        });
        tile.append(picture, drop);
        return tile;
      }),
    );
  const readReferences = async () => {
    references = await api.studio.references.list();
    drawReferences();
  };
  const add = actionButton("Add photos", {
    onclick: guard(async () => {
      for (const file of await pickFiles("image/*")) {
        const answer = await api.studio.references.create({ file: await encodeFile(file) });
        if (answer.refused) {
          report(answer.notice);
          break;
        }
        said(answer);
      }
      await readReferences();
    }),
  });
  drawReferences();
  const photos = element("div", "nvl-v nvl-v--sm");
  photos.append(span("nvl-label", "reference photos"), strip, add);

  box.classList.add("nvl-studio__form", "nvl-v", "nvl-v--md");
  box.replaceChildren(
    labelled("API base URL", url),
    keyed,
    choice("resolution", "resolution", held.resolutions),
    choice("aspect_ratio", "aspect ratio", held.aspect_ratios),
    count,
    ...texts,
    ..._SWITCHES.map(onOff),
    photos,
    leader("image model", held.image_model),
    leader("prompt model", held.prompt_model),
  );
}

/** A field under its name, the name its label. */
function labelled(name, field) {
  const line = element("label", "nvl-field-stack");
  line.append(span("nvl-label", name), field);
  return line;
}
