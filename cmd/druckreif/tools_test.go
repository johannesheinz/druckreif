package main

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestTimeoutKillsTheToolAndItsChildren(t *testing.T) {
	dir := t.TempDir()
	ctx, cancel := context.WithTimeout(context.Background(), 200*time.Millisecond)
	defer cancel()
	if _, err := runTool(ctx, dir, "sh", "-c", "(sleep 1; touch survivor) & sleep 30"); err == nil {
		t.Fatal("expected an error")
	}
	time.Sleep(1500 * time.Millisecond)
	if _, err := os.Stat(filepath.Join(dir, "survivor")); err == nil {
		t.Fatal("a child process outlived the timeout")
	}
}

func TestKilledToolIsALimitError(t *testing.T) {
	_, err := runTool(context.Background(), t.TempDir(), "sh", "-c", "kill -KILL $$")
	var exit *exitError
	if !errors.As(err, &exit) || exit.code != exitLimit {
		t.Fatalf("got %v", err)
	}
}

func TestErrorLinesKeepAnUnknownFailure(t *testing.T) {
	if got := errorLines("note: x\nerror: bad\n"); got != "error: bad\n" {
		t.Fatalf("got %q", got)
	}
	if got := errorLines("thread panicked\n"); got != "thread panicked\n" {
		t.Fatalf("got %q", got)
	}
}

func TestToolTimeoutIsALimitError(t *testing.T) {
	_, err := runToolWithin(context.Background(), 100*time.Millisecond, t.TempDir(), "sleep", "10")
	var exit *exitError
	if !errors.As(err, &exit) || exit.code != exitLimit {
		t.Fatalf("got %v", err)
	}
}
