package main

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
	"time"
)

const helperVariable = "DRUCKREIF_TEST_HELPER"

// TestMain lets the test program play the part of a tool that starts another program.
func TestMain(m *testing.M) {
	switch os.Getenv(helperVariable) {
	case "":
		os.Exit(m.Run())
	case "tool":
		os.Setenv(helperVariable, "child")
		if err := exec.Command(os.Args[0]).Start(); err != nil {
			os.Exit(1)
		}
		time.Sleep(30 * time.Second)
	case "child":
		if os.WriteFile("started", nil, 0o600) != nil {
			os.Exit(1)
		}
		time.Sleep(3 * time.Second)
		if os.WriteFile("survived", nil, 0o600) != nil {
			os.Exit(1)
		}
	}
}

func TestTimeoutEndsTheToolAndItsChildren(t *testing.T) {
	dir := t.TempDir()
	program, err := filepath.Abs(os.Args[0])
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv(helperVariable, "tool")
	_, err = runToolWithin(context.Background(), 1500*time.Millisecond, dir, program)
	var exit *exitError
	if !errors.As(err, &exit) || exit.code != exitLimit {
		t.Fatalf("got %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "started")); err != nil {
		t.Fatal("the child process did not start, so this test shows nothing")
	}
	time.Sleep(3 * time.Second)
	if _, err := os.Stat(filepath.Join(dir, "survived")); err == nil {
		t.Fatal("a child process outlived the timeout")
	}
}
