# nevrland web — the token contract

Every colour and every typeface the interface uses is a custom property on
`:root` in `app.css`, and so is every size in the scale below. What this page
does not list — title cuts, the tabs, tracking, one-off lengths — is the
design's own, hard-coded on purpose, and no theme's business.

**A theme is a list of token overrides and nothing else.** Put them in
`web/custom.css` in nevrland's home folder, which loads last and wins. Override
`--nvl-paper` and the page, every panel, every docket, every dialog and every
field change together — there is no second place where paper is defined.

Names are a contract. Nothing here is ever renamed; a rename is a breaking
change for anybody's `custom.css`. The contract is the tokens on this page
plus the hooks under **State you can style** — every other class and
attribute in the markup is internal and may change in any release, so a
stylesheet that reaches past the contract accepts the breakage itself.

## Ground

| Token | Used by |
|---|---|
| `--nvl-desk` | the surface the page lies on |
| `--nvl-spine-bg` | the app's vertical left rail |
| `--nvl-paper` | the page, panels, dockets, dialogs, filters |
| `--nvl-well` | the inside of an editable field |
| `--nvl-edit-bg` | that field's ground while the caret is in it |
| `--nvl-band` | panel footers, the composer, index rails |

## Ink

| Token | Used by |
|---|---|
| `--nvl-ink` | titles, the primary button, hard rules |
| `--nvl-body` | running prose, list rows |
| `--nvl-muted` | labels, secondary text |
| `--nvl-faint` | read-only values, hints, absent values, a line's words with the model (`.nvl-ooc`) |

## Rules

| Token | Used by |
|---|---|
| `--nvl-line` | panel edges, button borders, hard rules |
| `--nvl-line-soft` | rules inside paper |
| `--nvl-hair` | every rule width — there is only one |
| `--nvl-mark` | the selection rule on a row, the active tab |
| `--nvl-rule-w` | the accent rule of a panel title |

## Accent and status

| Token | Used by |
|---|---|
| `--nvl-accent` | title rules, selection marks, the caret |
| `--nvl-accent-ink` | accent used as text: links, rubrics, tokens, a chapter's number and its big initial |
| `--nvl-accent-tint` | the ground of a selected row |
| `--nvl-ok` | answering, resident, loaded |
| `--nvl-danger` | delete, stop, refusals and failures — nothing else |
| `--nvl-danger-tint` | the ground of a window's foot holding an error |
| `--nvl-danger-flash` | the one flash of that ground as the error arrives |
| `--nvl-transcribe` | the dictation level's bars while speech is being transcribed |
| `--nvl-chat-story` | the rule on the story's side in the chat layout |
| `--nvl-chat-you` | the rule on the reader's side in the chat layout |

The tab icon is the one accent a stylesheet cannot reach: a favicon is
markup, so `index.html` carries the square as a hard-coded copy of the
accent (and a grey one for a stopped nevrland). Retheming the accent leaves
it as it is, and the tab keeps its mark.

## The request's bands

The context panel draws the request in bands, each part where it comes
from: a hue for each kind of text sent besides the story's own lines, and
the summary in a grey fold.

| Token | Used by |
|---|---|
| `--nvl-system-bg` / `--nvl-system-line` / `--nvl-system-ink` | the system message's band: its ground, its dotted edges, its gutter word and rubrics |
| `--nvl-card-bg` / `--nvl-card-line` / `--nvl-card-ink` | a character card's band |
| `--nvl-inject-bg` / `--nvl-inject-line` / `--nvl-inject-ink` | an injection's band: a text sent besides the story |
| `--nvl-pinned-bg` / `--nvl-pinned-line` / `--nvl-pinned-ink` | the band of the pinned messages one header heads |
| `--nvl-summary-bg` | the ground of the summary's fold |

## Typefaces of your own

Put a `.woff2` (or `.woff`, `.ttf`, `.otf`) in `web/fonts/` beside your
`custom.css` in nevrland's home folder, and ask for it under `/web-fonts/`:

```css
@font-face {
  font-family: 'Mine';
  src: url('/web-fonts/Mine.woff2') format('woff2');
  font-display: swap;
}
:root { --nvl-font-prose: 'Mine', Georgia, serif; }
```

The prefix is its own so a file of yours can never shadow one of nevrland's.
Three families carry the page — see below — and each is a token, so one
line re-voices everything set in it.

## Prose marks

What the MODEL writes into a reply, as against what the page draws.

