/* The image studio's page (`image-studio.html`): one story's images, one
   at a time at the size of the window, and what asks for more — its
   entry, with every listener it registers.

   What it draws it reads again every few seconds, one chain of reads at a
   time: the images are painted in the background, asked for here or by a
   terminal. Only what changed is drawn again, so an open prompt, an open
   list and a field half typed stay as they are. */

import { api, login, whenLost, whenReached, whenUnauthorized } from "./api/index.js";
import {
  askConfirm,
  footnote,
  guard,
  putDown,
  report,
  topmost,
  wireDialogs,
} from "./kit/browser.js";
import { $, $$, element, encodeFile, pickFiles, span, watchTextareas } from "./kit/dom.js";
import { label } from "./kit/format.js";
import { offline, reached, tell, told } from "./kit/status.js";
import { wireTheme } from "./kit/theme.js";
import { toast } from "./kit/toast.js";
import { showSignOut, signIn } from "./screens/login.js";
import { drawStudioSettings } from "./screens/studio_settings.js";

const _BEAT_MS = 3_000;
const _STORY_KEY = "nevrland-studio-story";
// `nevrland.integrations.MAX_REFERENCES`, copied; the weight is this
// page's own, under what one request body may hold.
const _MAX_PICTURES = 14;
const _MAX_BYTES = 80_000_000;
// The backend's sentences, copied: `app.studio`'s refusal of too many
// pictures (`story.images.services.create_job`) and of a busy image
// (`app.image_queue`), which a button says before it is asked.
const _TOO_MANY = `At most ${_MAX_PICTURES} pictures go with a prompt.`;
const _BUSY = "A new version of this image is being made already.";
// The page's own sentences, as `commands.js` and `play/shell.js` say them.
const _PAINTED = "Image ready.";
const _NO_STORY = "No story yet — send a message first.";
const _GONE = "nevrland is down";
const _NO_IMAGES = "No images of this story yet.";
const _TOO_HEAVY = "At most 80 MB of pictures go with a prompt.";

// The buttons that ask something of the story.
const _ASKING =
  "[data-scene], [data-custom], [data-edit], [data-regenerate], [data-paint], " +
  "[data-delete-iteration], [data-delete-image]";

const root = $(".nvl-studio");
const picker = $("[data-story]");
const preview = $("[data-preview]");
const under = $("[data-under]");
const promptText = $("[data-prompt-text]");
const editForm = $("[data-edit-form]");
const editField = $("textarea", editForm);
const queuePanel = $("[data-queue-panel]");
const settings = $('dialog[data-dialog="studio-settings"]');
const custom = $('dialog[data-dialog="custom"]');
const icon = $('link[rel="icon"]');
const live = icon.href;

let lastStory = null; // the story a launch resumes
let stories = [];
let queue = null; // null until read
let story = null; // the one shown
let images = null; // its images, newest first; null until read
let shown = null; // `{image, iteration}`, the version on screen, by its ids
let place = 0; // where its image stood, for when it goes
let seen = 0; // the newest version's id this page has taken in
let isLost = false;
let fault = ""; // the sentence of a read that failed, while it may stand
// the jobs seen waiting or running: each says once how it ended
const pending = new Set();

// ---------- reading ----------

let chain = Promise.resolve();

/* Read again, after whatever is being read now. */
function refresh() {
  chain = chain.then(read).then(recovered, failed);
  return chain;
}

async function beat() {
  if (!document.hidden) await refresh();
  setTimeout(beat, _BEAT_MS);
}

async function read() {
  const [held, listed] = await Promise.all([api.settings.get(), api.stories.list()]);
  lastStory = held.last_story;
  stories = listed;
  drawStories();
  follow();
  queue = await api.studio.queue.get();
  announce();
  const id = story;
  if (id !== null) {
    const found = await api.stories.images.list(id);
    if (id === story) take(found);
  }
  draw();
}

// A server that is gone is the page's offline state, drawn by `whenLost`.
function failed(e) {
  if (isLost) return;
  console.error(e);
  fault = String(e?.message ?? e);
  tell(fault, "nvl-error");
}

// A read that went well takes the last one's failure down.
function recovered() {
  if (fault && told() === fault) tell("");
  fault = "";
}

