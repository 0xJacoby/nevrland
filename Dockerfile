# nevrland in a container, built and run by compose.yaml: the web interface on
# port 9600, the home folder in /data, the engines left on the host.
FROM python:3.13-slim

# NEVRLAND_WEB_PORT overrides a port set in config.toml, which would move the
# server off the one compose.yaml maps.
ENV NEVRLAND_COLOR=1 \
    NEVRLAND_HOME=/data \
    NEVRLAND_LOCAL_ENGINES_HOST=host.docker.internal \
    NEVRLAND_WEB_HOST=0.0.0.0 \
    NEVRLAND_WEB_PORT=9600 \
    NEVRLAND_TERMINAL_SERVE=on \
    PYTHONUNBUFFERED=1

# The checkout is mounted for the install, never copied in: the image
# carries the installed package alone.
RUN --mount=type=bind,target=/src,rw \
    pip install --no-cache-dir --root-user-action=ignore --disable-pip-version-check /src

# A user of its own, owning /data, so a new volume mounted there is its too.
RUN useradd --create-home nevrland && mkdir /data && chown nevrland:nevrland /data
USER nevrland
WORKDIR /home/nevrland
EXPOSE 9600

CMD ["nevrland", "serve"]
