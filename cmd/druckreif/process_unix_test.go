//go:build !windows

package main

import (
	"context"
	"errors"
	"testing"
)

func TestKilledToolIsALimitError(t *testing.T) {
	_, err := runTool(context.Background(), t.TempDir(), "sh", "-c", "kill -KILL $$")
	var exit *exitError
	if !errors.As(err, &exit) || exit.code != exitLimit {
		t.Fatalf("got %v", err)
	}
}
