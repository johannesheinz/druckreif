package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type renderArguments struct {
	Theme   string `json:"theme,omitempty" jsonschema:"name of a theme from list_themes, modern if absent"`
	Backend string `json:"backend,omitempty" jsonschema:"typst (default) or latex"`
	Title   string `json:"title,omitempty" jsonschema:"overrides the title in the document"`
	Author  string `json:"author,omitempty" jsonschema:"overrides the author in the document"`
	Date    string `json:"date,omitempty" jsonschema:"printed as it is"`
	Lang    string `json:"lang,omitempty" jsonschema:"language tag such as en or de, needed for Japanese (ja) and Chinese (zh), otherwise estimated"`
	TOC     bool   `json:"toc,omitempty" jsonschema:"adds a table of contents"`
}

func (a renderArguments) options() options {
	o := options{theme: "modern", backend: "typst", title: a.Title, author: a.Author, date: a.Date, lang: a.Lang, toc: a.TOC}
	if a.Theme != "" {
		o.theme = a.Theme
	}
	if a.Backend != "" {
		o.backend = a.Backend
	}
	return o
}

type themeList struct {
	Themes []themeInfo `json:"themes"`
}

const dialect = " The input is GitHub Flavored Markdown with footnotes, alerts and math, and an optional YAML header" +
	" (title, author, date, lang, toc). Raw HTML and remote images are rejected."

func newMCPServer(r *renderer) *mcp.Server {
	server := mcp.NewServer(&mcp.Implementation{Name: "druckreif", Version: version}, nil)
	closed := false
	mcp.AddTool(server, &mcp.Tool{
		Name: "list_themes", Description: "Lists the built-in themes for PDFs.",
		Annotations: &mcp.ToolAnnotations{ReadOnlyHint: true, OpenWorldHint: &closed},
	}, func(context.Context, *mcp.CallToolRequest, struct{}) (*mcp.CallToolResult, themeList, error) {
		themes, err := listThemes(r.assets)
		return nil, themeList{themes}, toolError(err)
	})
	return server
}

func toolError(err error) error {
	if err == nil {
		return nil
	}
	var exit *exitError
	if errors.As(err, &exit) {
		return fmt.Errorf("%s (exit code %d)", publicMessage(err), exit.code)
	}
	return errors.New(publicMessage(err))
}

