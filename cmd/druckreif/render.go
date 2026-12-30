package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

const (
	reader           = "gfm+attributes+implicit_figures+smart"
	fallbackLanguage = "en"
)

func render(ctx context.Context, assets string, o options) error {
	return renderWith(ctx, assets, o, false)
}

func renderWith(ctx context.Context, assets string, o options, allowDownloads bool) error {
	theme, err := loadTheme(assets, o.theme)
	if err != nil {
		return err
	}
	variables, err := themeVariables(assets, theme)
	if err != nil {
		return err
	}
	workspace, err := os.MkdirTemp("", "druckreif-")
	if err != nil {
		return failf(exitRender, "cannot create a temporary folder: %w", err)
	}
	defer os.RemoveAll(workspace)
	extractDir, jobDir := filepath.Join(workspace, "input"), filepath.Join(workspace, "job")
	for _, dir := range []string{extractDir, jobDir, filepath.Join(jobDir, "attachments")} {
		if err := os.Mkdir(dir, 0o700); err != nil {
			return failf(exitRender, "cannot prepare the job: %w", err)
		}
	}

	source, err := loadSource(o.input, extractDir)
	if err != nil {
		return err
	}
	input := bufio.NewReader(os.Stdin)
	if err := confirmOverwrite(ctx, input, o); err != nil {
		return err
	}
	doc, err := parse(ctx, assets, source.markdown, jobDir)
	if err != nil {
		return err
	}
	if err := applyMetadata(ctx, input, doc, assets, o); err != nil {
		return err
	}
	if err := doc.importImages(source.root, jobDir); err != nil {
		return err
	}
	if variables["attachments"], err = importAttachments(source.attachments, jobDir); err != nil {
		return failf(exitInput, "cannot copy attachments: %w", err)
	}
	if err := checkFonts(assets); err != nil {
		return err
	}
	pdf, err := typeset(ctx, assets, jobDir, doc, variables, o, allowDownloads)
	if err != nil {
		return err
	}
	return publish(pdf, o.output)
}

func parse(ctx context.Context, assets, markdown, jobDir string) (document, error) {
	if err := copyFile(markdown, filepath.Join(jobDir, "input.md")); err != nil {
		return document{}, failf(exitInput, "cannot read the document: %w", err)
	}
	output, err := runTool(ctx, jobDir, "pandoc", "--sandbox", "--from", reader, "--to", "json",
		"--lua-filter", filepath.Join(assets, "filters", "validate.lua"), "--output", "parsed.json", "input.md")
	if err != nil {
		if _, message, found := strings.Cut(output, "druckreif-reject: "); found {
			return document{}, failf(exitInput, "%s", strings.TrimSpace(message))
		}
		if _, exited := err.(*exec.ExitError); exited {
			return document{}, failf(exitInput, "cannot parse the document: %s", strings.TrimSpace(output))
		}
		return document{}, err
	}
	doc, err := readDocument(filepath.Join(jobDir, "parsed.json"))
	if err != nil {
		return document{}, failf(exitRender, "cannot read the parsed document: %w", err)
	}
	return doc, nil
}

func applyMetadata(ctx context.Context, input *bufio.Reader, doc document, assets string, o options) error {
	for key, value := range map[string]string{"title": o.title, "author": o.author, "date": o.date, "lang": o.lang} {
		if value != "" {
			doc.setMeta(key, value)
		}
	}
	for key, value := range map[string]string{"author": o.configAuthor, "lang": o.configLang} {
		if value != "" && !doc.hasMeta(key) {
			doc.setMeta(key, value)
		}
	}
	if !doc.hasMeta("lang") {
		language, err := doc.estimateLanguage(assets)
		if err != nil {
			return err
		}
		if language != "" {
			o.notice(fmt.Sprintf("language estimated as %s, use --lang to override", language))
		} else {
			language = fallbackLanguage
			o.notice(fmt.Sprintf("language not recognized, using %s, use --lang to override", language))
		}
		doc.setMeta("lang", language)
	}
	if o.interactive {
		for _, key := range []string{"title", "author", "date", "lang"} {
			answer, err := ask(ctx, input, key, strings.TrimSpace(plainText(doc.meta()[key])))
			if err != nil {
				return failf(exitUsage, "cannot read the answer: %w", err)
			}
			if answer != "" && answer != strings.TrimSpace(plainText(doc.meta()[key])) {
				doc.setMeta(key, answer)
			}
		}
	}
	if doc.hasMeta("lang") {
		if language := plainText(doc.meta()["lang"]); !languageTag.MatchString(language) {
			return failf(exitInput, "invalid language tag: %q", language)
		}
	}
	if o.toc {
		doc.meta()["toc"] = map[string]any{"t": "MetaBool", "c": true}
	}
	if heading := doc.firstHeading(); heading != "" && !doc.hasMeta("title") {
		doc.setMeta("pdftitle", heading)
	}
	return nil
}

