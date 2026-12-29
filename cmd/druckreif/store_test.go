package main

import (
	"errors"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"testing"
	"time"
)

func addResult(t *testing.T, s *store, content, password string) string {
	t.Helper()
	file := filepath.Join(t.TempDir(), "new.pdf")
	if err := os.WriteFile(file, []byte(content), 0o600); err != nil {
		t.Fatal(err)
	}
	id, _, err := s.add(file, resultName, password)
	if err != nil {
		t.Fatal(err)
	}
	return id
}

func TestADownloadSurvivesTheExpiry(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("the server is not available on Windows")
	}
	s := newStore(t.TempDir(), time.Minute)
	id := addResult(t, s, "content", "")
	file, err := s.openResult(id, "", false)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	s.sweep(time.Now().Add(2 * time.Minute))
	if data, err := io.ReadAll(file); err != nil || string(data) != "content" {
		t.Fatalf("got %q, %v", data, err)
	}
	if _, err := s.openResult(id, "", false); !errors.Is(err, errNotStored) {
		t.Fatalf("got %v", err)
	}
}

func TestSweepOnlyRemovesExpiredFilesOfTheStore(t *testing.T) {
	folder := t.TempDir()
	foreign := filepath.Join(folder, "foreign.pdf")
	if err := os.WriteFile(foreign, []byte("x"), 0o600); err != nil {
		t.Fatal(err)
	}
	s := newStore(folder, time.Minute)
	old, fresh := addResult(t, s, "old", ""), addResult(t, s, "fresh", "")
	s.files[old].expires = time.Now().Add(-time.Second)
	s.sweep(time.Now())
	if _, err := os.Stat(filepath.Join(folder, old)); !errors.Is(err, os.ErrNotExist) {
		t.Fatal("the expired file is still there")
	}
	for _, path := range []string{foreign, filepath.Join(folder, fresh, resultName)} {
		if _, err := os.Stat(path); err != nil {
			t.Fatal(err)
		}
	}
}

func TestWrongPasswordsDeleteOnlyTheirFile(t *testing.T) {
	s := newStore(t.TempDir(), time.Hour)
	id, other := addResult(t, s, "content", "a-password"), addResult(t, s, "other", "a-password")
	for range maxWrongPasswords {
		if _, err := s.openResult(id, "wrong", true); !errors.Is(err, errWrongPassword) {
			t.Fatalf("got %v", err)
		}
	}
	if _, err := s.openResult(id, "a-password", true); !errors.Is(err, errNotStored) {
		t.Fatalf("got %v", err)
	}
	file, err := s.openResult(other, "a-password", true)
	if err != nil {
		t.Fatal(err)
	}
	file.Close()
}