func parseMCPOptions(args []string) (folder string, allowLatex bool, err error) {
	flags := flag.NewFlagSet("druckreif mcp", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	flags.StringVar(&folder, "folder", ".", "")
	flags.BoolVar(&allowLatex, "allow-latex", false, "")
	if err := flags.Parse(args); err != nil {
		return "", false, failf(exitUsage, "%w\n%s", err, usage)
	}
	if flags.NArg() > 0 {
		return "", false, failf(exitUsage, "mcp takes no input file\n%s", usage)
	}
	absolute, err := filepath.Abs(folder)
	if err == nil {
		absolute, err = filepath.EvalSymlinks(absolute)
	}
	if err != nil {
		return "", false, failf(exitUsage, "cannot open the folder: %w", err)
	}
	if info, err := os.Stat(absolute); err != nil || !info.IsDir() {
		return "", false, failf(exitUsage, "not a folder: %s", folder)
	}
	return absolute, allowLatex, nil
}

type localArguments struct {
	Path     string `json:"path,omitempty" jsonschema:"the .md, .markdown, .txt or .zip file to render; give either path or markdown"`
	Markdown string `json:"markdown,omitempty" jsonschema:"the Markdown text to render, without images; needs output"`
	Output   string `json:"output,omitempty" jsonschema:"the PDF to write, next to the input file if absent"`
	Replace  bool   `json:"replace,omitempty" jsonschema:"replaces an existing PDF"`
	renderArguments
}

type localResult struct {
	PDF     string   `json:"pdf" jsonschema:"path of the PDF"`
	Notices []string `json:"notices"`
}

// serveLocalMCP speaks MCP on stdin and stdout for a program on the same computer.
func serveLocalMCP(ctx context.Context, assets string, args []string) error {
	folder, allowLatex, err := parseMCPOptions(args)
	if err != nil {
		return err
	}
	r := newRenderer(assets, 1, allowLatex)
	server := newMCPServer(r)
	closed := false
	mcp.AddTool(server, &mcp.Tool{
		Name: "render_document",
		Description: "Renders a Markdown file, a ZIP with Markdown and images, or Markdown text to a print-quality PDF and returns its path." +
			" All paths must be inside " + folder + "; relative paths start there. theme can also be the path of a theme file." + dialect,
		Annotations: &mcp.ToolAnnotations{OpenWorldHint: &closed},
	}, func(ctx context.Context, _ *mcp.CallToolRequest, a localArguments) (*mcp.CallToolResult, localResult, error) {
		result, err := r.renderLocal(ctx, folder, a)
		return nil, result, toolError(err)
	})
	err = server.Run(ctx, &mcp.StdioTransport{})
	if err == nil || ctx.Err() != nil || errors.Is(err, io.EOF) {
		return nil
	}
	return failf(exitRender, "the MCP server stopped: %w", err)
}

func (r *renderer) renderLocal(ctx context.Context, folder string, a localArguments) (localResult, error) {
	leave, err := r.enter()
	if err != nil {
		return localResult{}, err
	}
	defer leave()
	if (a.Path == "") == (a.Markdown == "") {
		return localResult{}, failf(exitUsage, "give either path or markdown")
	}
	o := a.options()
	o.force = a.Replace
	if err := errors.Join(r.check(o), o.loadConfig()); err != nil {
		return localResult{}, err
	}
	if !builtInTheme.MatchString(o.theme) {
		if o.theme, err = inside(folder, o.theme); err != nil {
			return localResult{}, err
		}
	}
	output := a.Output
	if a.Path != "" {
		if o.input, err = inside(folder, a.Path); err != nil {
			return localResult{}, err
		}
		if output == "" {
			output = strings.TrimSuffix(a.Path, filepath.Ext(a.Path)) + ".pdf"
		}
	} else {
		if output == "" {
			return localResult{}, failf(exitUsage, "markdown needs output")
		}
		workspace, err := os.MkdirTemp("", "druckreif-text-")
		if err != nil {
			return localResult{}, failf(exitRender, "cannot create a temporary folder: %w", err)
		}
		defer os.RemoveAll(workspace)
		if o.input, err = writeText(workspace, a.Markdown); err != nil {
			return localResult{}, err
		}
	}
	if !strings.EqualFold(filepath.Ext(output), ".pdf") {
		return localResult{}, failf(exitUsage, "output must end with .pdf")
	}
	outputFolder, err := inside(folder, filepath.Dir(output))
	if err != nil {
		return localResult{}, err
	}
	o.output = filepath.Join(outputFolder, filepath.Base(output))
	if _, err := os.Lstat(o.output); !errors.Is(err, fs.ErrNotExist) && !a.Replace {
		return localResult{}, failf(exitUsage, "the PDF already exists, set replace to true to replace it: %s", o.output)
	}
	notices, err := r.render(ctx, o)
	return localResult{PDF: o.output, Notices: notices}, err
}

// inside resolves all links in a path and rejects it if it is not in the folder.
func inside(folder, path string) (string, error) {
	if !filepath.IsAbs(path) {
		path = filepath.Join(folder, path)
	}
	// Even looking at a Windows path such as \\server\share would log in to that server.
	if !strings.EqualFold(filepath.VolumeName(path), filepath.VolumeName(folder)) {
		return "", failf(exitInput, "not found in %s: %q", folder, path)
	}
	resolved, err := filepath.EvalSymlinks(path)
	if err != nil {
		// The same answer for both cases, so that nobody can test which files exist outside.
		return "", failf(exitInput, "not found in %s: %q", folder, path)
	}
	relative, err := filepath.Rel(folder, resolved)
	if err != nil || !filepath.IsLocal(relative) {
		return "", failf(exitInput, "not found in %s: %q", folder, path)
	}
	return resolved, nil
}

func writeText(folder, markdown string) (string, error) {
	path := filepath.Join(folder, "document.md")
	if err := os.WriteFile(path, []byte(markdown), 0o600); err != nil {
		return "", failf(exitRender, "cannot save the document: %w", err)
	}
	return path, nil
}

type hostedArguments struct {
	Markdown   string `json:"markdown,omitempty" jsonschema:"the Markdown text to render, without images; give either markdown or documentId"`
	DocumentID string `json:"documentId,omitempty" jsonschema:"the ID that POST /v1/documents returned for an uploaded .md or .zip file"`
	Password   string `json:"password,omitempty" jsonschema:"protects the download link, 8 to 200 characters; only set it if the user wants one, and tell the user the password"`
	renderArguments
}

type hostedResult struct {
	URL           string   `json:"url" jsonschema:"download link of the PDF, works without the access token"`
	Expires       string   `json:"expires"`
	NeedsPassword bool     `json:"needsPassword" jsonschema:"the browser asks for a user name and the password, any user name works"`
	Notices       []string `json:"notices"`
}

func (s *server) mcpHandler() http.Handler {
	return mcp.NewStreamableHTTPHandler(func(request *http.Request) *mcp.Server {
		base := s.publicURL
		if base == "" {
			base = "http://" + request.Host
		}
		server := newMCPServer(s.renderer)
		closed, destructive := false, false
		mcp.AddTool(server, &mcp.Tool{
			Name: "render_document",
			Description: "Renders Markdown text or an uploaded document to a print-quality PDF and returns a download link that expires." +
				" To render a ZIP with images, first upload it as the form field document to " + base + "/v1/documents." + dialect,
			Annotations: &mcp.ToolAnnotations{DestructiveHint: &destructive, OpenWorldHint: &closed},
		}, func(ctx context.Context, _ *mcp.CallToolRequest, a hostedArguments) (*mcp.CallToolResult, hostedResult, error) {
			result, err := s.renderHosted(ctx, base, a)
			return nil, result, toolError(err)
		})
		return server
	}, &mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true, DisableLocalhostProtection: true})
}

