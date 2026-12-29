# syntax=docker/dockerfile:1

ARG PYTHON_IMAGE=python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.12.19@sha256:04d046b13e60d6bcec73cbc5e1cad25d680dea90c8573340950a0ac2d1aef424

# s6-overlay starts and stops the program properly. Docker checks the fingerprint of each file.
FROM scratch AS s6-amd64
ADD --checksum=sha256:e6befcc96a437a3831386ecfc51808c5d3e939dc5fe3c02ae9284599e8aa2408 \
	https://github.com/just-containers/s6-overlay/releases/download/v3.2.3.2/s6-overlay-x86_64.tar.xz /s6-arch.tar.xz

FROM scratch AS s6-arm64
ADD --checksum=sha256:b17f17a82e7a515c682a91edaf2ffdabb73f891981b6c1fd712115693a2f8b4c \
	https://github.com/just-containers/s6-overlay/releases/download/v3.2.3.2/s6-overlay-aarch64.tar.xz /s6-arch.tar.xz

FROM s6-${TARGETARCH} AS s6
ADD --checksum=sha256:5379750ed30a84bbd2e2dd74847ba6b5bd29cd0b2e3ea2ec58049b57eb2eda12 \
	https://github.com/just-containers/s6-overlay/releases/download/v3.2.3.2/s6-overlay-noarch.tar.xz /s6-noarch.tar.xz

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
COPY --from=s6 / /downloads/
# Python already knows how to open these files, so no other tool has to be installed.
RUN mkdir /s6 && for part in noarch arch; do \
	python -c "import sys, tarfile; tarfile.open(sys.argv[1]).extractall('/s6', filter='tar')" "/downloads/s6-$part.tar.xz"; \
	done
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY README.md ./
COPY src src
RUN uv sync --locked --no-dev --no-editable --no-cache

FROM ${PYTHON_IMAGE}
LABEL org.opencontainers.image.title="Wyoming Google STT" \
	org.opencontainers.image.description="Google Cloud Speech-to-Text for Home Assistant, with the Wyoming protocol" \
	org.opencontainers.image.source="https://github.com/Cheerpipe/wyoming_google_stt"
RUN useradd --uid 1000 --user-group --no-create-home --shell /usr/sbin/nologin stt
COPY --from=build /s6 /
COPY --from=build /opt/venv /opt/venv
COPY rootfs /
ENV PATH="/opt/venv/bin:$PATH" \
	PYTHONUNBUFFERED=1 \
	S6_BEHAVIOUR_IF_STAGE2_FAILS=2 \
	S6_KILL_GRACETIME=500 \
	S6_VERBOSITY=1
EXPOSE 10300
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --start-interval=2s CMD ["google-stt", "health"]
# Only s6-overlay and the preparation use root. The server itself never does.
ENTRYPOINT ["/init"]
