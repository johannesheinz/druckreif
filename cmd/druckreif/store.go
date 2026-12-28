package main

import (
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"errors"
	"io"
	"os"
	"path/filepath"
	"sync"
	"time"
)

const (
	maxStoredBytes    = 100 << 20
	maxWrongPasswords = 10
)

var (
	errStoreFull     = errors.New("the storage for documents is full, try again later")
	errNotStored     = errors.New("unknown or expired result")
	errNeedsPassword = errors.New("this link needs a password")
	errWrongPassword = errors.New("the password is wrong")
)

type storedFile struct {
	path    string
	bytes   int64
	expires time.Time
	// password is a hash, or nil if the file has none. A fast hash is enough: it is only in memory, as long as
	// the file itself, and a slow one would let strangers keep the server busy.
	password       *[sha256.Size]byte
	wrongPasswords int
}

// store keeps uploads and finished PDFs of the hosted MCP server for a short time.
// The random ID is the only key to a file.
type store struct {
	folder string
	keep   time.Duration
	mutex  sync.Mutex
	files  map[string]*storedFile
	bytes  int64
}

func newStore(folder string, keep time.Duration) *store {
	return &store{folder: folder, keep: keep, files: map[string]*storedFile{}}
}

// add takes over a file. Every file gets its own folder, so a document cannot refer to another one.
func (s *store) add(file, name, password string) (id string, expires time.Time, err error) {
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
	stored := &storedFile{path: target, bytes: info.Size(), expires: expires}
	if password != "" {
		hash := sha256.Sum256([]byte(password))
		stored.password = &hash
	}
	s.files[id] = stored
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

// openResult is open for links that anybody can try. It deletes the file after too many wrong passwords.
func (s *store) openResult(id, password string, hasPassword bool) (*os.File, error) {
	s.mutex.Lock()
	defer s.mutex.Unlock()
	s.removeExpired(time.Now())
	stored, found := s.files[id]
	if !found || filepath.Base(stored.path) != resultName {
		return nil, errNotStored
	}
	if stored.password != nil {
		if !hasPassword {
			return nil, errNeedsPassword
		}
		hash := sha256.Sum256([]byte(password))
		if subtle.ConstantTimeCompare(hash[:], stored.password[:]) != 1 {
			stored.wrongPasswords++
			if stored.wrongPasswords >= maxWrongPasswords {
				s.remove(id)
			}
			return nil, errWrongPassword
		}
	}
	file, err := os.Open(stored.path)
	if err != nil {
		return nil, errNotStored
	}
	return file, nil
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
			s.remove(id)
		}
	}
}

func (s *store) remove(id string) {
	os.RemoveAll(filepath.Dir(s.files[id].path))
	s.bytes -= s.files[id].bytes
	delete(s.files, id)
}
