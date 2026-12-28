package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"regexp"
	"strings"

	"github.com/santhosh-tekuri/jsonschema/v6"
)

var builtInTheme = regexp.MustCompile("^[a-z0-9-]+$")

func loadTheme(shared, name string) (map[string]any, error) {
	path := name
	if builtInTheme.MatchString(name) {
		path = filepath.Join(shared, "themes", name+".json")
	}
	file, err := os.Open(path)
	if err != nil {
		return nil, failf(exitTheme, "unknown theme %q", name)
	}
	defer file.Close()
	document, err := jsonschema.UnmarshalJSON(file)
	if err != nil {
		return nil, failf(exitTheme, "theme is not valid JSON: %w", err)
	}
	schema, err := jsonschema.NewCompiler().Compile(filepath.Join(shared, "..", "spec", "theme.schema.json"))
	if err != nil {
		return nil, failf(exitDependency, "cannot load the theme schema: %w", err)
	}
	if err := schema.Validate(document); err != nil {
		return nil, failf(exitTheme, "invalid theme: %w", err)
	}
	return document.(map[string]any), nil
}

func themeVariables(shared string, theme map[string]any) (map[string]any, error) {
	page := theme["page"].(map[string]any)
	if name, ok := page["size"].(string); ok {
		data, err := os.ReadFile(filepath.Join(shared, "page-sizes.json"))
		if err != nil {
			return nil, failf(exitDependency, "cannot read page sizes: %w", err)
		}
		var sizes map[string]map[string]string
		if err := json.Unmarshal(data, &sizes); err != nil {
			return nil, failf(exitDependency, "invalid page sizes: %w", err)
		}
		page["width"], page["height"] = sizes[name]["width"], sizes[name]["height"]
	} else {
		size := page["size"].(map[string]any)
		page["width"], page["height"] = size["width"], size["height"]
	}
	colors := theme["colors"].(map[string]any)
	for key, value := range colors {
		colors[key] = strings.TrimPrefix(value.(string), "#")
	}
	code := theme["code"].(map[string]any)
	code["background"] = strings.TrimPrefix(code["background"].(string), "#")
	stems := map[string]any{}
	for role, family := range theme["fonts"].(map[string]any) {
		stems[role] = strings.ReplaceAll(family.(string), " ", "")
	}
	return map[string]any{"theme": theme, "fontstem": stems}, nil
}
