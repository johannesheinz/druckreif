PROGRAM = build/druckreif
VERSION ?= dev

.PHONY: help setup build test docker docker-test samples licenses scan release-files clean

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z-]+:.*## /{printf "make %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Download the fonts, build the program and check the tools
	python3 tools/fetch_fonts.py
	@$(MAKE) build
	$(PROGRAM) doctor --backend typst

build: ## Build the program: build/druckreif
	go build -ldflags "-X main.version=$(VERSION)" -o $(PROGRAM) ./cmd/druckreif

test: build ## Run all tests except Docker (needs Tectonic, Poppler and qpdf)
	@test -z "$$(gofmt -l cmd)" || { echo "run gofmt -w cmd"; exit 1; }
	python3 tools/update_pins.py --check
	go vet ./...
	go test ./...
	python3 tests/cli.py $(PROGRAM)
	python3 tests/servers.py $(PROGRAM)

docker: ## Build the Docker image druckreif
	docker build --file docker/Dockerfile --build-arg VERSION=$(VERSION) --tag druckreif .

docker-test: docker ## Test the Docker image
	python3 tests/docker.py

samples: build ## Render sample PDFs to build/samples and the pictures in docs/themes
	python3 tools/samples/build.py $(PROGRAM)

licenses: ## Collect the libraries of Pandoc and Typst after an update
	python3 tools/libraries.py

scan: ## List the contents of the Docker images and their known vulnerabilities
	docker build --file docker/Dockerfile --build-arg VERSION=$(VERSION) --platform linux/amd64 --tag druckreif:amd64 .
	docker build --file docker/Dockerfile --build-arg VERSION=$(VERSION) --platform linux/arm64 --tag druckreif:arm64 .
	python3 tools/scan.py druckreif:amd64 druckreif:arm64

release-files: ## Pack the program for every platform: make release-files VERSION=1.0.0
	python3 tools/build_release.py $(VERSION)

clean: ## Delete everything in build
	rm -rf build
