package main

import (
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func documentWithImages(references ...string) document {
	var blocks []any
	for _, reference := range references {
		target := []any{reference, ""}
		blocks = append(blocks, map[string]any{"t": "Image", "c": []any{[]any{"", []any{}, []any{}}, []any{}, target}})
	}
	return document{map[string]any{"blocks": blocks}}
}

func importedNames(d document) []string {
	var names []string
	walk(d.raw["blocks"], func(_ string, n map[string]any) bool {
		names = append(names, n["c"].([]any)[2].([]any)[0].(string))
		return true
	})
	return names
}

func TestAnImageIsCopiedOnceForAllSpellingsOfItsPath(t *testing.T) {
	root, jobDir := t.TempDir(), t.TempDir()
	if err := os.Mkdir(filepath.Join(root, "images"), 0o700); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"a.png", "b.png"} {
		if err := os.WriteFile(filepath.Join(root, "images", name), []byte("\x89PNG\r\n\x1a\n"+name), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	spellings := []string{"images/a.png", "./images/a.png", "images//a.png", "images/../images/a.png", "images/%61.png"}
	// Windows only lets some users create links.
	if runtime.GOOS != "windows" {
		if err := os.Symlink("a.png", filepath.Join(root, "images", "link.png")); err != nil {
			t.Fatal(err)
		}
		spellings = append(spellings, "images/link.png")
	}
	if _, err := os.Stat(filepath.Join(root, "images", "A.PNG")); err == nil {
		spellings = append(spellings, "images/A.PNG", "IMAGES/a.png")
	}
	d := documentWithImages(append(spellings, "images/b.png")...)
	if err := d.importImages(root, jobDir); err != nil {
		t.Fatal(err)
	}
	want := strings.Repeat("image-1.png ", len(spellings)) + "image-2.png"
	if got := strings.Join(importedNames(d), " "); got != want {
		t.Errorf("the images are %s instead of %s", got, want)
	}
	files, err := os.ReadDir(jobDir)
	if err != nil {
		t.Fatal(err)
	}
	if len(files) != 2 {
		t.Errorf("%d files were copied instead of 2", len(files))
	}
}
