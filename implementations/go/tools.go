package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

const (
	toolTimeout = 2 * time.Minute
	// The first run downloads several hundred LaTeX files one by one.
	warmupTimeout = 15 * time.Minute
)

func findShared() (string, error) {
	start := os.Getenv("DRUCKREIF_HOME")
	if start == "" {
		executable, err := os.Executable()
		if err != nil {
			return "", failf(exitDependency, "cannot find the program folder: %w", err)
		}
		if start, err = filepath.EvalSymlinks(executable); err != nil {
			return "", failf(exitDependency, "cannot find the program folder: %w", err)
		}
	}
	start, err := filepath.Abs(start)
	if err != nil {
		return "", failf(exitDependency, "cannot find the shared folder: %w", err)
	}
	for dir := start; ; dir = filepath.Dir(dir) {
		if _, err := os.Stat(filepath.Join(dir, "shared", "templates", "druckreif.typ")); err == nil {
			return filepath.Join(dir, "shared"), nil
		}
		if dir == filepath.Dir(dir) {
			break
		}
	}
	return "", failf(exitDependency, "cannot find the shared folder, set DRUCKREIF_HOME to the repository")
}

func runTool(ctx context.Context, dir, name string, args ...string) (string, error) {
	return runToolWithin(ctx, toolTimeout, dir, name, args...)
}

func runToolWithin(ctx context.Context, timeout time.Duration, dir, name string, args ...string) (string, error) {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()
	command := exec.CommandContext(ctx, name, args...)
	command.Dir = dir
	command.WaitDelay = 2 * time.Second
	command.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	command.Cancel = func() error { return syscall.Kill(-command.Process.Pid, syscall.SIGKILL) }
	var output bytes.Buffer
	command.Stdout, command.Stderr = &output, &output
	err := command.Run()
	switch {
	case errors.Is(err, exec.ErrNotFound):
		return "", failf(exitDependency, "%s is not installed", name)
	case errors.Is(ctx.Err(), context.DeadlineExceeded):
		return output.String(), failf(exitLimit, "%s took longer than %s", name, timeout)
	case ctx.Err() == nil && wasKilled(err):
		return output.String(), failf(exitLimit, "%s was killed, probably because it ran out of memory", name)
	}
	return output.String(), err
}

func wasKilled(err error) bool {
	var exit *exec.ExitError
	if !errors.As(err, &exit) {
		return false
	}
	status, ok := exit.Sys().(syscall.WaitStatus)
	return ok && status.Signaled() && status.Signal() == syscall.SIGKILL
}

var pinnedVersions = []struct{ tool, version, backend string }{
	{"pandoc", "3.15", ""}, {"typst", "0.15.1", "typst"}, {"tectonic", "0.17.0", "latex"},
}

func checkFonts(shared string) error {
	content, err := os.ReadFile(filepath.Join(shared, "fonts.json"))
	if err != nil {
		return failf(exitDependency, "cannot read the font list: %w", err)
	}
	var sources []struct {
		Files []struct{ File string }
	}
	if err := json.Unmarshal(content, &sources); err != nil {
		return failf(exitDependency, "cannot read the font list: %w", err)
	}
	for _, source := range sources {
		for _, font := range source.Files {
			if _, err := os.Stat(filepath.Join(shared, "fonts", font.File)); err != nil {
				return failf(exitDependency, "the font %s is missing, run: python3 scripts/fetch_fonts.py", font.File)
			}
		}
	}
	return nil
}

// checkTools checks what the backend needs, or everything if the backend is empty.
func checkTools(ctx context.Context, shared, backend string, report func(string)) error {
	var problems []error
	if err := checkFonts(shared); err != nil {
		problems = append(problems, err)
	} else {
		report("ok fonts")
	}
	for _, pinned := range pinnedVersions {
		if backend != "" && pinned.backend != "" && pinned.backend != backend {
			continue
		}
		output, err := runTool(ctx, "", pinned.tool, "--version")
		fields := strings.Fields(output)
		switch {
		case err != nil:
			problems = append(problems, err)
		case len(fields) < 2 || fields[1] != pinned.version:
			problems = append(problems, fmt.Errorf("%s must be version %s", pinned.tool, pinned.version))
		default:
			report("ok " + pinned.tool + " " + pinned.version)
		}
	}
	if len(problems) > 0 {
		return failf(exitDependency, "%w", errors.Join(problems...))
	}
	return nil
}

func doctor(ctx context.Context, shared, backend string) error {
	if err := checkTools(ctx, shared, backend, func(line string) { fmt.Println(line) }); err != nil {
		return err
	}
	if backend == "typst" {
		return nil
	}
	return warmTectonic(ctx, shared)
}

// warmTectonic downloads the LaTeX packages once, so that rendering can run offline.
func warmTectonic(ctx context.Context, shared string) error {
	probe, err := os.MkdirTemp("", "druckreif-doctor-")
	if err != nil {
		return failf(exitDependency, "cannot create a temporary folder: %w", err)
	}
	defer os.RemoveAll(probe)
	markdown := filepath.Join(probe, "probe.md")
	if err := os.WriteFile(markdown, []byte(probeDocument), 0o600); err != nil {
		return failf(exitDependency, "cannot write the probe: %w", err)
	}
	if err := copyFile(filepath.Join(shared, "templates", "warmup.tex"), filepath.Join(probe, "warmup.tex")); err != nil {
		return failf(exitDependency, "cannot copy the warm-up file: %w", err)
	}
	output, err := runToolWithin(ctx, warmupTimeout, probe, "tectonic", "-X", "compile", "--untrusted", "warmup.tex")
	var failure *exitError
	if errors.As(err, &failure) {
		return err
	}
	if err != nil {
		return failf(exitDependency, "LaTeX warm-up failed: %s", errorLines(output))
	}
	for _, language := range []string{"en", "de", "fr", "es", "it", "pt", "nl", "sv", "da", "nb", "ru", "ja", "zh"} {
		o := options{input: markdown, output: filepath.Join(probe, language+".pdf"), theme: "academic", backend: "latex", lang: language, toc: true}
		if err := renderWith(ctx, shared, o, true); err != nil {
			return failf(exitDependency, "LaTeX probe for %s failed: %w", language, err)
		}
	}
	fmt.Println("ok LaTeX packages are cached")
	return nil
}

const probeDocument = "# Probe\n\n## Two\n\n中文 日本語です 😀 Text *italic* **bold** `code` ~~old~~ $\\mathbb{R} \\to \\mathcal{F}$ [link](https://example.org).[^1]\n\n" +
	"[^1]: Note.\n\n| a | b |\n|---|--:|\n| 1 | 2 |\n\n```go\nfunc main() {}\n```\n\n> [!NOTE]\n> Alert\n\n> Quote\n\n- [x] done\n\n$$\\begin{pmatrix} a & b \\end{pmatrix}$$\n"
