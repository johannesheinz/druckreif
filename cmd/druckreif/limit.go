package main

import (
	"math"
	"net"
	"net/http"
	"net/netip"
	"strconv"
	"strings"
	"sync"
	"time"

	"golang.org/x/time/rate"
)

const maxTrackedClients = 10_000

// clientLimiter allows every client address a number of requests per minute.
type clientLimiter struct {
	perMinute  int
	trustProxy bool
	mutex      sync.Mutex
	clients    map[netip.Prefix]*rate.Limiter
	// overflow is shared by all new clients while too many addresses are tracked.
	overflow *rate.Limiter
}

func newClientLimiter(perMinute int, trustProxy bool) *clientLimiter {
	limiter := &clientLimiter{perMinute: perMinute, trustProxy: trustProxy, clients: map[netip.Prefix]*rate.Limiter{}}
	limiter.overflow = limiter.bucket()
	return limiter
}

func (l *clientLimiter) bucket() *rate.Limiter {
	return rate.NewLimiter(rate.Limit(float64(l.perMinute)/60), l.perMinute)
}

// wait returns zero if the request is allowed, or else the time until the next one is.
func (l *clientLimiter) wait(client netip.Prefix, now time.Time) time.Duration {
	l.mutex.Lock()
	defer l.mutex.Unlock()
	bucket, known := l.clients[client]
	if !known {
		if len(l.clients) >= maxTrackedClients {
			l.forgetIdle(now)
		}
		if len(l.clients) >= maxTrackedClients {
			bucket = l.overflow
		} else {
			bucket = l.bucket()
			l.clients[client] = bucket
		}
	}
	if bucket.AllowN(now, 1) {
		return 0
	}
	missing := 1 - bucket.TokensAt(now)
	return time.Duration(missing / float64(bucket.Limit()) * float64(time.Second))
}

// forgetIdle drops full buckets, because a new one would be the same.
func (l *clientLimiter) forgetIdle(now time.Time) {
	for client, bucket := range l.clients {
		if bucket.TokensAt(now) >= float64(l.perMinute) {
			delete(l.clients, client)
		}
	}
}

func (l *clientLimiter) client(r *http.Request) netip.Prefix {
	if l.trustProxy {
		// Only the last address comes from the proxy. A client can invent all others.
		forwarded := strings.Split(strings.Join(r.Header.Values("X-Forwarded-For"), ","), ",")
		if address, err := netip.ParseAddr(strings.TrimSpace(forwarded[len(forwarded)-1])); err == nil {
			return network(address)
		}
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return netip.Prefix{}
	}
	address, err := netip.ParseAddr(host)
	if err != nil {
		return netip.Prefix{}
	}
	return network(address)
}

// network groups IPv6 addresses by 64 bits, because one customer usually gets all of them.
func network(address netip.Addr) netip.Prefix {
	address = address.Unmap().WithZone("")
	bits := address.BitLen()
	if address.Is6() {
		bits = 64
	}
	prefix, err := address.Prefix(bits)
	if err != nil {
		return netip.Prefix{}
	}
	return prefix
}

func (l *clientLimiter) handler(next http.Handler) http.Handler {
	if l.perMinute == 0 {
		return next
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/health" {
			if wait := l.wait(l.client(r), time.Now()); wait > 0 {
				w.Header().Set("Retry-After", strconv.Itoa(int(math.Ceil(wait.Seconds()))))
				writeError(w, http.StatusTooManyRequests, 0, "too many requests, try again later")
				return
			}
		}
		next.ServeHTTP(w, r)
	})
}