| Token | Used by |
|---|---|
| `--nvl-em` | `*emphasis*` — italic; `inherit`, so no colour of its own |
| `--nvl-strong` | `**weight**` — likewise `inherit` |
| `--nvl-strong-weight` | how heavy that is; `600` is a real cut of the prose face |

The marks are the TEXT, only italic or heavy. They take no accent: a
stage direction is the commonest thing in a roleplay reply, and
colouring every one of them would leave the page shouting — the accent
belongs to what the PAGE says, its links, labels and rubrics.

Inheriting is also what keeps a spoken line whole: emphasis inside a
quote takes the spoken colour, because it is still someone talking. Set
one of these to a real colour and it applies wherever the mark does.

`` `code` `` takes `--nvl-font-mono` and nothing else.

## Dialogue

| Token | Used by |
|---|---|
| `--nvl-dialogue` | spoken lines — quoted speech, wherever it is read |
| `--nvl-dialogue-weight` | their weight; `inherit` leaves them at the prose's |

Speech has a colour of its own rather than sharing the accent, because
recolouring it should not recolour every link and rubric on the page.
Two lines give the whole transcript a different voice:

```css
:root { --nvl-dialogue: #2f5fa8; --nvl-dialogue-weight: 600; }
```

Spoken lines are UPRIGHT: the quotation marks already mark them as
speech, and italic is the model's own `*emphasis*`, which is a different
thing. There is no token for that — a stylesheet that wants its dialogue
slanted sets `font-style` on `.nvl-quote, .nvl-prose--dialogue` itself.

Emphasis inside prose (`*like this*`) is not speech: it takes whatever
colour it stands in, so inside a quote it is spoken too.

One accent. The primary button is **ink, not accent** — a stamp, not a
highlight. Colour is never the only signal, so an override cannot break
meaning: a selected row carries an accent rule as well as its tint, and a
dimmed one carries a word, a dashed border or a `read only` flag.

## Three voices, one job each

| Token | Default | Rule |
|---|---|---|
| `--nvl-font-prose` | `'Newsreader', 'Literata', Georgia, serif` | anything read as a sentence |
| `--nvl-font-display` | `'Archivo', 'IBM Plex Sans', system-ui, sans-serif` | names, titles, every control |
| `--nvl-font-mono` | `'IBM Plex Mono', ui-monospace, monospace` | anything the machine produced |

The test: *could a person have written it?* prose. *Is it a name or something
you press?* display. *Did the machine produce it?* mono.

All faces are bundled; nothing is fetched from a font service. Name your own
first in the stack and keep the rest, and the bundled faces stay as the
fallback — CSS falls back **per glyph**, so a face that lacks a script loses
only that script.

## Type scale

| Token | Used by |
|---|---|
| `--nvl-size-display` | a reading column's own title |
| `--nvl-size-title` | the subject of a panel |
| `--nvl-size-head` | a group head (provider, scene) |
| `--nvl-size-page` | the story |
| `--nvl-size-lead` | panel ledes, margin prose, the composer |
| `--nvl-size-read` | long prose inside a panel |
| `--nvl-size-row` | a list row |
| `--nvl-size-note` | notes, captions, choices |
| `--nvl-size-ui` | **every** button |
| `--nvl-size-mono` | fields, filters, model names |
| `--nvl-size-mono-sm` | facts, urls, ids |
| `--nvl-size-small` | counts |
| `--nvl-size-label` | a section eyebrow, a chapter's number |
| `--nvl-size-foot` | panel footers |
| `--nvl-size-tag` | kind tags, the turn rubric |

Leading: `--nvl-leading-page` · `--nvl-leading-read` · `--nvl-leading-row`.
Tracking: `--nvl-track-eyebrow` (panel title) · `--nvl-track-label` (section) ·
`--nvl-track-foot` (footers) · `--nvl-track-tag`.

`--nvl-row-h` is a list row's height, declared rather than left to whatever
fills it: every cell states `--nvl-leading-row` and the row states this floor,
so a list of mixed scripts does not ripple. Raise both together.

## Boxes

