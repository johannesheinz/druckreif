# syntax=docker/dockerfile:1
# Build all images from the repository root: docker buildx bake --file docker/docker-bake.hcl

ARG PYTHON_IMAGE=python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
ARG GO_IMAGE=golang:1.27.5-alpine@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa
ARG RUST_IMAGE=rust:1.100.1-alpine@sha256:1906bb6dd3d6de828a5b0707f06fb35c1f1de4e79c3bceb0193df54e7caa6d32

FROM --platform=$BUILDPLATFORM ${PYTHON_IMAGE} AS downloads
WORKDIR /src
RUN mkdir -p /root-folders/tmp /root-folders/work /root-folders/home && chmod 1777 /root-folders/tmp
COPY scripts/fetch_fonts.py scripts/
COPY shared/fonts.json shared/
RUN python3 scripts/fetch_fonts.py
COPY docker/fetch_tools.py docker/tools.json docker/
ARG TARGETARCH
RUN python3 docker/fetch_tools.py "$TARGETARCH" /tools

FROM --platform=$BUILDPLATFORM ${GO_IMAGE} AS golang-program
WORKDIR /src
COPY implementations/go/go.mod implementations/go/go.sum ./
RUN go mod download
COPY implementations/go/ ./
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=linux GOARCH="$TARGETARCH" go build -trimpath -ldflags="-s -w" -o /program/druckreif .
COPY docker/collect_licenses.sh /
RUN sh /collect_licenses.sh go /licenses

FROM ${RUST_IMAGE} AS rust-program
# The official image lags behind the version that Cargo.toml requires.
ENV RUSTUP_TOOLCHAIN=1.101.0
RUN rustup toolchain install 1.101.0 --profile minimal
WORKDIR /src/implementations/rust
COPY implementations/rust/ ./
RUN cargo build --release --locked && install -D target/release/druckreif /program/druckreif
COPY docker/collect_licenses.sh /
RUN sh /collect_licenses.sh rust /licenses

# All programs are static, so the images need no system files, no shell and no package manager.
FROM scratch AS typst-only
COPY --from=downloads /root-folders/ /
COPY --from=downloads /tools/bin/pandoc /tools/bin/typst /usr/local/bin/
COPY --from=downloads /src/shared/fonts/ /opt/druckreif/shared/fonts/
COPY --from=downloads /tools/licenses/ /licenses/
COPY licenses/ /licenses/fonts/
COPY LICENSE THIRD-PARTY-NOTICES.md /licenses/
COPY shared/ /opt/druckreif/shared/
COPY spec/ /opt/druckreif/spec/
ENV PATH=/usr/local/bin HOME=/home DRUCKREIF_HOME=/opt/druckreif
WORKDIR /work
USER 65532:65532
ENTRYPOINT ["/opt/druckreif/druckreif"]

FROM typst-only AS all-backends
COPY --from=downloads /tools/bin/tectonic /usr/local/bin/
COPY --from=downloads /tools/latex-licenses/ /licenses/
# Tectonic does not start a download without them.
COPY --from=golang-program /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
ENV TECTONIC_CACHE_DIR=/opt/tectonic

# Rendering has no network, so the LaTeX packages are downloaded here.
FROM all-backends AS latex-packages
COPY --from=golang-program /program/ /opt/druckreif/
USER 0:0
RUN ["/opt/druckreif/druckreif", "doctor", "--backend", "latex"]

FROM all-backends AS all-backends-offline
# Tectonic writes its format file for the owner only, but the program does not run as root.
COPY --from=latex-packages --chmod=u=rwX,go=rX /opt/tectonic/ /opt/tectonic/

FROM typst-only AS druckreif-golang-typst
COPY --from=golang-program /licenses/ /licenses/
COPY --from=golang-program /program/ /opt/druckreif/

FROM typst-only AS druckreif-rust-typst
COPY --from=rust-program /licenses/ /licenses/
COPY --from=rust-program /program/ /opt/druckreif/

FROM all-backends-offline AS druckreif-golang
COPY --from=golang-program /licenses/ /licenses/
COPY --from=golang-program /program/ /opt/druckreif/

FROM all-backends-offline AS druckreif-rust
COPY --from=rust-program /licenses/ /licenses/
COPY --from=rust-program /program/ /opt/druckreif/