func importAttachments(files []string, jobDir string) ([]map[string]any, error) {
	var attachments []map[string]any
	for index, file := range files {
		name := filepath.Base(file)
		if err := copyFile(file, filepath.Join(jobDir, "attachments", name)); err != nil {
			return nil, err
		}
		attachments = append(attachments, map[string]any{"index": fmt.Sprint(index), "name": name, "path": "attachments/" + name})
	}
	return attachments, nil
}

func typeset(ctx context.Context, assets, jobDir string, doc document, variables map[string]any, o options, allowDownloads bool) (string, error) {
	format, extension, highlighting := "typst", "typ", "idiomatic"
	if o.backend == "latex" {
		format, extension, highlighting = "latex", "tex", filepath.Join(assets, "highlighting", "druckreif.theme")
	}
	if err := copyFile(filepath.Join(assets, "highlighting", "druckreif.tmTheme"), filepath.Join(jobDir, "druckreif.tmTheme")); err != nil {
		return "", failf(exitDependency, "cannot read the highlighting theme: %w", err)
	}
	defaults, err := json.Marshal(map[string]any{"variables": variables})
	if err != nil {
		return "", failf(exitRender, "cannot encode the theme: %w", err)
	}
	if err := os.WriteFile(filepath.Join(jobDir, "defaults.yaml"), defaults, 0o600); err != nil {
		return "", failf(exitRender, "cannot write the theme: %w", err)
	}
	if err := doc.write(filepath.Join(jobDir, "document.json")); err != nil {
		return "", failf(exitRender, "cannot write the document: %w", err)
	}
	main := "main." + extension
	output, err := runTool(ctx, jobDir, "pandoc", "--eol", "lf", "--from", "json", "--to", format, "--defaults", "defaults.yaml",
		"--lua-filter", filepath.Join(assets, "filters", "render.lua"), "--syntax-highlighting", highlighting,
		"--template", filepath.Join(assets, "templates", "druckreif."+extension), "--output", main, "document.json")
	if err != nil {
		return "", toolFailure("pandoc", output, err)
	}
	pdf := filepath.Join(jobDir, "main.pdf")
	if o.backend == "typst" {
		output, err = runTool(ctx, jobDir, "typst", "compile", "--root", ".", "--font-path", filepath.Join(assets, "fonts"), "--ignore-system-fonts", main, "main.pdf")
		return pdf, toolFailure("typst", output, err)
	}
	// The LaTeX template only knows fonts below the document.
	if err := os.Symlink(filepath.Join(assets, "fonts"), filepath.Join(jobDir, "fonts")); err != nil {
		return "", failf(exitRender, "cannot link the fonts: %w", err)
	}
	args := []string{"-X", "compile", "--untrusted"}
	if !allowDownloads {
		args = append(args, "--only-cached")
	}
	output, err = runTool(ctx, jobDir, "tectonic", append(args, main)...)
	for line := range strings.Lines(output) {
		if strings.Contains(line, "could not represent character") {
			o.notice(strings.TrimSpace(line))
		}
	}
	if err != nil && !allowDownloads && missingPackage(output) {
		return "", failf(exitDependency, "LaTeX packages are missing, run: druckreif doctor")
	}
	if err != nil {
		output = errorLines(output)
	}
	return pdf, toolFailure("tectonic", output, err)
}

func missingPackage(output string) bool {
	return strings.Contains(output, "failed to open input file") || strings.Contains(output, ".sty' not found") || strings.Contains(output, ".cls' not found")
}

func errorLines(output string) string {
	var kept strings.Builder
	for line := range strings.Lines(output) {
		if strings.HasPrefix(line, "error:") || strings.HasPrefix(line, "!") || strings.HasPrefix(line, "l.") {
			kept.WriteString(line)
		}
	}
	if kept.Len() == 0 {
		return output
	}
	return kept.String()
}

func toolFailure(name, output string, err error) error {
	if err == nil {
		return nil
	}
	if _, exited := err.(*exec.ExitError); !exited {
		return err
	}
	const maxDetail = 4000
	return failf(exitRender, "%s failed: %s", name, strings.TrimSpace(output[max(0, len(output)-maxDetail):]))
}

func publish(pdf, output string) error {
	partial, err := os.CreateTemp(filepath.Dir(output), ".druckreif-*.pdf")
	if err != nil {
		return failf(exitUsage, "cannot write the output: %w", err)
	}
	partial.Close()
	if err := copyFile(pdf, partial.Name()); err == nil {
		if err = os.Chmod(partial.Name(), 0o644); err == nil {
			err = os.Rename(partial.Name(), output)
		}
		if err == nil {
			return nil
		}
	}
	os.Remove(partial.Name())
	return failf(exitUsage, "cannot write the output: %s", output)
}