/* The images as just read: on to the newest version where one arrived —
   held back while an edit is being typed, which is about the one on screen
   — else the reader's place, what went giving way to its neighbour. */
function take(found) {
  images = found;
  const newest = newestVersion();
  if (newest && newest.iteration > seen && editForm.hidden) {
    shown = newest;
    seen = newest.iteration;
    return;
  }
  const kept = images.find((image) => image.id === shown?.image);
  if (kept?.iterations.some((each) => each.id === shown.iteration)) return;
  const image = kept ?? images[Math.min(place, images.length - 1)];
  shown = image ? { image: image.id, iteration: image.iterations.at(-1).id } : null;
}

function newestVersion() {
  let newest = null;
  for (const image of images ?? []) {
    for (const { id } of image.iterations) {
      if (id > (newest?.iteration ?? 0)) newest = { image: image.id, iteration: id };
    }
  }
  return newest;
}

/* The toasts: a job this page saw waiting or running says how it ended. */
function announce() {
  for (const job of [queue.running, ...queue.waiting]) if (job) pending.add(job.id);
  for (const job of queue.finished) {
    if (!pending.delete(job.id)) continue;
    if (job.status === "done") toast(_PAINTED);
    else toast(job.error, "error");
  }
}

// ---------- the story ----------

/* The list, drawn again only where it changed — a redraw would close it
   under the reader. The first draw takes the choice this browser kept; a
   story that is gone falls back to the latest opened. */
function drawStories() {
  const rows = stories.map((each) => [String(each.id), label(each.label) || "(untitled)"]);
  const drawn = JSON.stringify(rows);
  if (picker.dataset.drawn === drawn) return;
  const wanted = picker.dataset.drawn === undefined ? kept() : picker.value;
  picker.replaceChildren(
    new Option("Latest opened", ""),
    ...rows.map(([value, name]) => new Option(name, value)),
  );
  picker.value = wanted;
  if (picker.selectedIndex < 0) {
    picker.value = "";
    keep("");
  }
  picker.dataset.drawn = drawn;
}

function kept() {
  try {
    return localStorage.getItem(_STORY_KEY) ?? "";
  } catch {
    return "";
  }
}

function keep(value) {
  try {
    localStorage.setItem(_STORY_KEY, value);
  } catch {
    /* private mode or storage refused: the choice holds for this page */
  }
}

/* The page turned to the story chosen, where it is another one. */
function follow() {
  const wanted = Number(picker.value) || lastStory;
  const found = stories.some((each) => each.id === wanted) ? wanted : null;
  if (found === story) return;
  story = found;
  images = null;
  shown = null;
  place = 0;
  seen = 0;
  // drawn now: the last story's buttons must not outlive its images
  draw();
}

// ---------- drawing ----------

/** The version on screen: its image, its iteration and where both stand;
    null with none. */
function current() {
  const at = images?.findIndex((image) => image.id === shown?.image) ?? -1;
  if (at < 0) return null;
  const image = images[at];
  const version = image.iterations.findIndex((each) => each.id === shown.iteration);
  return { at, image, version, iteration: image.iterations[version] };
}

