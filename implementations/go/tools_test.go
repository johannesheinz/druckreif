package main

import (
	"context"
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
