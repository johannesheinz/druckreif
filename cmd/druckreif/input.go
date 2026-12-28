package main

import (
	"archive/zip"
	"errors"
	"io"
	"io/fs"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"unicode/utf8"
)

const (
	maxInputBytes    = 50 << 20
	maxExpandedBytes = 200 << 20
	maxArchiveFiles  = 1000
)

type source struct {
	markdown    string
	root        string
	attachments []string
}

func loadSource(input, extractDir string) (source, error) {
	info, err := os.Stat(input)
	if err != nil {
		return source{}, failf(exitInput, "cannot read the input: %w", err)
	}
	if !info.Mode().IsRegular() {
		return source{}, failf(exitInput, "input is not a regular file: %s", input)
	}
	if info.Size() > maxInputBytes {
		return source{}, failf(exitLimit, "input is larger than %d MiB", maxInputBytes>>20)
	}
	switch strings.ToLower(filepath.Ext(input)) {
	case ".md", ".markdown", ".txt":
		return source{markdown: input, root: filepath.Dir(input)}, nil
	case ".zip":
		if err := extract(input, extractDir); err != nil {
			return source{}, err
		}
		return locateDocument(extractDir)
	}
	return source{}, failf(exitInput, "input must be a .md, .markdown, .txt or .zip file: %s", input)
}

func extract(archive, target string) error {
	reader, err := zip.OpenReader(archive)
	if err != nil && !errors.Is(err, zip.ErrInsecurePath) {
		return failf(exitInput, "invalid ZIP archive: %w", err)
	}
	defer reader.Close()
	if len(reader.File) > maxArchiveFiles {
		return failf(exitLimit, "archive has more than %d entries", maxArchiveFiles)
	}
	seen := map[string]bool{}
	remaining := int64(maxExpandedBytes)
	for _, entry := range reader.File {
		name := entry.Name
		if !filepath.IsLocal(name) || slices.Contains(strings.Split(name, "/"), "..") || strings.ContainsAny(name, "\\:\x00") || !utf8.ValidString(name) {
			return failf(exitInput, "unsafe path in archive: %q", name)
		}
		mode := entry.Mode()
		if mode.IsDir() {
			continue
		}
		if !mode.IsRegular() {
			return failf(exitInput, "archive entry is not a regular file: %q", name)
		}
		if entry.Flags&1 != 0 {
			return failf(exitInput, "encrypted archives are not supported")
		}
		key := strings.ToLower(path.Clean(name))
		if seen[key] {
			return failf(exitInput, "duplicate archive entry: %q", name)
		}
		seen[key] = true
		written, err := extractEntry(entry, filepath.Join(target, filepath.FromSlash(name)), remaining)
		if err != nil {
			return err
		}
		remaining -= written
	}
	return nil
}

func extractEntry(entry *zip.File, target string, limit int64) (int64, error) {
	if err := os.MkdirAll(filepath.Dir(target), 0o700); err != nil {
		return 0, failf(exitInput, "cannot extract %q: %w", entry.Name, err)
	}
	reader, err := entry.Open()
	if err != nil {
		return 0, failf(exitInput, "cannot extract %q: %w", entry.Name, err)
	}
	defer reader.Close()
	file, err := os.OpenFile(target, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		return 0, failf(exitInput, "cannot extract %q: %w", entry.Name, err)
	}
	written, err := io.Copy(file, io.LimitReader(reader, limit+1))
	if err = errors.Join(err, file.Close()); err != nil {
		return 0, failf(exitInput, "cannot extract %q: %w", entry.Name, err)
	}
	if written > limit {
		return 0, failf(exitLimit, "archive expands to more than %d MiB", maxExpandedBytes>>20)
	}
	return written, nil
}

var attachmentName = regexp.MustCompile("^[A-Za-z0-9][A-Za-z0-9 ._-]*$")

func locateDocument(root string) (source, error) {
	result := source{root: root}
	entries, err := os.ReadDir(root)
	if err != nil {
		return result, failf(exitInput, "cannot read the archive: %w", err)
	}
	var candidates []string
	for _, entry := range entries {
		if !entry.IsDir() && strings.EqualFold(filepath.Ext(entry.Name()), ".md") {
			candidates = append(candidates, entry.Name())
		}
	}
	switch {
	case slices.Contains(candidates, "document.md"):
		result.markdown = filepath.Join(root, "document.md")
	case len(candidates) == 1:
		result.markdown = filepath.Join(root, candidates[0])
	default:
		return result, failf(exitInput, "archive needs document.md or exactly one .md file in its root, found %d", len(candidates))
	}
	dir := filepath.Join(root, "attachments")
	err = filepath.WalkDir(dir, func(file string, entry fs.DirEntry, err error) error {
		if errors.Is(err, fs.ErrNotExist) && file == dir {
			return filepath.SkipDir
		}
		if err != nil || entry.IsDir() {
			return err
		}
		if !attachmentName.MatchString(entry.Name()) {
			return failf(exitInput, "attachment name is not supported: %q", entry.Name())
		}
		if slices.ContainsFunc(result.attachments, func(other string) bool { return strings.EqualFold(filepath.Base(other), entry.Name()) }) {
			return failf(exitInput, "attachment name is used twice: %q", entry.Name())
		}
		result.attachments = append(result.attachments, file)
		return nil
	})
	return result, err
}

func resolveImage(root, reference string) (string, error) {
	decoded, err := url.PathUnescape(reference)
	if err != nil {
		return "", failf(exitInput, "invalid image path: %q", reference)
	}
	local := filepath.FromSlash(decoded)
	if !filepath.IsLocal(local) {
		return "", failf(exitInput, "image path leaves the document folder: %q", reference)
	}
	realRoot, err := filepath.EvalSymlinks(root)
	if err != nil {
		return "", failf(exitInput, "cannot resolve the document folder: %w", err)
	}
	resolved, err := filepath.EvalSymlinks(filepath.Join(realRoot, local))
	if err != nil {
		return "", failf(exitInput, "image not found: %q", reference)
	}
	relative, err := filepath.Rel(realRoot, resolved)
	if err != nil || !filepath.IsLocal(relative) {
		return "", failf(exitInput, "image path leaves the document folder: %q", reference)
	}
	return resolved, nil
}

func imageExtension(file string) (string, error) {
	handle, err := os.Open(file)
	if err != nil {
		return "", failf(exitInput, "cannot read image: %w", err)
	}
	defer handle.Close()
	header := make([]byte, 8)
	if _, err := io.ReadFull(handle, header); err != nil {
		return "", failf(exitInput, "cannot read image %q: %w", filepath.Base(file), err)
	}
	switch {
	case string(header) == "\x89PNG\r\n\x1a\n":
		return ".png", nil
	case string(header[:3]) == "\xff\xd8\xff":
		return ".jpg", nil
	}
	return "", failf(exitInput, "image is not PNG or JPEG: %q", filepath.Base(file))
}

func copyFile(from, to string) error {
	in, err := os.Open(from)
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.OpenFile(to, os.O_CREATE|os.O_TRUNC|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	_, err = io.Copy(out, in)
	return errors.Join(err, out.Close())
}
