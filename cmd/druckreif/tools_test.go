package main

import "testing"

func TestErrorLinesKeepAnUnknownFailure(t *testing.T) {
	if got := errorLines("note: x\nerror: bad\n"); got != "error: bad\n" {
		t.Fatalf("got %q", got)
	}
	if got := errorLines("thread panicked\n"); got != "thread panicked\n" {
		t.Fatalf("got %q", got)
	}
}