| Token | Rule |
|---|---|
| `--nvl-radius` | `0px` — print discipline: nothing is rounded except dots |
| `--nvl-btn-pad` | one box for every button |
| `--nvl-field-pad` | fields and filters |
| `--nvl-panel-pad` | the gutter of every panel |
| `--nvl-page-pad` | the page's own margin |
| `--nvl-dialog-pad` | every dialog; one that ends in its foot keeps 14px under it, as a docket does |
| `--nvl-col-lamp` | the resident / answering lamp gutter |
| `--nvl-col-size` | a model's size column |
| `--nvl-col-count` | a count column |
| `--nvl-col-messages` | a story's message count, "1234 msg" |
| `--nvl-col-ago` | a "2h" column |
| `--nvl-reader-w` | the right pane, identical in every lens |
| `--nvl-measure` | a reading line, wherever prose is set |
| `--nvl-premise-w` | the premise measure |

## Shell and the panel ladder

| Token | Used by |
|---|---|
| `--nvl-spine-w` | the vertical app rail |
| `--nvl-rail-w` | the contents |
| `--nvl-page-max` | the page's measure |
| `--nvl-panel-wide` | models: list plus detail |
| `--nvl-panel-story` | stories and a story: one box, so neither resizes into the other |
| `--nvl-panel-read` | context: one reading column |
| `--nvl-dialog-w` | every dialog |
| `--nvl-docket-w` | a slip's width; `.nvl-docket--narrow` and `--wide` re-set it |
| `--nvl-docket-h` | the height of the one slip that is torn to a set length |

## Motion

| Token | Used by |
|---|---|
| `--nvl-revert-hold` | how long Revert, the first of the composer's verbs, waits before it fades (10s) |
| `--nvl-revert-fade` | how long it takes to fade (0.8s) |

## Scrollbars

The app styles its own, so a list edge stays a hairline instead of picking up
the platform's chrome.

| Token | Used by |
|---|---|
| `--nvl-scrollbar-w` | the track width |
| `--nvl-scrollbar-thumb` | the thumb — ink-family, so it reads as drawn |
| `--nvl-scrollbar-track` | the channel it runs in |

`--nvl-scrollbar-w` reaches only a browser that lacks `scrollbar-color`:
the standard `scrollbar-width`/`scrollbar-color` pair is what every
current browser is given, and `thin` is its own width. The two colour
tokens reach both.

## Depth

`--nvl-shadow-page` · `--nvl-shadow-panel` · `--nvl-shadow-slip` ·
`--nvl-scrim` · `--nvl-scrim-blur`.

## Dark theme

The page follows the OS (`prefers-color-scheme`) until the switch at the
spine's foot (`[data-theme-switch]`, `role="switch"`) is first clicked;
`data-theme="dark"` or `"light"` on `<html>` pins it either way, and a click
sets one of the two, nothing else. The knob shows the theme in force — the
pin, or what the OS chose while there is none — and the pin is kept in the
browser's own storage under `nevrland-theme` — per browser, never in the state
dir. A dark theme is the same token names overridden and nothing more —
`custom.css` outranks all three.

## State you can style

A token override reaches every element at once. To reach one state of one
thing, write a rule against the hooks below: state lives in attributes, not
in classes, so a stylesheet can name it the same way the scripts do.

