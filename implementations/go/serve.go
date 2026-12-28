package main

import (
	"context"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"mime"
	"mime/multipart"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"
)

const (
	minTokenLength  = 16
	maxFieldBytes   = 10 << 10
	maxThemeBytes   = 1 << 20
	maxRequestBytes = maxInputBytes + 2<<20
	transferTimeout = 2 * time.Minute
	// requestsPerMinute applies to servers with a token, because others can probably reach them.
	requestsPerMinute = 60
	resultName        = "result.pdf"
)

type serveOptions struct {
	listen, publicURL string
	parallel          int
	keepSeconds       int
	allowLatex        bool
	trustProxy        bool
	rateLimit         int
	rateLimitGiven    bool
}

func parseServeOptions(args []string) (serveOptions, error) {
	var o serveOptions
	flags := flag.NewFlagSet("druckreif serve", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	flags.StringVar(&o.listen, "listen", "127.0.0.1:8080", "")
	flags.StringVar(&o.publicURL, "public-url", "", "")
	flags.IntVar(&o.parallel, "parallel", 1, "")
	flags.IntVar(&o.keepSeconds, "keep-seconds", 900, "")
	flags.BoolVar(&o.allowLatex, "allow-latex", false, "")
	flags.BoolVar(&o.trustProxy, "trust-proxy", false, "")
	flags.IntVar(&o.rateLimit, "rate-limit", 0, "")
	if err := flags.Parse(args); err != nil {
		return o, failf(exitUsage, "%w\n%s", err, usage)
	}
	if flags.NArg() > 0 {
		return o, failf(exitUsage, "serve takes no input file\n%s", usage)
	}
	flags.Visit(func(given *flag.Flag) { o.rateLimitGiven = o.rateLimitGiven || given.Name == "rate-limit" })
	if o.rateLimit < 0 || o.rateLimit > 100_000 {
		return o, failf(exitUsage, "--rate-limit must be between 0 (no limit) and 100000 requests per minute")
	}
	if o.parallel < 1 || o.parallel > 64 {
		return o, failf(exitUsage, "--parallel must be between 1 and 64")
	}
	if o.keepSeconds < 1 || o.keepSeconds > 86400 {
		return o, failf(exitUsage, "--keep-seconds must be between 1 and 86400")
	}
	if o.publicURL != "" {
		parsed, err := url.Parse(o.publicURL)
		if err != nil || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.Host == "" || parsed.RawQuery != "" || parsed.Fragment != "" {
			return o, failf(exitUsage, "--public-url must be an http or https address")
		}
		o.publicURL = strings.TrimSuffix(o.publicURL, "/")
	}
	return o, nil
}

type server struct {
	*renderer
	store     *store
	limiter   *clientLimiter
	publicURL string
	token     string
}

func serve(ctx context.Context, shared string, args []string) error {
	o, err := parseServeOptions(args)
	if err != nil {
		return err
	}
	token := os.Getenv("DRUCKREIF_TOKEN")
	// The tools that render a document must not see it.
	os.Unsetenv("DRUCKREIF_TOKEN")
	if token != "" && len(token) < minTokenLength {
		return failf(exitUsage, "DRUCKREIF_TOKEN must have at least %d characters", minTokenLength)
	}
	if token != "" && !o.rateLimitGiven {
		o.rateLimit = requestsPerMinute
	}
	listener, err := net.Listen("tcp", o.listen)
	if err != nil {
		return failf(exitUsage, "cannot listen on %s: %w", o.listen, err)
	}
	defer listener.Close()
	if !listener.Addr().(*net.TCPAddr).IP.IsLoopback() && token == "" {
		return failf(exitUsage, "other computers can reach %s, so DRUCKREIF_TOKEN must be set", o.listen)
	}
	backend := "typst"
	if o.allowLatex {
		backend = ""
	}
	if err := checkTools(ctx, shared, backend, func(string) {}); err != nil {
		return err
	}
	folder, err := os.MkdirTemp("", "druckreif-store-")
	if err != nil {
		return failf(exitRender, "cannot create a temporary folder: %w", err)
	}
	defer os.RemoveAll(folder)

	s := &server{
		renderer: newRenderer(shared, o.parallel, o.allowLatex), publicURL: o.publicURL, token: token,
		store:   newStore(folder, time.Duration(o.keepSeconds)*time.Second),
		limiter: newClientLimiter(o.rateLimit, o.trustProxy),
	}
	go s.sweepRegularly(ctx)
	httpServer := &http.Server{
		Handler: s.handler(), ReadHeaderTimeout: 10 * time.Second, IdleTimeout: time.Minute, MaxHeaderBytes: 64 << 10,
		BaseContext: func(net.Listener) context.Context { return ctx },
	}
	fmt.Fprintf(stderr, "druckreif: listening on http://%s\n", listener.Addr())
	failed := make(chan error, 1)
	go func() { failed <- httpServer.Serve(listener) }()
	select {
	case err := <-failed:
		return failf(exitRender, "the server stopped: %w", err)
	case <-ctx.Done():
		grace, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		if httpServer.Shutdown(grace) != nil {
			httpServer.Close()
		}
		return nil
	}
}

func (s *server) sweepRegularly(ctx context.Context) {
	ticker := time.NewTicker(min(s.store.keep, 30*time.Second))
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case now := <-ticker.C:
			s.store.sweep(now)
		}
	}
}

