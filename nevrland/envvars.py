"""The names of the environment variables nevrland reads, in one place every
layer may import; what a value means stays with the module that reads it."""

# nevrland's home folder: the first one set names it (`cli.resolve_root`).
HOME = ("NEVRLAND_HOME", "NEVRLAND_DATA_DIR", "NEVRLAND_CONFIG_DIR")
# The web interface's host, port, sign-in password and https (on/off), over
# config.toml's (`backend.app.settings.services`); `nevrland serve --host`,
# `--any-host` and `--port` set the first two for their run.
WEB_HOST = "NEVRLAND_WEB_HOST"
WEB_PORT = "NEVRLAND_WEB_PORT"
WEB_PASSWORD = "NEVRLAND_WEB_PASSWORD"
WEB_HTTPS = "NEVRLAND_WEB_HTTPS"
# Whether the terminal serves the web interface beside it (on/off), over
# config.toml's.
TERMINAL_SERVE = "NEVRLAND_TERMINAL_SERVE"
# The machine the local engines run on, where nevrland runs apart from them —
# in a container (the Dockerfile sets it).
LOCAL_ENGINES_HOST = "NEVRLAND_LOCAL_ENGINES_HOST"
# The image studio's key, where none is saved for it
# (`backend.app.studio.services`).
LITELLM_API_KEY = "LITELLM_API_KEY"
# "1": the banner in colour where stdout is not a terminal.
COLOR = "NEVRLAND_COLOR"
