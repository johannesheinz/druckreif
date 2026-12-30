package main

import (
	"archive/zip"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestPathsOnOtherServersAreNotOpened(t *testing.T) {
	folder := t.TempDir()
	for _, path := range []string{`\\192.0.2.1\share\a.md`, `//192.0.2.1/share/a.md`, `\\?\UNC\192.0.2.1\share\a.md`, `\\.\pipe\a.md`} {
		start := time.Now()
		if _, err := inside(folder, path); err == nil {
			t.Errorf("%s is accepted", path)
		}
		if waited := time.Since(start); waited > 100*time.Millisecond {
			t.Errorf("%s was opened, it took %s", path, waited)
		}
	}
}

func TestImagesStayInTheDocumentFolder(t *testing.T) {
	folder := t.TempDir()
	if err := os.WriteFile(filepath.Join(folder, "a.png"), nil, 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := resolveImage(folder, "a.png"); err != nil {
		t.Fatalf("a normal image is rejected: %v", err)
	}
	for _, reference := range []string{
		`C:\a.png`, "C:/a.png", "C:a.png", `..\a.png`, "..%5Ca.png", `\a.png`, "/a.png", `\\192.0.2.1\share\a.png`,
		"%5C%5C192.0.2.1%5Cshare%5Ca.png", "a.png:stream", "a.png::$DATA", "CON", "con", "sub/NUL", "COM1", "CONIN$",
	} {
		if _, err := resolveImage(folder, reference); err == nil || !strings.Contains(err.Error(), "leaves the document folder") {
			t.Errorf("%s: got %v", reference, err)
		}
	}
}

func TestArchivesWithWindowsPathsAreRejected(t *testing.T) {
	for _, name := range []string{"C:/a.md", "C:a.md", `..\a.md`, `sub\a.md`, "a.md:stream", "CON", "sub/nul", "LPT1", "//192.0.2.1/share/a.md"} {
		folder := t.TempDir()
		archive, target := filepath.Join(folder, "a.zip"), filepath.Join(folder, "target")
		file, err := os.Create(archive)
		if err != nil {
			t.Fatal(err)
		}
		writer := zip.NewWriter(file)
		if _, err := writer.Create(name); err != nil {
			t.Fatal(err)
		}
		if err := writer.Close(); err != nil {
			t.Fatal(err)
		}
		if err := file.Close(); err != nil {
			t.Fatal(err)
		}
		if err := extract(archive, target); err == nil || !strings.Contains(err.Error(), "unsafe path") {
			t.Errorf("%s: got %v", name, err)
		}
		if _, err := os.Stat(target); err == nil {
			t.Errorf("%s: something was unpacked", name)
		}
	}
}