func (s *server) handler() http.Handler {
	private := http.NewServeMux()
	private.HandleFunc("POST /v1/render", s.handleRender)
	private.HandleFunc("GET /v1/themes", s.handleThemes)
	private.HandleFunc("POST /v1/documents", s.handleUpload)
	private.Handle("/mcp", s.mcpHandler())

	public := http.NewServeMux()
	public.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	// The link contains a random ID, so that a person can open it in a browser without the token.
	public.HandleFunc("GET /v1/results/{id}", s.handleResult)
	public.Handle("/", s.requireToken(private))
	return logged(s.limiter.handler(limited(s.requireLocalHost(http.NewCrossOriginProtection().Handler(public)))))
}

func (s *server) requireToken(next http.Handler) http.Handler {
	wanted := sha256.Sum256([]byte(s.token))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		scheme, given, _ := strings.Cut(r.Header.Get("Authorization"), " ")
		sum := sha256.Sum256([]byte(given))
		if s.token != "" && (!strings.EqualFold(scheme, "Bearer") || subtle.ConstantTimeCompare(sum[:], wanted[:]) != 1) {
			w.Header().Set("WWW-Authenticate", "Bearer")
			writeError(w, http.StatusUnauthorized, 0, "a valid access token is required")
			return
		}
		next.ServeHTTP(w, r)
	})
}

// requireLocalHost stops web pages that point their own host name to this computer.
// With a token this is not needed, and a proxy may pass on a public name.
func (s *server) requireLocalHost(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if s.token == "" && !isLocalHost(r.Host) {
			writeError(w, http.StatusForbidden, 0, "without a token, only local addresses are allowed")
			return
		}
		next.ServeHTTP(w, r)
	})
}

func isLocalHost(host string) bool {
	if name, _, err := net.SplitHostPort(host); err == nil {
		host = name
	}
	ip := net.ParseIP(strings.Trim(host, "[]"))
	return strings.EqualFold(host, "localhost") || ip != nil && ip.IsLoopback()
}

// bodyWithDeadline lifts the read deadline when the body is complete. Otherwise it would end a request that waits for its turn.
type bodyWithDeadline struct {
	io.ReadCloser
	lift func()
}

func (b bodyWithDeadline) Read(buffer []byte) (int, error) {
	count, err := b.ReadCloser.Read(buffer)
	if err != nil {
		b.lift()
	}
	return count, err
}

func limited(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Cache-Control", "no-store")
		if r.Body != nil && r.Body != http.NoBody {
			control := http.NewResponseController(w)
			if err := control.SetReadDeadline(time.Now().Add(transferTimeout)); err != nil {
				writeError(w, http.StatusInternalServerError, 0, "cannot limit the request time")
				return
			}
			lift := sync.OnceFunc(func() { _ = control.SetReadDeadline(time.Time{}) })
			r.Body = bodyWithDeadline{http.MaxBytesReader(w, r.Body, maxRequestBytes), lift}
		}
		next.ServeHTTP(w, r)
	})
}

type statusRecorder struct {
	http.ResponseWriter
	status int
}

func (r *statusRecorder) WriteHeader(status int) {
	r.status = status
	r.ResponseWriter.WriteHeader(status)
}

func (r *statusRecorder) Unwrap() http.ResponseWriter { return r.ResponseWriter }

func (r *statusRecorder) Flush() { _ = http.NewResponseController(r.ResponseWriter).Flush() }

