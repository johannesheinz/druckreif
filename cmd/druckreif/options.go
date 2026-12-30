package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"runtime"
	"slices"
	"strings"
)

type options struct {
	input, output, theme, backend string
	title, author, lang, date     string
	toc, interactive, force       bool
	configAuthor, configLang      string
	// notices collects messages for a caller that is not a terminal.
	notices *[]string
}

func (o options) notice(text string) {
	if o.notices != nil {
		*o.notices = append(*o.notices, printable(text))
		return
	}
	fmt.Fprintln(stderr, "druckreif:", text)
}

func (o options) validate() error {
	if o.backend != "typst" && o.backend != "latex" {
		return failf(exitUsage, "backend must be typst or latex")
	}
	if o.backend == "latex" && !latexAvailable {
		return errNoLatex
	}
	if o.lang != "" && !languageTag.MatchString(o.lang) {
		return failf(exitUsage, "lang is not a valid language tag: %q", o.lang)
	}
	return nil
}

var languageTag = regexp.MustCompile("^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$")

func parseOptions(args []string) (options, error) {
	var o options
	flags := flag.NewFlagSet("druckreif", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	flags.StringVar(&o.output, "output", "", "")
	flags.StringVar(&o.theme, "theme", "modern", "")
	flags.StringVar(&o.backend, "backend", "typst", "")
	flags.StringVar(&o.title, "title", "", "")
	flags.StringVar(&o.author, "author", "", "")
	flags.StringVar(&o.lang, "lang", "", "")
	flags.StringVar(&o.date, "date", "", "")
	flags.BoolVar(&o.toc, "toc", false, "")
	flags.BoolVar(&o.interactive, "interactive", false, "")
	flags.BoolVar(&o.force, "force", false, "")

	var positional []string
	for rest := args; ; {
		if err := flags.Parse(rest); err != nil {
			return o, failf(exitUsage, "%w\n%s", err, usage)
		}
		if flags.NArg() == 0 {
			break
		}
		positional = append(positional, flags.Arg(0))
		rest = flags.Args()[1:]
	}
	if len(positional) != 1 {
		return o, failf(exitUsage, "expected exactly one input file\n%s", usage)
	}
	o.input = positional[0]
	outputGiven := false
	flags.Visit(func(given *flag.Flag) { outputGiven = outputGiven || given.Name == "output" })
	if !outputGiven {
		o.output = strings.TrimSuffix(o.input, filepath.Ext(o.input)) + ".pdf"
	} else if o.output == "" {
		return o, failf(exitUsage, "--output must not be empty")
	}
	if err := o.validate(); err != nil {
		return o, err
	}
	return o, o.loadConfig()
}

// latexAvailable is false on Windows, where Tectonic has never been tested.
const latexAvailable = runtime.GOOS != "windows"

var errNoLatex = failf(exitUsage, "LaTeX is not available on Windows, use Typst")

const usage = "usage: druckreif INPUT.md|INPUT.zip [--output FILE.pdf] [--backend typst|latex] [--theme NAME|FILE.json] " +
	"[--title T] [--author A] [--lang L] [--date D] [--toc] [--interactive] [--force]\n       druckreif doctor [--backend typst|latex]\n" +
	"       druckreif serve [--listen HOST:PORT] [--parallel N] [--keep-seconds N] [--public-url URL] [--allow-latex]\n" +
	"                       [--rate-limit N] [--trust-proxy]\n" +
	"       druckreif --version\n" +
	"       druckreif mcp [--folder DIR] [--allow-latex]"

func parseDoctorOptions(args []string) (string, error) {
	flags := flag.NewFlagSet("druckreif doctor", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	backend := flags.String("backend", "", "")
	if err := flags.Parse(args); err != nil {
		return "", failf(exitUsage, "%w\n%s", err, usage)
	}
	if flags.NArg() > 0 {
		return "", failf(exitUsage, "doctor takes no input file\n%s", usage)
	}
	if flags.NFlag() > 0 && *backend != "typst" && *backend != "latex" {
		return "", failf(exitUsage, "--backend must be typst or latex")
	}
	if !latexAvailable {
		if *backend == "latex" {
			return "", errNoLatex
		}
		return "typst", nil
	}
	return *backend, nil
}

func (o *options) loadConfig() error {
	dir := os.Getenv("XDG_CONFIG_HOME")
	if dir == "" {
		home, err := os.UserHomeDir()
		if err != nil {
			return failf(exitUsage, "cannot find the home directory: %w", err)
		}
		dir = filepath.Join(home, ".config")
	}
	path := filepath.Join(dir, "druckreif", "config.json")
	file, err := os.Open(path)
	if errors.Is(err, fs.ErrNotExist) {
		return nil
	}
	if err != nil {
		return failf(exitUsage, "cannot read the configuration: %w", err)
	}
	defer file.Close()
	var config struct {
		Author string `json:"author"`
		Lang   string `json:"lang"`
	}
	decoder := json.NewDecoder(file)
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&config); err != nil {
		return failf(exitUsage, "invalid configuration %s: %w", path, err)
	}
	if config.Lang != "" && !languageTag.MatchString(config.Lang) {
		return failf(exitUsage, "invalid language in %s: %q", path, config.Lang)
	}
	o.configAuthor, o.configLang = config.Author, config.Lang
	return nil
}

func ask(ctx context.Context, reader *bufio.Reader, label, suggestion string) (string, error) {
	if suggestion == "" {
		fmt.Fprintf(stderr, "%s (empty to skip): ", label)
	} else {
		fmt.Fprintf(stderr, "%s [%s]: ", label, suggestion)
	}
	answer, err := readAnswer(ctx, reader)
	if err != nil || answer != "" {
		return answer, err
	}
	return suggestion, nil
}

func confirmOverwrite(ctx context.Context, reader *bufio.Reader, o options) error {
	if o.force {
		return nil
	}
	if _, err := os.Lstat(o.output); errors.Is(err, fs.ErrNotExist) {
		return nil
	}
	if !o.interactive {
		return failf(exitUsage, "output already exists, use --force to overwrite it or --interactive to be asked: %s", o.output)
	}
	fmt.Fprintf(stderr, "%s already exists, overwrite? [y/N]: ", o.output)
	answer, err := readAnswer(ctx, reader)
	if err != nil {
		return failf(exitUsage, "cannot read the answer: %w", err)
	}
	if !slices.Contains([]string{"y", "yes"}, strings.ToLower(answer)) {
		return failf(exitUsage, "not overwritten: %s", o.output)
	}
	return nil
}

func readAnswer(ctx context.Context, reader *bufio.Reader) (string, error) {
	type reply struct {
		line string
		err  error
	}
	replies := make(chan reply, 1)
	go func() {
		line, err := reader.ReadString('\n')
		replies <- reply{line, err}
	}()
	select {
	case <-ctx.Done():
		return "", ctx.Err()
	case answer := <-replies:
		if answer.err != nil && !errors.Is(answer.err, io.EOF) {
			return "", answer.err
		}
		return strings.TrimSpace(answer.line), nil
	}
}
