package main

import (
	"crypto/rand"
	"errors"
	"io"
	"os"
	"path/filepath"
	"sync"
	"time"
)

const maxStoredBytes = 100 << 20

var errStoreFull = errors.New("the storage for documents is full, try again later")

type storedFile struct {
	path    string
	bytes   int64
	expires time.Time
}

// store keeps uploads and finished PDFs of the hosted MCP server for a short time.
// The random ID is the only key to a file.
type store struct {
	folder string
	keep   time.Duration
	mutex  sync.Mutex
	files  map[string]storedFile
	bytes  int64
}

func newStore(folder string, keep time.Duration) *store {
	return &store{folder: folder, keep: keep, files: map[string]storedFile{}}
}

// add takes over a file. Every file gets its own folder, so a document cannot refer to another one.
func (s *store) add(file, name string) (id string, expires time.Time, err error) {
	info, err := os.Stat(file)
	if err != nil {
		return "", time.Time{}, failf(exitRender, "cannot store the file: %w", err)
	}
	s.mutex.Lock()
	defer s.mutex.Unlock()
	s.removeExpired(time.Now())
	if s.bytes+info.Size() > maxStoredBytes {
		return "", time.Time{}, errStoreFull
	}
	id = rand.Text()
	target := filepath.Join(s.folder, id, name)
	if err := os.Mkdir(filepath.Dir(target), 0o700); err != nil {
		return "", time.Time{}, failf(exitRender, "cannot store the file: %w", err)
	}
	if err := os.Rename(file, target); err != nil {
		return "", time.Time{}, failf(exitRender, "cannot store the file: %w", err)
	}
	expires = time.Now().Add(s.keep)
	s.files[id] = storedFile{path: target, bytes: info.Size(), expires: expires}
	s.bytes += info.Size()
	return id, expires, nil
}

// open returns a handle that stays readable if the file expires meanwhile.
func (s *store) open(id string) (*os.File, bool) {
	s.mutex.Lock()
	defer s.mutex.Unlock()
	s.removeExpired(time.Now())
	stored, found := s.files[id]
	if !found {
		return nil, false
	}
	file, err := os.Open(stored.path)
	return file, err == nil
}

// copyTo copies a stored file into a folder under its own name.
func (s *store) copyTo(id, folder string) (string, error) {
	file, found := s.open(id)
	if !found {
		return "", failf(exitInput, "unknown or expired documentId")
	}
	defer file.Close()
	target := filepath.Join(folder, filepath.Base(file.Name()))
	out, err := os.OpenFile(target, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		return "", failf(exitRender, "cannot copy the document: %w", err)
	}
	_, err = io.Copy(out, file)
	if err = errors.Join(err, out.Close()); err != nil {
		return "", failf(exitRender, "cannot copy the document: %w", err)
	}
	return target, nil
}

func (s *store) sweep(now time.Time) {
	s.mutex.Lock()
	defer s.mutex.Unlock()
	s.removeExpired(now)
}

func (s *store) removeExpired(now time.Time) {
	for id, stored := range s.files {
		if now.After(stored.expires) {
			os.RemoveAll(filepath.Dir(stored.path))
			delete(s.files, id)
			s.bytes -= stored.bytes
		}
	}
}