// logged writes no names, options or messages, because they can quote the document. Result IDs are secret.
func logged(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		started := time.Now()
		recorder := &statusRecorder{w, http.StatusOK}
		next.ServeHTTP(recorder, r)
		path := r.URL.Path
		if strings.HasPrefix(path, "/v1/results/") {
			path = "/v1/results/..."
		}
		fmt.Fprintf(stderr, "%s %s %.100q %d %d ms\n", started.UTC().Format(time.RFC3339), r.Method, path, recorder.status, time.Since(started).Milliseconds())
	})
}

func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(value)
}

type errorAnswer struct {
	ExitCode int    `json:"exitCode,omitempty"`
	Message  string `json:"message"`
}

func writeError(w http.ResponseWriter, status, exitCode int, message string) {
	writeJSON(w, status, errorAnswer{exitCode, message})
}

func answerError(w http.ResponseWriter, err error) {
	statuses := map[int]int{
		exitUsage: http.StatusBadRequest, exitInput: http.StatusUnprocessableEntity, exitTheme: http.StatusUnprocessableEntity,
		exitDependency: http.StatusInternalServerError, exitRender: http.StatusInternalServerError, exitLimit: http.StatusRequestEntityTooLarge,
	}
	var tooLarge *http.MaxBytesError
	var exit *exitError
	switch {
	case errors.Is(err, errBusy), errors.Is(err, errStoreFull):
		w.Header().Set("Retry-After", "5")
		writeError(w, http.StatusServiceUnavailable, 0, err.Error())
	case errors.Is(err, syscall.ENOSPC):
		writeError(w, http.StatusServiceUnavailable, exitLimit, "the server has no space left for this document")
	case errors.As(err, &tooLarge):
		writeError(w, http.StatusRequestEntityTooLarge, exitLimit, fmt.Sprintf("input is larger than %d MiB", maxInputBytes>>20))
	case errors.Is(err, os.ErrDeadlineExceeded):
		writeError(w, http.StatusRequestTimeout, 0, "the upload took too long")
	case errors.As(err, &exit):
		writeError(w, statuses[exit.code], exit.code, publicMessage(err))
	default:
		writeError(w, http.StatusInternalServerError, exitRender, publicMessage(err))
	}
}

func (s *server) handleThemes(w http.ResponseWriter, _ *http.Request) {
	themes, err := listThemes(s.shared)
	if err != nil {
		answerError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"themes": themes})
}

func (s *server) handleRender(w http.ResponseWriter, r *http.Request) {
	leave, err := s.enter()
	if err != nil {
		answerError(w, err)
		return
	}
	defer leave()
	folder, err := os.MkdirTemp("", "druckreif-request-")
	if err != nil {
		answerError(w, failf(exitRender, "cannot create a temporary folder: %w", err))
		return
	}
	defer os.RemoveAll(folder)
	o, name, err := readForm(r, folder, true)
	if err == nil {
		err = s.check(o)
	}
	var notices []string
	if err == nil {
		o.output = filepath.Join(folder, resultName)
		notices, err = s.render(r.Context(), o)
	}
	if err != nil {
		answerError(w, err)
		return
	}
	pdf, err := os.Open(o.output)
	if err != nil {
		answerError(w, failf(exitRender, "cannot read the PDF: %w", err))
		return
	}
	defer pdf.Close()
	leave()
	for _, notice := range notices {
		w.Header().Add("Druckreif-Notice", strings.Trim(strconv.QuoteToASCII(notice), "\""))
	}
	sendPDF(w, r, pdf, strings.TrimSuffix(name, filepath.Ext(name))+".pdf")
}

func (s *server) handleUpload(w http.ResponseWriter, r *http.Request) {
	leave, err := s.enter()
	if err != nil {
		answerError(w, err)
		return
	}
	defer leave()
	folder, err := os.MkdirTemp("", "druckreif-request-")
	if err != nil {
		answerError(w, failf(exitRender, "cannot create a temporary folder: %w", err))
		return
	}
	defer os.RemoveAll(folder)
	o, _, err := readForm(r, folder, false)
	if err != nil {
		answerError(w, err)
		return
	}
	id, expires, err := s.store.add(o.input, filepath.Base(o.input), "")
	if err != nil {
		answerError(w, err)
		return
	}
	writeJSON(w, http.StatusCreated, map[string]string{"documentId": id, "expires": expires.UTC().Format(time.RFC3339)})
}

