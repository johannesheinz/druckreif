package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/signal"
	"runtime"
	"syscall"
)

const (
	exitUsage      = 2
	exitInput      = 3
	exitTheme      = 4
	exitDependency = 5
	exitRender     = 6
	exitLimit      = 7
)

type exitError struct {
	code int
	err  error
}

func (e *exitError) Error() string { return e.err.Error() }
func (e *exitError) Unwrap() error { return e.err }

func failf(code int, format string, args ...any) error {
	return &exitError{code: code, err: fmt.Errorf(format, args...)}
}

// version is set by the build.
var version = "dev"

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	err := run(ctx, os.Args[1:])
	stop()
	if err == nil {
		return
	}
	fmt.Fprintln(stderr, "druckreif:", err)
	var exit *exitError
	if errors.As(err, &exit) {
		os.Exit(exit.code)
	}
	os.Exit(exitRender)
}

func run(ctx context.Context, args []string) error {
	if len(args) == 1 && args[0] == "--version" {
		fmt.Println("druckreif", version)
		return nil
	}
	assets, err := findAssets()
	if err != nil {
		return err
	}
	if len(args) > 0 {
		switch args[0] {
		case "doctor":
			backend, err := parseDoctorOptions(args[1:])
			if err != nil {
				return err
			}
			return doctor(ctx, assets, backend)
		case "serve":
			if runtime.GOOS == "windows" {
				return failf(exitUsage, "the server is not available on Windows, run it with Docker or WSL")
			}
			return serve(ctx, assets, args[1:])
		case "mcp":
			return serveLocalMCP(ctx, assets, args[1:])
		}
	}
	opts, err := parseOptions(args)
	if err != nil {
		return err
	}
	return render(ctx, assets, opts)
}
