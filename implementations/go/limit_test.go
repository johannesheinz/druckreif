package main

import (
	"net/http"
	"net/netip"
	"testing"
	"time"
)

func TestLimiterRefills(t *testing.T) {
	limiter, now := newClientLimiter(2, false), time.Now()
	client := netip.MustParsePrefix("192.0.2.1/32")
	if limiter.wait(client, now) != 0 || limiter.wait(client, now) != 0 {
		t.Fatal("the first two requests must be allowed")
	}
	if wait := limiter.wait(client, now); wait < 29*time.Second || wait > 31*time.Second {
		t.Fatalf("wait is %s", wait)
	}
	if limiter.wait(netip.MustParsePrefix("192.0.2.2/32"), now) != 0 {
		t.Fatal("clients must not share a limit")
	}
	if limiter.wait(client, now.Add(31*time.Second)) != 0 {
		t.Fatal("the limit must refill")
	}
}

func TestLimiterTracksALimitedNumberOfClients(t *testing.T) {
	limiter, now := newClientLimiter(1, false), time.Now()
	address := netip.MustParseAddr("10.0.0.0")
	for range maxTrackedClients + 100 {
		address = address.Next()
		limiter.wait(network(address), now)
	}
	if len(limiter.clients) > maxTrackedClients {
		t.Fatalf("%d clients are tracked", len(limiter.clients))
	}
	limiter.wait(netip.MustParsePrefix("192.0.2.1/32"), now.Add(2*time.Minute))
	if len(limiter.clients) != 1 {
		t.Fatalf("%d idle clients are still tracked", len(limiter.clients)-1)
	}
}

func TestClientAddress(t *testing.T) {
	for _, test := range []struct {
		trustProxy                bool
		remote, forwarded, wanted string
	}{
		{false, "192.0.2.1:99", "198.51.100.1", "192.0.2.1/32"},
		{true, "192.0.2.1:99", "203.0.113.9, 198.51.100.1", "198.51.100.1/32"},
		{true, "192.0.2.1:99", "", "192.0.2.1/32"},
		{true, "192.0.2.1:99", "nonsense", "192.0.2.1/32"},
		{false, "[2001:db8:1:2:3:4:5:6]:99", "", "2001:db8:1:2::/64"},
		{false, "[::ffff:192.0.2.1]:99", "", "192.0.2.1/32"},
	} {
		request := &http.Request{RemoteAddr: test.remote, Header: http.Header{}}
		if test.forwarded != "" {
			request.Header.Set("X-Forwarded-For", test.forwarded)
		}
		if got := newClientLimiter(1, test.trustProxy).client(request); got.String() != test.wanted {
			t.Errorf("%+v: got %s", test, got)
		}
	}
}
