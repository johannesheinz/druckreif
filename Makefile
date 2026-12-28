PROGRAM = build/druckreif

.PHONY: help setup build test docker docker-test samples scan clean

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z-]+:.*## /{printf "make %-12s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Download the fonts, build the program and check the tools
	python3 tools/fetch_fonts.py
	@$(MAKE) build
	$(PROGRAM) doctor --backend typst

build: ## Build the program: build/druckreif
	go build -o $(PROGRAM) ./cmd/druckreif

test: build ## Run all tests except Docker (needs Tectonic, Poppler and qpdf)
	@test -z "$$(gofmt -l cmd)" || { echo "run gofmt -w cmd"; exit 1; }
	go vet ./...
	go test ./...
	python3 tests/cli.py $(PROGRAM)
	python3 tests/servers.py $(PROGRAM)

docker: ## Build the Docker image druckreif
	docker build --file docker/Dockerfile --tag druckreif .

docker-test: docker ## Test the Docker image
	python3 tests/docker.py

samples: build ## Render sample PDFs to build/samples and the pictures in docs/themes
	python3 tools/samples/build.py $(PROGRAM)

scan: docker ## List the contents of the Docker image and its known vulnerabilities
	python3 tools/scan.py

clean: ## Delete everything in build
	rm -rf build
