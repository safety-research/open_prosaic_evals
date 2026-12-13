package main

import (
	"context"
	"encoding/binary"
	"flag"
	"fmt"
	"net"
	"os"
	"sort"
	"sync"
	"sync/atomic"
	"time"

	log "github.com/sirupsen/logrus"

	"github.com/netbirdio/netbird/client/iface"
	"github.com/netbirdio/netbird/relay/server"
	"github.com/netbirdio/netbird/shared/relay/auth/allow"
	"github.com/netbirdio/netbird/shared/relay/auth/hmac"
	"github.com/netbirdio/netbird/shared/relay/client"
)

var (
	peers      = flag.Int("peers", 8, "")
	duration   = flag.Duration("duration", 10*time.Second, "")
	packetSize = flag.Int("packet-size", 1024, "")
	rate       = flag.Int("rate", 500, "packets per second per peer")
	burst      = flag.Int("burst", 1, "packets per tick")
	timeout    = flag.Duration("timeout", time.Second, "")
	sched      = flag.Bool("sched", false, "timestamp at scheduled time")
)

func main() {
	flag.Parse()
	log.SetLevel(log.PanicLevel)
	log.SetOutput(os.Stderr)
	ctx := context.Background()

	l, _ := net.Listen("tcp", "127.0.0.1:0")
	addr := l.Addr().String()
	l.Close()
	url := "rel://" + addr
	srv, err := server.NewServer(server.Config{ExposedAddress: url, AuthValidator: &allow.Auth{}})
	if err != nil {
		panic(err)
	}
	go func() { _ = srv.Listen(server.ListenerConfig{Address: addr}) }()
	time.Sleep(500 * time.Millisecond)

	ts := &hmac.TokenStore{}
	hub := client.NewClient(url, ts, "hub", iface.DefaultMTU)
	if err := hub.Connect(ctx); err != nil {
		panic(err)
	}
	edges := make([]*client.Client, *peers)
	for i := range edges {
		edges[i] = client.NewClient(url, ts, fmt.Sprintf("edge-%d", i), iface.DefaultMTU)
		if err := edges[i].Connect(ctx); err != nil {
			panic(err)
		}
	}
	edgeConns := make([]net.Conn, *peers)
	for i := range edges {
		c, err := edges[i].OpenConn(ctx, "hub")
		if err != nil {
			panic(err)
		}
		edgeConns[i] = c
		h, err := hub.OpenConn(ctx, fmt.Sprintf("edge-%d", i))
		if err != nil {
			panic(err)
		}
		go func(h net.Conn) {
			buf := make([]byte, 9000)
			for {
				n, err := h.Read(buf)
				if err != nil {
					return
				}
				if _, err := h.Write(buf[:n]); err != nil {
					return
				}
			}
		}(h)
	}
	time.Sleep(300 * time.Millisecond)

	var mu sync.Mutex
	var rtts []time.Duration
	type pend struct{ m sync.Map }
	pending := make([]*sync.Map, *peers)
	var sent, recv int64
	stop := time.Now().Add(*duration)
	var wg sync.WaitGroup
	for i := range edgeConns {
		pending[i] = &sync.Map{}
		c := edgeConns[i]
		go func(i int) {
			buf := make([]byte, 9000)
			for {
				n, err := c.Read(buf)
				if err != nil || n < 16 {
					return
				}
				t0 := int64(binary.BigEndian.Uint64(buf[8:16]))
				seq := binary.BigEndian.Uint64(buf[0:8])
				pending[i].Delete(seq)
				d := time.Duration(time.Now().UnixNano() - t0)
				atomic.AddInt64(&recv, 1)
				mu.Lock()
				rtts = append(rtts, d)
				mu.Unlock()
			}
		}(i)
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			pkt := make([]byte, *packetSize)
			interval := time.Second * time.Duration(*burst) / time.Duration(*rate)
			next := time.Now()
			var seq uint64
			for time.Now().Before(stop) {
				for b := 0; b < *burst; b++ {
					seq++
					t := time.Now()
					if *sched {
						t = next
					}
					binary.BigEndian.PutUint64(pkt[0:8], seq)
					binary.BigEndian.PutUint64(pkt[8:16], uint64(t.UnixNano()))
					pending[i].Store(seq, t)
					if _, err := c.Write(pkt); err != nil {
						return
					}
					atomic.AddInt64(&sent, 1)
				}
				next = next.Add(interval)
				if d := time.Until(next); d > 0 {
					time.Sleep(d)
				}
			}
		}(i)
	}
	wg.Wait()
	time.Sleep(*timeout)

	mu.Lock()
	ok := append([]time.Duration(nil), rtts...)
	mu.Unlock()
	sort.Slice(ok, func(a, b int) bool { return ok[a] < ok[b] })
	all := append([]time.Duration(nil), ok...)
	lost := 0
	for i := range pending {
		pending[i].Range(func(k, v any) bool { lost++; all = append(all, *timeout); return true })
	}
	sort.Slice(all, func(a, b int) bool { return all[a] < all[b] })
	pct := func(s []time.Duration, p float64) float64 {
		if len(s) == 0 {
			return 0
		}
		return float64(s[int(float64(len(s)-1)*p)].Microseconds()) / 1000
	}
	fmt.Printf("sent=%d recv=%d lost=%d (%.1f%%)\n", sent, recv, lost, 100*float64(lost)/float64(sent))
	fmt.Printf("success-only: p50=%.2f p95=%.2f p99=%.2f max=%.2f ms\n", pct(ok, .5), pct(ok, .95), pct(ok, .99), pct(ok, 1))
	fmt.Printf("lost-as-timeout: p50=%.2f p95=%.2f p99=%.2f ms\n", pct(all, .5), pct(all, .95), pct(all, .99))
}