func (s *server) renderHosted(ctx context.Context, base string, a hostedArguments) (hostedResult, error) {
	leave, err := s.enter()
	if err != nil {
		return hostedResult{}, err
	}
	defer leave()
	if (a.DocumentID == "") == (a.Markdown == "") {
		return hostedResult{}, failf(exitUsage, "give either markdown or documentId")
	}
	if length := utf8.RuneCountInString(a.Password); a.Password != "" && (length < 8 || length > 200) {
		return hostedResult{}, failf(exitUsage, "password must have 8 to 200 characters")
	}
	o := a.options()
	if err := s.check(o); err != nil {
		return hostedResult{}, err
	}
	if !builtInTheme.MatchString(o.theme) {
		return hostedResult{}, failf(exitTheme, "unknown theme %q", o.theme)
	}
	workspace, err := os.MkdirTemp("", "druckreif-request-")
	if err != nil {
		return hostedResult{}, failf(exitRender, "cannot create a temporary folder: %w", err)
	}
	defer os.RemoveAll(workspace)
	documents := filepath.Join(workspace, "document")
	if err := os.Mkdir(documents, 0o700); err != nil {
		return hostedResult{}, failf(exitRender, "cannot create a temporary folder: %w", err)
	}
	if a.DocumentID != "" {
		o.input, err = s.store.copyTo(a.DocumentID, documents)
	} else {
		o.input, err = writeText(documents, a.Markdown)
	}
	if err != nil {
		return hostedResult{}, err
	}
	o.output = filepath.Join(workspace, resultName)
	notices, err := s.render(ctx, o)
	if err != nil {
		return hostedResult{}, err
	}
	id, expires, err := s.store.add(o.output, resultName, a.Password)
	if err != nil {
		return hostedResult{}, err
	}
	return hostedResult{
		URL: base + "/v1/results/" + id, Expires: expires.UTC().Format(time.RFC3339), NeedsPassword: a.Password != "", Notices: notices,
	}, nil
}
