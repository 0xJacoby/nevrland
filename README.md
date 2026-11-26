# nevrland — an LLM frontend for roleplay and creative writing

[![CI](https://github.com/0xJacoby/nevrland/actions/workflows/ci.yml/badge.svg)](https://github.com/0xJacoby/nevrland/actions/workflows/ci.yml)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)](#requirements)

The name comes from Peter Pan's Neverland, the world of make-believe, which suits a roleplay app.

Nevrland is free and open source, runs on your own computer, needs no infrastructure, installs in
one command, and requires minimal configuration. LLMs can be local (via llama.cpp, KoboldCpp,
Ollama, and others) or accessed via an API service (OpenRouter, NanoGPT).

The three pillars of nevrland:

- **maintain writing quality** as the story grows;
- **keep the context small**, even for long stories, without losing the details that matter;
- **high-quality interfaces**, in the browser and in the terminal.

Web interface:

![nevrland web](docs/images/capture-web.png?v=0.10.0)

Terminal interface:

![nevrland terminal](docs/images/capture-terminal.png?v=0.10.0)

## Features

Writing:

- **chat and story modes**, with alternative UI layouts:
  - _chat mode_, for a dialogue-based story;
  - _story mode_, for writing the story as a novel directly in the transcript;
- **consistent prose**: the first 20 and the last 150 messages are always sent to the model as
  they are, to make it maintain the style;
- **automatic summaries**: as the number of messages grows, intermediate messages are split into
  scenes and are automatically summarized; when the story no longer fits the context, its middle
  is replaced by scene summaries;
- **pinned messages**: a message you pin is always sent to the model as it is, even after its
  scene is summarized;
- **chapters**: split a story into chapters with the `/chapter` command;
- **custom context size limit**: you can cap the context size yourself;
- **transparent context**: you can see what will be sent to the model with the `/context` command;
- **attaching pictures**: if the model supports vision, you can attach pictures to your messages;
- **dictation**: speak your turns — with a speech-to-text model, the mic button in the web
  interface or Ctrl+G in the terminal writes what you say into the prompt line;
- **helper commands**: `/ooc` and `/cue` to steer the plot, `/me` and `/you` to say who is
  speaking.

Characters and lore:

- **characters library**: add and remove characters outside stories, and invite them
  into a story;
- **character recognition**: characters you introduce in your story are extracted automatically;
  each character keeps their own journal of what they've seen and experienced;
- **no fixed persona**: you are free to play any character during the story.

Injections:

- **reminders** (aka author's notes): a custom reminder of yours injected at a depth you choose;
- _lorebooks are planned (see below)_.

Tools the model can use (switched on per story, in the story dossier's Tools tab):

- **questions**: the model can ask you questions with answers to pick from — you pick an answer
  instead of typing one;
- **assistant notes**: the model can keep private notes between turns to store e.g. characters'
  unspoken intentions, which can improve the plot development;
- **web search**: the model can search for facts on the internet;
- **system info**: the model can ask for the current date, time, and other local facts.

Import your existing content:

- **character cards** — PNG, JSON and CHARX files, or links from card sites — into the characters
  library, or into a story you've already started;
- **SillyTavern chats** — creates a new story that you can continue;
- **a plain text file** — will be split into turns, and you can play with the characters in it.

Planned (a release every one to two weeks):

- **lorebooks**, including import from SillyTavern — not implemented yet, but you can import world
  info into the system message;
- **per-character context** for better character isolation.

## Requirements

- Platform: Windows / macOS / Linux.
- Python 3.11+ **or** Docker.
- Local LLM provider(s) **or** an API key for cloud provider(s).

## Installation

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and git first. Then install
nevrland from this repository. _To run nevrland without installing from a git checkout, see [Launch without installation](#launch-without-installation)._

```bash
# directly with uv
uv tool install git+https://github.com/0xJacoby/nevrland

# run in Docker (only the web interface accessible)
docker compose -f https://github.com/0xJacoby/nevrland.git up -d
# then open http://localhost:9600
```

How to update:

```bash
nevrland update
```

How to uninstall:

```bash
nevrland uninstall  # also purges data on request
```

## Launch

In the terminal, type one of the two commands:

- `nevrland` — opens the terminal UI;
- `nevrland serve` — serves the web interface at http://localhost:9600.
- `nevrland serve --any-host` — serves the web interface at http://localhost:9600, available over the network.

### Launch without installation

You can run the app without installing it, from the checked-out repo.

With Python 3.11+, `venv` and `pip`:

```bash
git clone https://github.com/0xJacoby/nevrland.git
cd nevrland

# macOS and Linux
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/nevrland       # or: .venv/bin/nevrland serve

# Windows
py -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\nevrland   # or: .venv\Scripts\nevrland serve
```

With Docker (only the web interface accessible):

```bash
docker compose up -d
# then open http://localhost:9600
```

## First start

On first start, you choose a provider and a model. Nevrland automatically detects local LLM
backends, while for cloud providers (OpenRouter, NanoGPT) you have to enter their API keys.
You can also use any OpenAI-compatible provider by specifying its URL in the Generic OpenAI
provider.
After you've chosen a model, you land at the prompt. The model picker is also available later.

To give you an idea of the features and what play looks like, two sample stories are imported on
first start.

## Terminal user guide

Both the web interface and the terminal share the same functions; the difference is that in the
terminal you execute them with slash commands (the reference is available with `/help`), while
in the web interface the operations are available from the menu. In the description below, all
commands are given as they are called from the terminal.

### Starting a story

You can start a new story with the `/new` command. You can also import a
SillyTavern chat with `/import`. Note that importing takes time, because it not only imports
the messages but also extracts characters and scenes from them (more on that below), though you
can cancel the extraction. You can also import a plain text file the same way; it will be split
into messages.

### Playing

You send messages as usual, as your persona; the model infers which character to play from the
dialogue. There are helper commands — `/you`, `/me`, and `/ooc` — which only frame your prompt
with minimal injections like "you play as …" (you can see and configure these templates in
`~/.nevrland/configs/prompts.toml`).

Mid-prompt, there are also two helper commands: `/ooc` and `/cue`. Both wrap the text after
them in an OOC block; the difference is that the `/ooc` block persists — right for a standing
note to the model — while the `/cue` block is sent only once — right for one-time story steering.

A few example prompts:

- `I follow the keeper deeper into the vault.` — plain play
- `/ooc Keep replies under three paragraphs.` — out of character, a standing note
- `"Who goes there?" I whisper. /ooc the keeper does not know me yet` — play with an aside
- `"Come away with me," I tell the keeper. /cue she refuses` — play with a one-time steer
- `/me Keeper: You are late again.` — hint to the model that you are playing Keeper now
- `/you Keeper` — tell the model to play as Keeper
- `/you Keeper: she is furious` — the same but with a direction

For D&D roleplay, there is the `/roll` command: `/roll 1d20+5 I search the alcove` rolls the
dice, shows you what fell, and sends the result together with your action; `/regen` re-tells the
same roll rather than re-rolling it. Dice examples: `2d6+3`, `d20`, `2d20kh1`/`2d20kl1`.

To start a new chapter, type `/chapter` with its title, e.g. `/chapter The Flood`. The chapter is
numbered for you and gets a heading in the transcript; the model doesn't reply to it, but it's told
that a new chapter starts there.

During play, you can `/undo` (Ctrl+U) the last exchange, `/regen` (Ctrl+R) the last reply, and
`/revert` (Ctrl+Y) either.

### Story mode

You can switch between chat and story modes with `/set mode chat` or `/set mode story`; in the web
interface, use the layout buttons in the contents.

In story mode, you write text directly in the transcript. After you press Enter, the model
continues the story. If you want to add a new paragraph, press Ctrl+Enter (or Ctrl+J if that
doesn't work). You can just hit Enter without adding your text, and the model will continue. As in
chat mode, you can use the helper commands `/ooc` and `/cue` to steer the story.

### Importing character cards

You can import character cards into the story you are playing with the `/card` command, where you
specify a card file to load (either PNG or JSON). The command automatically creates a character in
the lore (see below), and the character greets you. The card is also saved to the characters
library, linked to that character. The card is treated as a normal prompt — it's just that you are
sending the card content as your message. The imported card can later be edited in the `/cast` tab
of the story dossier, and the context will change accordingly.

### Managing and forking stories

You can browse the stories you've played with the `/stories` (Ctrl+T) command. From the story
browser, you can choose a story to continue from any message, or fork from there to another
story. You can also fork a new version of the story you are playing with the `/fork` command.
Forking copies all scenes, characters, journals, etc. to the new branch. Note that you can edit
messages in the story browser with the `e` key.

### Extracting summaries and lore

After you've sent around 50 messages, a summary pass starts automatically in the background once
you've been idle for 5 minutes, so it doesn't disturb your roleplay. You can also run it on
demand with `/extract`. You'll see a notification and its progress in the status bar, and you
can keep playing meanwhile — replies will just be slower while it runs.

Once the extraction completes, you can browse and edit the extracted summaries and characters
with the `/lore` and `/cast` commands. Summaries are editable, so you can correct them however
you like.

### Understanding the context

The summaries only kick in once you have more than around 200 messages in the chat. The first 20
and the last 150 messages (both configurable) are always sent as is, to preserve maximum detail
of recent story development and your prose style; everything in between is replaced with scene
summaries. Even though summaries may exist up to the latest message, only the older ones are
actually used. Nothing is included in the context by a condition or a trigger word.

The exact context composition, case by case, is described in
[context_design.md](docs/context_design.md).
You can use the `/context` command to see what exactly will be sent to the model.

## Configuration and environments

### Configuration files

Everything lives in nevrland's home folder — `~/.nevrland` by default, or `data/` when run from a
checkout:

- `configs/config.toml` — context shape, extraction thresholds, encryption, backups, logs, and
  terminal and web settings.
- `configs/providers.toml` — one section per provider (URL, API key). The model picker edits it
  for you, and API keys are stored sealed.
- `configs/integrations.toml` — the web search key, stored sealed; the Tools tab edits it for you.
- `configs/prompts.toml` — every template nevrland ever sends, editable.
- `configs/state.toml`, `configs/models.toml` — the app's own memory of your session and
  per-model settings.
- `web/custom.css` and `web/fonts/` — web interface customization, if needed.

The config files are written on first run and after that edited only surgically — line by line,
never rewritten as a whole: version migrations at launch and the picker's provider edits, each
keeping the pre-edit file in `configs/backups/`. `prompts.toml` migrates the same way: a
template you left unedited follows a new release's built-in, and one you've edited is never
touched.

Set `NEVRLAND_HOME` to run a completely separate environment:
`NEVRLAND_HOME=~/.nevrland-alt nevrland`.

### Web interface settings

#### Local only, or over the network

By default, the web interface is available on the local machine only. You can make it available
over the network by changing the `host` parameter in the `[web]` section of
`~/.nevrland/configs/config.toml` from `localhost` to `0.0.0.0` — or, for one run, with
`nevrland serve --any-host`.

_If you go public, you should also consider turning on the next two parameters, `https` and
`password`, for privacy._

#### HTTPS protection

The web interface can serve over HTTPS. Turn on `https` in the config file and nevrland generates a
self-signed certificate, which you can also replace with your own if you need to. Browsers will
show warnings about an untrusted certificate — that is unavoidable with a self-signed certificate,
but the encryption is real.

#### Password protection

When the web interface is available over the network, protect it with a password — set it in the
same config file.

### Customizing the web interface

To restyle the web interface, create `~/.nevrland/web/custom.css`; it overrides styles in the
bundled design. The custom properties it can set are listed in
[docs/web_tokens.md](docs/web_tokens.md).

## Storage and privacy

Stories live in a local SQLite database; the database is snapshotted daily into nevrland's home
folder, the last seven kept (configurable). Logs are kept for seven days (adjustable in the settings
file).

Pictures attached to a turn and cards' pictures are kept beside the database, downsized and
stripped of their metadata; they are not part of the daily snapshot.

Encryption at rest is disabled by default but is one config switch away (AES-256-GCM, sealed
client-side): the key can live in your OS keychain, come from a command of your choice (a
password manager, a hardware token), derive from a passphrase, or sit on disk. The request log
and the pictures are sealed with the same cipher.

Provider API keys are always stored sealed, their key in the OS keychain.

Details in [SECURITY.md](SECURITY.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) — a small,
focused project; contributions that keep it sharp are very welcome.

## License

[AGPL-3.0-only](LICENSE).

nevrland is a modified version of work by enclavum, changed in 2026 and distributed under
AGPL-3.0-only.
