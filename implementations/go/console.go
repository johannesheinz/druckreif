package main

import (
	"io"
	"os"
	"strings"
	"unicode"
)

var stderr io.Writer = printableWriter{os.Stderr}

// Messages can quote the document, and control characters could rewrite the user's terminal.
type printableWriter struct{ target io.Writer }

func (w printableWriter) Write(message []byte) (int, error) {
	if _, err := io.WriteString(w.target, printable(string(message))); err != nil {
		return 0, err
	}
	return len(message), nil
}

func printable(text string) string {
	return strings.Map(func(r rune) rune {
		if unicode.IsControl(r) && r != '\n' && r != '\t' {
			return unicode.ReplacementChar
		}
		return r
	}, text)
}