/* A text written only where it changed: a live region says it once. */
function write(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

function draw() {
  const now = current();
  if (now) place = now.at;
  const source = now ? api.stories.images.iterations.url(story, now.image.id, now.iteration.id) : "";
  if ((preview.getAttribute("src") ?? "") !== source) {
    if (source) preview.src = source;
    else preview.removeAttribute("src");
  }
  preview.hidden = !now;

  // nothing is called absent before it has been read
  const isRead = picker.dataset.drawn !== undefined && (story === null || images !== null);
  const absent = now || !isRead ? "" : story === null ? _NO_STORY : _NO_IMAGES;
  const empty = $("[data-empty]");
  write(empty, absent);
  empty.hidden = !absent;

  const running = queue?.running?.story_id === story ? queue.running : null;
  const stage = $("[data-stage]");
  write(stage, running?.stage ?? "");

  // the arrows: gone where there is nowhere to go, off at an end
  const count = images?.length ?? 0;
  const versions = now?.image.iterations.length ?? 0;
  arrow("[data-newer]", count > 1 && now, now?.at === 0);
  arrow("[data-older]", count > 1 && now, now?.at === count - 1);
  arrow("[data-next-version]", versions > 1, now?.version === versions - 1);
  arrow("[data-last-version]", versions > 1, now?.version === 0);

  under.hidden = !now;
  if (now) {
    const where = `Image ${now.at + 1} of ${count} · version ${now.version + 1} of ${versions}`;
    write($("[data-count]"), where);
    preview.alt = where;
    const { prompt, instruction } = now.iteration;
    write(promptText, instruction ? `Instruction: ${instruction}\n\n${prompt}` : prompt);
    const isBusy = running?.image_id === now.image.id;
    for (const button of $$("[data-edit], [data-regenerate], [data-paint]")) {
      button.setAttribute("aria-disabled", String(isBusy));
      button.title = isBusy ? _BUSY : "";
    }
    // the edit is about the version it was opened over
    if (!editForm.hidden && editForm.dataset.over !== over(now)) closeEdit();
  } else {
    closeEdit();
  }

  // a door onto a nevrland that is gone, or onto no story, is shut
  for (const button of $$(_ASKING)) button.disabled = isLost || story === null;
  write($("[data-painting]"), isLost ? "" : (queue?.badge ?? ""));
  drawQueue();
}

function arrow(selector, isShown, isAtEnd) {
  const button = $(selector);
  button.hidden = !isShown;
  button.setAttribute("aria-disabled", String(Boolean(isAtEnd)));
}

/* The images being made, of every story: the running one, the waiting ones
   in order, the last ones finished. */
function drawQueue() {
  if (queuePanel.hidden || !queue) return;
  const jobs = [queue.running, ...queue.waiting, ...queue.finished].filter(Boolean);
  const drawn = JSON.stringify([jobs, queue.text]);
  if (queuePanel.dataset.drawn === drawn) return;
  queuePanel.dataset.drawn = drawn;
  queuePanel.replaceChildren(
    span("nvl-label", "queue"),
    // with nothing in it the report's own sentence says so
    ...(jobs.length ? jobs.map(jobRow) : [element("p", "nvl-note", queue.text)]),
  );
}

function jobRow(job) {
  const line = element("div", "nvl-studio__job");
  // an untitled story is named as the report names it (`app.studio.schemas`)
  const name = `${job.story_title || `Story ${job.story_id}`} · ${job.source}`;
  const status = { done: "done", failed: `failed. ${job.error}` }[job.status] ?? job.stage;
  const said = [status, job.notice].filter(Boolean).join(" · ");
  const failure = job.status === "failed" ? " nvl-studio__state--failed" : "";
  line.append(span("", name), span(`nvl-studio__state${failure}`, said));
  return line;
}

// ---------- moving ----------

function show(image, iteration) {
  shown = { image: image.id, iteration: iteration.id };
  // gone elsewhere by hand: what is already there does not pull the reader back
  seen = newestVersion()?.iteration ?? seen;
  closeEdit();
  draw();
}

/** To the image `by` places older. */
function move(by) {
  const now = current();
  const image = now && images[now.at + by];
  if (image) show(image, image.iterations.at(-1));
}

/** To the version of this image `by` places newer. */
function turn(by) {
  const now = current();
  const iteration = now?.image.iterations[now.version + by];
  if (iteration) show(now.image, iteration);
}

// ---------- asking ----------

/* An image asked for: queued, or refused on a warning. Answers whether it
   was queued. */
async function paint(id, fields) {
  const answer = await api.stories.imageJobs.create(id, fields);
  if (answer.refused) {
    toast(answer.notice, "warning");
    return false;
  }
  pending.add(answer.value.id);
  toast(answer.notice);
  refresh();
  return true;
}

const isOff = (button) => button.getAttribute("aria-disabled") === "true";
const over = (now) => `${story}/${now.image.id}/${now.iteration.id}`;

function openEdit() {
  const now = current();
  // words typed over another version are not carried to this one
  if (editForm.dataset.over !== over(now)) editField.value = "";
  editForm.dataset.over = over(now);
  editForm.hidden = false;
  $("[data-edit]").setAttribute("aria-expanded", "true");
  editField.focus();
}

function closeEdit() {
  editForm.hidden = true;
  $("[data-edit]").setAttribute("aria-expanded", "false");
}

/* Either delete, asked first, of the version the question was about —
   whatever is on screen by the time it is answered. */
async function drop(title, body, remove) {
  const choice = await askConfirm({ title, body, action: "Delete" });
  if (choice !== "confirm") return;
  const answer = await remove();
  if (answer.refused) toast(answer.notice, "warning");
  else tell(answer.notice);
  await refresh();
}

function deleteIteration() {
  const now = current();
  const [id, image, version] = [story, now.image.id, now.iteration.id];
  const body =
    now.image.iterations.length > 1
      ? `Version ${now.version + 1} of this image is removed.`
      : "This is the image's only version, so the image goes with it.";
  return drop("Delete this version?", body, () =>
    api.stories.images.iterations.delete(id, image, version),
  );
}

function deleteImage() {
  const now = current();
  const [id, image] = [story, now.image.id];
  return drop("Delete this image?", "The image and every version of it are removed.", () =>
    api.stories.images.delete(id, image),
  );
}

// ---------- the custom image ----------

let pictures = []; // `{file, url}`, sent with the prompt
let customStory = null; // the story the dialog was opened over

function openCustom() {
  customStory = story;
  custom.showModal();
}

/* Pictures added up to what one prompt takes, the rest said. */
function addPictures(files) {
  for (const file of files) {
    if (pictures.length >= _MAX_PICTURES) return report(_TOO_MANY);
    const weight = pictures.reduce((sum, each) => sum + each.file.size, file.size);
    if (weight > _MAX_BYTES) return report(_TOO_HEAVY);
    pictures.push({ file, url: URL.createObjectURL(file) });
    drawPictures();
  }
}

function drawPictures() {
  $("[data-pictures]", custom).replaceChildren(
    ...pictures.map((picture, at) => {
      const tile = element("span", "nvl-thumb");
      const image = element("img");
      image.alt = picture.file.name;
      image.src = picture.url;
      const remove = element("button", "nvl-thumb__drop", "×");
      remove.type = "button";
      remove.setAttribute("aria-label", `Remove ${picture.file.name}`);
      remove.onclick = () => {
        URL.revokeObjectURL(picture.url);
        pictures = pictures.filter((each) => each !== picture);
        footnote(custom, "");
        drawPictures();
        const left = $$("[data-pictures] button", custom);
        (left[at] ?? $("[data-add]", custom)).focus();
      };
      tile.append(image, remove);
      return tile;
    }),
  );
}

async function addReferences() {
  for (const { id } of await api.studio.references.list()) {
    const name = `reference-${id}.png`;
    if (pictures.some((each) => each.file.name === name)) continue;
    const bytes = await api.studio.references.get(id);
    if (bytes.refused) return report(bytes.notice);
    addPictures([new File([bytes], name, { type: "image/png" })]);
    if (pictures.length >= _MAX_PICTURES) return;
  }
}

/* A refusal is said in the dialog, which keeps what it holds. */
async function paintCustom() {
  const button = $("[data-generate]", custom);
  const field = $("textarea", custom);
  if (button.disabled) return;
  button.disabled = true;
  try {
    const files = await Promise.all(pictures.map((each) => encodeFile(each.file)));
    const answer = await api.stories.imageJobs.create(customStory, {
      source: "custom",
      prompt: field.value,
      files,
    });
    if (answer.refused) return report(answer.notice);
    pending.add(answer.value.id);
    for (const { url } of pictures) URL.revokeObjectURL(url);
    pictures = [];
    drawPictures();
    field.value = "";
    custom.close();
    toast(answer.notice);
    refresh();
  } finally {
    button.disabled = false;
  }
}

// ---------- the page ----------

/* nevrland gone, or back: said as the main page says it
   (`play/shell.disconnected`). */
function connected(isBack) {
  if (isBack !== isLost) {
    if (isBack) reached();
    return;
  }
  isLost = !isBack;
  root.classList.toggle("is-offline", isLost);
  icon.href = (isLost && icon.dataset.offline) || live;
  for (const button of $$("[data-settings], [data-queue]")) button.disabled = isLost;
  if (isLost) {
    // a nevrland started again numbers its jobs from the first one
    pending.clear();
    tell(_GONE, "nvl-error");
    offline(true);
  } else {
    if (told() === _GONE) tell("");
    reached();
    offline(false);
  }
  draw();
}

function toggleQueue(isOpen = queuePanel.hidden) {
  queuePanel.hidden = !isOpen;
  $("[data-queue]").setAttribute("aria-expanded", String(isOpen));
  drawQueue();
}

// The arrow keys: older and newer to the sides, versions up and down.
const _KEYS = {
  ArrowRight: () => move(1),
  ArrowLeft: () => move(-1),
  ArrowUp: () => turn(1),
  ArrowDown: () => turn(-1),
};

function onKey(event) {
  const dialog = topmost();
  if (event.key === "Escape") {
    if (dialog) {
      event.preventDefault();
      if (!dialog.hasAttribute("data-fixed")) putDown(dialog);
    } else if (!queuePanel.hidden) {
      toggleQueue(false);
      $("[data-queue]").focus();
    }
    return;
  }
  if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
  // a field's keys are its own, and so are a scrolling text's
  if (dialog || event.target.closest("input, textarea, select, [data-scrolls]")) return;
  if (!_KEYS[event.key] || !current()) return;
  event.preventDefault();
  _KEYS[event.key]();
}

// What each button of the page does, by its `data-` attribute.
const _CLICKS = {
  "[data-newer]": () => move(-1),
  "[data-older]": () => move(1),
  "[data-next-version]": () => turn(1),
  "[data-last-version]": () => turn(-1),
  "[data-scene]": () => paint(story, { source: "scene" }),
  "[data-custom]": openCustom,
  "[data-queue]": () => {
    toggleQueue();
    refresh();
  },
  "[data-settings]": async () => {
    await drawStudioSettings($("[data-studio-settings]"));
    footnote(settings, "");
    settings.showModal();
  },
  "[data-prompt]": () => {
    promptText.hidden = !promptText.hidden;
    const button = $("[data-prompt]");
    button.setAttribute("aria-expanded", String(!promptText.hidden));
    button.textContent = promptText.hidden ? "Show prompt" : "Hide prompt";
  },
  "[data-edit]": (button) => {
    if (isOff(button)) return;
    if (editForm.hidden) openEdit();
    else closeEdit();
  },
  "[data-regenerate]": (button) => {
    if (!isOff(button)) return paint(story, { source: "regenerate", image_id: shown.image });
  },
  "[data-delete-iteration]": deleteIteration,
  "[data-delete-image]": deleteImage,
  "[data-add]": async () => addPictures(await pickFiles("image/*")),
  "[data-add-references]": addReferences,
  "[data-generate]": paintCustom,
};

function start() {
  whenUnauthorized(signIn);
  whenReached(() => connected(true));
  whenLost(() => connected(false));
  wireTheme();
  watchTextareas();
  wireDialogs();
  for (const [selector, action] of Object.entries(_CLICKS)) {
    const button = $(selector);
    const run = guard(action);
    button.addEventListener("click", () => run(button));
  }
  picker.addEventListener("change", () => {
    keep(picker.value);
    follow();
    refresh();
  });
  editForm.addEventListener(
    "submit",
    guard(async (event) => {
      event.preventDefault();
      if (isOff($("[data-paint]"))) return;
      const fields = {
        source: "edit",
        prompt: editField.value,
        image_id: shown.image,
        iteration_id: shown.iteration,
      };
      if (!(await paint(story, fields))) return;
      editField.value = "";
      closeEdit();
      $("[data-edit]").focus();
    }),
  );
  // ctrl+enter sends either prompt; Esc closes the edit
  for (const [field, send] of [
    [editField, () => editForm.requestSubmit()],
    [$("textarea", custom), guard(paintCustom)],
  ]) {
    field.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      send();
    });
  }
  editField.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    closeEdit();
    $("[data-edit]").focus();
  });
  document.addEventListener("keydown", onKey);
  document.addEventListener("visibilitychange", () => document.hidden || refresh());
  // a file let go anywhere would have the browser open it in this tab
  for (const type of ["dragover", "drop"]) {
    document.addEventListener(type, (event) => {
      if (event.dataTransfer?.types.includes("Files")) event.preventDefault();
    });
  }
}

async function boot() {
  try {
    const signing = await login.get();
    showSignOut(signing.required);
    const signingIn = signing.required && !signing.signed_in ? signIn() : null;
    delete document.documentElement.dataset.booting;
    await signingIn;
  } catch {
    delete document.documentElement.dataset.booting;
  }
  beat();
}

start();
boot();
