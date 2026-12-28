package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"unicode"
)

type document struct {
	raw map[string]any
}

func readDocument(path string) (document, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return document{}, err
	}
	var raw map[string]any
	return document{raw}, json.Unmarshal(data, &raw)
}

func (d document) write(path string) error {
	data, err := json.Marshal(d.raw)
	if err != nil {
		return err
	}
	return os.WriteFile(path, data, 0o600)
}

func (d document) meta() map[string]any { return d.raw["meta"].(map[string]any) }

func (d document) setMeta(key, value string) {
	d.meta()[key] = map[string]any{"t": "MetaString", "c": value}
}

func (d document) hasMeta(key string) bool {
	value, ok := d.meta()[key]
	return ok && strings.TrimSpace(plainText(value)) != ""
}

// walk visits every tagged node in document order. The visitor returns false to skip the children.
func walk(node any, visit func(kind string, node map[string]any) bool) {
	switch value := node.(type) {
	case []any:
		for _, child := range value {
			walk(child, visit)
		}
	case map[string]any:
		if kind, ok := value["t"].(string); ok {
			if visit(kind, value) {
				walk(value["c"], visit)
			}
			return
		}
		for _, child := range value {
			walk(child, visit)
		}
	}
}

func plainText(node any) string {
	var text strings.Builder
	walk(node, func(kind string, n map[string]any) bool {
		switch kind {
		case "Str", "MetaString":
			text.WriteString(n["c"].(string))
		case "Code":
			text.WriteString(n["c"].([]any)[1].(string))
			return false
		case "Space", "SoftBreak", "LineBreak":
			text.WriteByte(' ')
		case "Note", "Math", "RawInline":
			return false
		}
		return true
	})
	return text.String()
}

func (d document) firstHeading() string {
	var title string
	walk(d.raw["blocks"], func(kind string, n map[string]any) bool {
		if kind == "Header" && title == "" {
			if content := n["c"].([]any); content[0].(float64) == 1 {
				title = plainText(content[2])
			}
		}
		return title == ""
	})
	return title
}

func (d document) importImages(root, jobDir string) error {
	imported := map[string]string{}
	var failure error
	walk(d.raw["blocks"], func(kind string, n map[string]any) bool {
		if kind != "Image" || failure != nil {
			return failure == nil
		}
		target := n["c"].([]any)[2].([]any)
		reference := target[0].(string)
		if _, done := imported[reference]; !done {
			name := ""
			if name, failure = importImage(root, reference, jobDir, len(imported)+1); failure != nil {
				return false
			}
			imported[reference] = name
		}
		target[0] = imported[reference]
		return true
	})
	return failure
}

func importImage(root, reference, jobDir string, index int) (string, error) {
	file, err := resolveImage(root, reference)
	if err != nil {
		return "", err
	}
	extension, err := imageExtension(file)
	if err != nil {
		return "", err
	}
	name := fmt.Sprintf("image-%d%s", index, extension)
	return name, copyFile(file, filepath.Join(jobDir, name))
}

type languageData struct {
	MinTokens      int                 `json:"minTokens"`
	MinHitPercent  int                 `json:"minHitPercent"`
	MinLeadPercent int                 `json:"minLeadPercent"`
	Stopwords      map[string][]string `json:"stopwords"`
}

func (d document) estimateLanguage(shared string) (string, error) {
	data, err := os.ReadFile(filepath.Join(shared, "languages.json"))
	if err != nil {
		return "", failf(exitDependency, "cannot read the language data: %w", err)
	}
	var languages languageData
	if err := json.Unmarshal(data, &languages); err != nil {
		return "", failf(exitDependency, "invalid language data: %w", err)
	}
	membership := map[string][]string{}
	for language, words := range languages.Stopwords {
		for _, word := range words {
			membership[word] = append(membership[word], language)
		}
	}
	tokens, hits := 0, map[string]int{}
	walk(d.raw["blocks"], func(kind string, n map[string]any) bool {
		switch kind {
		case "Code", "CodeBlock", "Math", "RawBlock", "RawInline":
			return false
		case "Str":
			for _, word := range strings.FieldsFunc(n["c"].(string), func(r rune) bool { return !unicode.IsLetter(r) }) {
				tokens++
				for _, language := range membership[strings.ToLower(word)] {
					hits[language]++
				}
			}
		}
		return true
	})
	best, bestHits, secondHits := "", 0, 0
	for language, count := range hits {
		if count > bestHits {
			best, bestHits, secondHits = language, count, bestHits
		} else if count > secondHits {
			secondHits = count
		}
	}
	if tokens < languages.MinTokens || bestHits*100 < tokens*languages.MinHitPercent || bestHits*100 < secondHits*languages.MinLeadPercent {
		return "", nil
	}
	return best, nil
}
