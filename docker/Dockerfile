# syntax=docker/dockerfile:1
# Build it from the repository root: make docker

FROM --platform=$BUILDPLATFORM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS downloads
WORKDIR /src
RUN mkdir -p /root-folders/tmp /root-folders/work /root-folders/home && chmod 1777 /root-folders/tmp
COPY tools/fetch_fonts.py tools/
COPY assets/fonts.json assets/
RUN python3 tools/fetch_fonts.py
COPY docker/fetch_tools.py docker/tools.json docker/
ARG TARGETARCH
RUN python3 docker/fetch_tools.py "$TARGETARCH" /tools

FROM --platform=$BUILDPLATFORM golang:1.27.5-alpine@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa AS program
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ cmd/
ARG TARGETARCH
ARG VERSION=dev
RUN CGO_ENABLED=0 GOOS=linux GOARCH="$TARGETARCH" go build -trimpath -ldflags="-s -w -X main.version=$VERSION" -o /program/druckreif ./cmd/druckreif
COPY docker/collect_licenses.sh /
RUN sh /collect_licenses.sh /licenses/go-packages

# All programs are static, so the image needs no system files, no shell and no package manager.
# LaTeX is left out on purpose: Tectonic contains an old PNG library with known vulnerabilities.
FROM scratch
ARG VERSION=dev
LABEL org.opencontainers.image.title="druckreif" \
      org.opencontainers.image.description="Turns Markdown into print-quality PDFs" \
      org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.licenses="MIT AND GPL-2.0-or-later AND Apache-2.0 AND OFL-1.1"
COPY --from=downloads /root-folders/ /
COPY --from=downloads /tools/bin/ /usr/local/bin/
COPY --from=downloads /src/assets/fonts/ /opt/druckreif/assets/fonts/
COPY --from=downloads /tools/licenses/ /licenses/
COPY docker/licenses/ /licenses/
COPY licenses/ /licenses/fonts/
COPY LICENSE THIRD-PARTY-NOTICES.md /licenses/
COPY --from=program /licenses/ /licenses/
COPY assets/ /opt/druckreif/assets/
COPY --from=program /program/ /opt/druckreif/
ENV PATH=/usr/local/bin HOME=/home DRUCKREIF_HOME=/opt/druckreif
WORKDIR /work
USER 65532:65532
ENTRYPOINT ["/opt/druckreif/druckreif"]
