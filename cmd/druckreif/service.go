package main

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
)

const maxWaiting = 4

var errBusy = errors.New("too many documents are waiting, try again later")

// renderer is what the HTTP API and the MCP servers share.
type renderer struct {
	assets     string
	allowLatex bool
	places     chan struct{}
	slots      chan struct{}
}

func newRenderer(assets string, parallel int, allowLatex bool) *renderer {
	return &renderer{
		assets: assets, allowLatex: allowLatex,
		places: make(chan struct{}, parallel+maxWaiting), slots: make(chan struct{}, parallel),
	}
}

// enter reserves a place in the queue, before an upload uses any space.
func (r *renderer) enter() (leave func(), err error) {
	select {
	case r.places <- struct{}{}:
		return sync.OnceFunc(func() { <-r.places }), nil
	default:
		return nil, errBusy
	}
}

func (r *renderer) check(o options) error {
	if err := o.validate(); err != nil {
		return err
	}
	if o.backend == "latex" && !r.allowLatex {
		return failf(exitUsage, "LaTeX is not enabled, start druckreif with --allow-latex")
	}
	return nil
}

func (r *renderer) render(ctx context.Context, o options) ([]string, error) {
	select {
	case r.slots <- struct{}{}:
	case <-ctx.Done():
		return nil, ctx.Err()
	}
	defer func() { <-r.slots }()
	notices := []string{}
	o.notices = &notices
	err := render(ctx, r.assets, o)
	return notices, err
}

type themeInfo struct {
	Name        string `json:"name"`
	Description string `json:"description"`
}

func listThemes(assets string) ([]themeInfo, error) {
	files, err := filepath.Glob(filepath.Join(assets, "themes", "*.json"))
	if err != nil {
		return nil, failf(exitDependency, "cannot list the themes: %w", err)
	}
	themes := []themeInfo{}
	for _, file := range files {
		data, err := os.ReadFile(file)
		if err != nil {
			return nil, failf(exitDependency, "cannot read a theme: %w", err)
		}
		var theme themeInfo
		if err := json.Unmarshal(data, &theme); err != nil {
			return nil, failf(exitDependency, "cannot read a theme: %w", err)
		}
		themes = append(themes, theme)
	}
	return themes, nil
}

var temporaryPath = regexp.MustCompile(`[^\s"']*/druckreif-((request|store|text)-)?\d+/`)

// publicMessage removes control characters and the paths of temporary folders.
func publicMessage(err error) string {
	return printable(temporaryPath.ReplaceAllString(strings.TrimSpace(err.Error()), ""))
}