func (s *server) handleResult(w http.ResponseWriter, r *http.Request) {
	// Browsers ask for a user name as well. It does not matter.
	_, password, hasPassword := r.BasicAuth()
	file, err := s.store.openResult(r.PathValue("id"), password, hasPassword)
	switch {
	case errors.Is(err, errNotStored):
		writeError(w, http.StatusNotFound, 0, err.Error())
		return
	case err != nil:
		w.Header().Set("WWW-Authenticate", `Basic realm="druckreif, any user name", charset="UTF-8"`)
		writeError(w, http.StatusUnauthorized, 0, err.Error())
		return
	}
	defer file.Close()
	sendPDF(w, r, file, "document.pdf")
}

func sendPDF(w http.ResponseWriter, r *http.Request, pdf *os.File, name string) {
	_ = http.NewResponseController(w).SetWriteDeadline(time.Now().Add(transferTimeout))
	w.Header().Set("Content-Type", "application/pdf")
	if disposition := mime.FormatMediaType("inline", map[string]string{"filename": name}); disposition != "" {
		w.Header().Set("Content-Disposition", disposition)
	}
	http.ServeContent(w, r, "", time.Time{}, pdf)
}

// readForm saves the uploaded files under fixed names, so that the names of the sender never become paths.
func readForm(r *http.Request, folder string, withOptions bool) (o options, name string, err error) {
	o = options{theme: "modern", backend: "typst"}
	parts, err := r.MultipartReader()
	if err != nil {
		return o, "", failf(exitUsage, "send the document as a form (multipart/form-data)")
	}
	fields := map[string]*string{
		"theme": &o.theme, "backend": &o.backend, "title": &o.title, "author": &o.author, "lang": &o.lang, "date": &o.date, "toc": nil, "themeFile": nil,
	}
	seen := map[string]bool{}
	for {
		part, err := parts.NextPart()
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			return o, "", formError(err)
		}
		field := part.FormName()
		if seen[field] {
			return o, "", failf(exitUsage, "the field %q is given twice", field)
		}
		seen[field] = true
		target, known := fields[field]
		switch {
		case field == "document":
			name = part.FileName()
			extension := strings.ToLower(filepath.Ext(name))
			switch extension {
			case ".md", ".markdown", ".txt", ".zip":
			default:
				return o, "", failf(exitInput, "document needs a file name that ends with .md, .markdown, .txt or .zip")
			}
			if err := os.Mkdir(filepath.Join(folder, "document"), 0o700); err != nil {
				return o, "", failf(exitRender, "cannot save the document: %w", err)
			}
			o.input = filepath.Join(folder, "document", "document"+extension)
			err = savePart(part, o.input, maxInputBytes)
		case !withOptions || !known:
			return o, "", failf(exitUsage, "unknown field %q", field)
		case field == "themeFile":
			o.theme = filepath.Join(folder, "theme.json")
			err = savePart(part, o.theme, maxThemeBytes)
		default:
			var value string
			value, err = readField(part, field)
			if field == "toc" && err == nil {
				if value != "true" && value != "false" {
					return o, "", failf(exitUsage, "toc must be true or false")
				}
				o.toc = value == "true"
			} else if target != nil {
				*target = value
			}
			if field == "theme" && err == nil && !builtInTheme.MatchString(value) {
				return o, "", failf(exitTheme, "unknown theme %q", value)
			}
		}
		if err != nil {
			return o, "", err
		}
	}
	if seen["theme"] && seen["themeFile"] {
		return o, "", failf(exitUsage, "give either theme or themeFile")
	}
	if !seen["document"] {
		return o, "", failf(exitUsage, "the field document is missing")
	}
	_, err = io.Copy(io.Discard, r.Body)
	return o, name, formError(err)
}

func readField(part *multipart.Part, field string) (string, error) {
	data, err := io.ReadAll(io.LimitReader(part, maxFieldBytes+1))
	if err != nil {
		return "", formError(err)
	}
	if len(data) > maxFieldBytes {
		return "", failf(exitLimit, "the field %q is too long", field)
	}
	return string(data), nil
}

func savePart(part *multipart.Part, path string, limit int64) error {
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		return failf(exitRender, "cannot save the upload: %w", err)
	}
	written, err := io.Copy(file, io.LimitReader(part, limit+1))
	if err = errors.Join(err, file.Close()); err != nil {
		return formError(err)
	}
	if written > limit {
		return failf(exitLimit, "input is larger than %d MiB", limit>>20)
	}
	return nil
}

func formError(err error) error {
	var tooLarge *http.MaxBytesError
	if err == nil || errors.As(err, &tooLarge) || errors.Is(err, os.ErrDeadlineExceeded) || errors.Is(err, syscall.ENOSPC) {
		return err
	}
	return failf(exitUsage, "the form is not valid: %w", err)
}