| Hook | On | Meaning |
|---|---|---|
| `aria-selected="true"` | `.nvl-row`, `.nvl-tab`, `.nvl-index__item`, `.nvl-prefix`, `.nvl-jstory` | the current one; on a card, the story whose journals are shown |
| `aria-checked="true"` / `"false"` | `.nvl-choice`, `.nvl-switch`, `.nvl-toggle`, `.nvl-tick` | the one in force; a switch on or off; a card picked for a story |
| `aria-pressed="true"` | `.nvl-mode`, `.nvl-ruler__cell`, `.nvl-seg__btn` | the layout in force; the depth a tool's text goes in at; how Characters shows its cards |
| `aria-disabled="true"` | `.nvl-btn`, `.nvl-mode`, `.nvl-lightbox__arrow`, `.nvl-pick__row` | out of reach for now; in Add a character, a card the story has already ("already in"), or one with no text yet ("empty card") |
| `data-nopic` | `.nvl-pick__preview` | Add a character: the card picked has no picture, its portrait's frame left empty |
| `inert` | the composer's box, its verbs but the microphone, `.nvl-attach`, `.nvl-prefixes`, `[data-prefixes]` | out of reach while dictation listens; the box and the verbs read as disabled |
| `aria-current="true"` | `.nvl-spine__dot`, `.nvl-pics__thumb` | the lit one of the spine's dots; the picture of a card shown large |
| `hidden` | any pane or menu | not mounted |
| `hidden` | `.nvl-revert` | Revert is not offered: shown after an Undo or a Regen while there is something to take back, never while a reply is arriving; once shown it waits `--nvl-revert-hold`, fades over `--nvl-revert-fade`, and the app sets `hidden` on `animationend` — hover or focus holds it |
| `hidden` | `.nvl-mic-btn` | the microphone is not offered: no model is saved for dictation |
| `data-discarded="shown"` / `"hidden"` | `.nvl-col--messages` | the list also shows the discarded turns — undone, or replaced by a regen — as `.nvl-row--discarded` rows, faint and unnumbered, after the turn they leave from |
| `data-open="true"` | `.nvl-call` | the notes, a tool turn or a reply's thinking shows its text under its label; its toggle (`.nvl-call__toggle`) reads "hide" and carries `aria-expanded="true"` |
| `data-popup="/model"` | a `<dialog>` | which command opens it |
| `data-theme="dark"` / `"light"` | `<html>` | the token set pinned; absent, the OS decides |
| `data-booting` | `<html>` | the shell unseen until the page knows whether a sign-in comes first |
| `data-transcript="canvas"` / `"manuscript"` / `"chat"` | `.nvl-transcript` | which of the three layouts the same turns are read in |
| `data-completion="chat"` / `"text"` | `.nvl-app` | the wire the next request goes over; over the text wire the flow shows no picture tiles |
| `data-layout="canvas"` / `"manuscript"` / `"chat"` | `.nvl-app` | the look the open story is drawn in; on the canvas the story is typed in at its end, the composer standing below |
| `data-dictating="true"` | `.nvl-composer` | listening: `.nvl-dictation` — a level of nine bars, a band of the voice's pitch each, low to high, scaled about its middle by how loud its band is, and the elapsed time — stands at the end of the writing line, which keeps what was typed; the microphone (`.nvl-mic-btn`) is `.is-recording`, and the rest of the composer `inert` |
| `data-dictating="transcribing"` | `.nvl-composer` | after listening stops, until the text arrives: in the same place the level's nine bars turn `--nvl-transcribe` grey, flat, with a single peak travelling across them left to right (`@keyframes nvl-scan`), the recording's length beside them; then the attribute goes and the text is added after what was typed |
| `data-busy` | `.nvl-gen` | a card's text is being written from its pictures: Generate card from picture reads Cancel at the same width (`.nvl-swap`, its `__idle` and `__busy` captions), the run's time (`.nvl-gen__elapsed`) stands where the versions do, and a segment sweeps along the bar's rule (`nvl-sweep`) |
| `data-playing` | `.nvl-app` | a reply is arriving; the layout glyphs are inert meanwhile |
| `data-open="true"` | `.nvl-rail` | the contents, on a narrow window |
| `data-view="list"` / `"small"` / `"mid"` / `"large"` | `.nvl-chars` | Characters as rows, or as pictures at one of three tile sizes |
| `data-unlinked="open"` / `"closed"` | `.nvl-chars` | the stories' unlinked characters beside the cards, or folded to a strip |
| `data-editing` | `.nvl-edit` | the field editor is open |
| `data-lang` on `.nvl-split`; `aria-checked` on `.nvl-langs__opt`; `data-up` on `.nvl-langs` | a card's generation bar | the language a card is generated in, its code beside Generate card from picture; the arrow (`.nvl-split__menu`, `aria-expanded`) opens the menu of languages, the one in force ticked, the browser's own at the top where it is none of the menu's; `data-up` where the menu opens upward, the column having no room below |
| `data-format` on `.nvl-split--export`; `aria-checked` on `.nvl-langs__opt`; `data-up` on `.nvl-langs` | a card window's foot | the format a card is exported in, its code beside Export; the arrow (`.nvl-split__menu`, `aria-expanded`) opens the formats, the one in force ticked; `data-up` where the menu opens upward |
| `data-state="reading"` / `"ready"` / `"similar"` / `"duplicate"` / `"refused"` / `"added"` | `.nvl-imp__row` | Import cards: a file or link being read; ready to add; similar to a card Characters has, skipped until brought back, then added beside it (why, in the state's tooltip); already in Characters, skipped; refused, the reason in its state; added, after Import — Import (`[data-import]`) carries `aria-disabled="true"` while no row is ready or similar |
| `data-skipped` | `.nvl-imp__row` | Import cards: a row the reader skipped, faint, its cross (`.nvl-imp__remove`) turned a plus that brings it back; not imported |
| `contenteditable="true"` | `.nvl-imp__name` | Import cards: a row's name open for typing, its pen (`.nvl-imp__rename`) after it; Enter or leaving it keeps the name, Esc puts it back |
| `aria-expanded="true"` | `.nvl-sites__toggle` | a link field's supported sites open: the list (`.nvl-sites`, a popover over the dialog, `:popover-open`) under the toggle, one `.nvl-sites__row` per site before its note — its name (`.nvl-sites__name`) and its hosts (`.nvl-sites__domain`); a second press, a click outside it, Esc, a scroll or a resize closes it |
| `data-level="1"` … `"6"` | `.nvl-md__heading` | a card's field read as Markdown (`.nvl-md`): a heading, by its number of `#` |
| `data-framing` / `data-framed` | `.nvl-edit` / a turn in the canvas | a paragraph of several rows is open as one field: the editor holding it, and the rows standing aside for it |
| `data-join="inline"` / `"paragraph"` | a turn in the transcript; `.nvl-tail` | how it joins the turn before it: as it stands, or after a blank line — what the canvas layout draws by; on the typing place, `"paragraph"` alone, where the line typed will open one |
| `data-blank` | `.nvl-tail` | the canvas's typing place holds nothing yet, so it shows the caret where the line goes |
| `data-refused` | the composer's box | on the canvas, where the box stands disabled, it holds the refusal of the line typed in the story, in place of its placeholder |
| `data-on="false"` | `.nvl-feature`, `.nvl-ruler__row` | the setting is off: its row on the Tools tab, and the depth ruler belonging to it |
| `data-dragging` | `.nvl-ruler__row` | the depth mark is being dragged |
| `data-pinned="true"` / `"false"` | `.nvl-row__id` in the messages list, `.nvl-detail__pin` in its reader | the message is pinned: its number shows as a filled pin, as does the reader's pin; absent on a row that may not be pinned |
| `.is-offline` | `.nvl-app` | the server stopped answering |
| `.is-loaded` / `.is-dim` | `.nvl-row` | a model resident in memory, or not |
| `.is-recording` | `.nvl-mic-btn` | listening, until the next click, Enter or Esc; its capsule (`.nvl-mic-btn__capsule`) filled in |
| `.is-resting` | `.nvl-mic-btn` | just stopped: it keeps its ink under the pointer or the focus that stopped it, until either leaves |
| `.is-dragover` / `.is-filled` | `.nvl-dropzone` | a file over a drop zone, and one dropped; Import cards' zone takes `.is-dragover` alone, its files being rows of its list |
| `.is-dragover` | `.nvl-tile`, `.nvl-charrow`, `.nvl-pics` | a story character over a card or over new card, a card file over new card; pictures over a card's |
| `.is-dragging` | `.nvl-pics__thumb`, `.nvl-tile`, `.nvl-charrow` | a card's picture, or a card, being moved to another place |
| `.is-out` | `.nvl-editable` | a value outside its bounds, while typed |
| `.is-waiting` | `.nvl-docket` | a report's slip with nothing to show yet |
| `.nvl-generating--idle` | the generating block | the reply landed; the slot keeps its height |
| `.nvl-status--working` / `--offline` / `--idle` | `.nvl-status` | which of the three the one status line shows |
| `.nvl-status--said` / `--error` | `.nvl-status` | the sentence on it is news, or a refusal or a failure — an error, gone after thirty seconds |
| `.nvl-toast--error` | `.nvl-toast` | a card at the page's corner (in `.nvl-toasts`) says a refusal or a failure: it stands thirty seconds and has a close button (`.nvl-toast__close`); a card without it is news, gone after six |
| `.nvl-toast--warning` | `.nvl-toast` | the card says a request the image studio refused: it stands and closes as an error's does |
| `.is-offline` | `.nvl-studio` | on the image studio's page, the server stopped answering |
| `:empty` | `.nvl-painting` | the corner indicator of the images being made has nothing to tell, and takes no room; otherwise it holds the queue's badge |
| `.nvl-panel__foot--error` / `.nvl-docket__foot--error` / `.nvl-dialog__foot--error` / `.nvl-sheet__foot--error` | a window's foot | an error stands in it: one `.nvl-alert` over its usual words, its ground flashed once and then tinted, until the foot says something else, the window closes, or thirty seconds pass |
