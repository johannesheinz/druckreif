package main

import (
	"strings"
	"testing"
)

func TestPrintableReplacesControlCharacters(t *testing.T) {
	mark := string(rune(0xFFFD))
	got := printable("a\x1b[31m" + string(rune(0x9B)) + "\r\a\x7f\tb\nc")
	if want := "a" + mark + "[31m" + strings.Repeat(mark, 4) + "\tb\nc"; got != want {
		t.Fatalf("got %q, want %q", got, want)
	}
}
