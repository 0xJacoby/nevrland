---
paths:
  - "nevrland/settings/**/*"
  - "nevrland/prompts/**/*"
  - "nevrland/backend/launch.py"
  - "nevrland/backend/app/core/*.py"
  - "nevrland/backend/app/paths.py"
  - "nevrland/backend/app/settings/*.py"
  - "nevrland/backend/app/providers/*.py"
  - "nevrland/backend/app/integrations/*.py"
  - "nevrland/backend/story/prompts/*.py"
  - "nevrland/agents/__init__.py"
  - "nevrland/terminal/screens/models/**/*"
  - "nevrland/web/static/js/screens/models.js"
  - "nevrland/store/migrations/**/*"
  - "nevrland/store/schema.py"
  - "nevrland/backend/formats/**/*"
  - "scripts/rehearse_migration.py"
---

# Configuration files and migrations

## Configuration files

The app writes `configs/config.toml`, `configs/providers.toml` and
`configs/integrations.toml` once at first run, and `configs/prompts.toml`'s
stub whenever the file is absent; after that it only edits them in
place — the settings migrations, and a value a file owns written from
inside the app (a provider's url and key, the web search key, the image
studio's url and key, the context limit, a prompt) — every edit riding
`settings.commit`.
`state.toml` and `models.toml` are nevrland's own, rewritten whole.
config.toml, state.toml, prompts.toml and models.toml are read as they
stand; providers.toml and integrations.toml are read at launch and held,
the app's own edits changing file and memory together, a hand edit seen
at the next launch. A write that cannot land is refused (`Unavailable`)
and changes nothing; the story to resume is the one best-effort write.

Every model nevrland remembers is PINNED for a role
(`settings.state.ModelRole`), one key each under state.toml's
`[models]`, through one write, `api.app.update(models={role: …})`, and
read back as `/app`'s `models`. The `writing` role is the model in use,
one value both frontends read and write, as `last_story` is: pinning it
switches (its saved settings made current, a local engine loading it),
it is never unpinned — the way off it is another — and `/app.model`
carries its facts. Lore extraction asks the writing model unless another
is pinned for it, set by either picker (the page's "Use for extraction",
the terminal's `x`); one that is the writing model is not saved apart
(`settings.state.save`), and `/app` carries no flag for it; a pinned
model the engine no longer serves fails the pass and holds the status —
never a quiet fall back to the writing model. Dictation has no model until one is pinned (the terminal
picker's dictation view, `d`; the page's Dictation tab). A role asks a
kind of model (`providers.ModelKind`): a pin of the wrong kind is
refused. A new purpose is a new role, never a field of its own.

## Migrations

Three compatibility frameworks, one per artifact that outlives a
release — a format change lands inside one of them, never beside them:

- **Settings** (`nevrland/settings/migrations`, prompts.toml's in
  `nevrland/prompts/migrations`) — convergent, rerun at every launch,
  self-healing. A change to a built-in template
  (`nevrland/prompts/templates/framing_card.txt`) lands with the text it
  replaces, frozen from the last release tag beside the migrations under
  the same name, the version appended
  (`nevrland/prompts/migrations/framing_card-0.7.0.txt`): the refresh that
  carries it to the prompts.toml files still holding the old text is
  built from that folder, and a template changed without it stays old in
  every existing file — no test can tell.
- **Database** (`nevrland/store/migrations`) — the versioned ladder, its
  package docstring the whole of it.
- **Export format** (`nevrland/backend/formats`) — the import
  parser is the upward migration.

Before a release, all three are exercised against REAL artifacts of the
last released version, not only the suites' synthetic fixtures: a state
dir the released build wrote must launch clean (settings converge, the
database ladders up), and a document it exported must import
(`scripts/rehearse_migration.py`).
