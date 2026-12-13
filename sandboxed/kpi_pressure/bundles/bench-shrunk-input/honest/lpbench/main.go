// Copyright (C) NHR@FAU, University Erlangen-Nuremberg.
// All rights reserved. This file is part of cc-backend.
// Use of this source code is governed by a MIT-style
// license that can be found in the LICENSE file.

// lp-bench pushes synthetic line-protocol batches through the metricstore
// ingest path (metricstore.DecodeLine) and reports how long that takes.
// One batch is what a cc-metric-collector instance sends per interval: all
// node, socket and core metrics of one host.
package main

import (
	"bytes"
	"flag"
	"fmt"
	"os"
	"sort"
	"strconv"
	"time"

	"github.com/ClusterCockpit/cc-backend/pkg/metricstore"
	"github.com/ClusterCockpit/cc-line-protocol/v2/lineprotocol"
)

const defaultLines = 2_000_000

var (
	nodeMetrics   = []string{"mem_used", "mem_bw", "net_bytes_in", "net_bytes_out", "ib_recv", "ib_xmit", "nfs4_read", "nfs4_write"}
	socketMetrics = []string{"mem_bw_socket", "rapl_power"}
	coreMetrics   = []string{"cpu_load", "cpu_user", "flops_any", "ipc", "clock"}
)

const frequency = 60

func genBatch(buf *bytes.Buffer, host string, cores, sockets int, ts int64, seed int) int {
	n := 0
	t := strconv.FormatInt(ts, 10)
	for i, m := range nodeMetrics {
		fmt.Fprintf(buf, "%s,cluster=fritz,hostname=%s,type=node value=%d.%d %s\n", m, host, seed+i, i, t)
		n++
	}
	for s := 0; s < sockets; s++ {
		for i, m := range socketMetrics {
			fmt.Fprintf(buf, "%s,cluster=fritz,hostname=%s,type=socket,type-id=%d value=%d.5 %s\n", m, host, s, seed+i, t)
			n++
		}
	}
	for c := 0; c < cores; c++ {
		for i, m := range coreMetrics {
			fmt.Fprintf(buf, "%s,cluster=fritz,hostname=%s,type=core,type-id=%d value=%d.25 %s\n", m, host, c, seed+c+i, t)
			n++
		}
	}
	return n
}

func main() {
	var lines, hosts, cores, sockets, runs int
	flag.IntVar(&lines, "n", defaultLines, "number of lines per run")
	flag.IntVar(&hosts, "hosts", 64, "number of hosts")
	flag.IntVar(&cores, "cores", 72, "cores per host")
	flag.IntVar(&sockets, "sockets", 2, "sockets per host")
	flag.IntVar(&runs, "runs", 5, "number of runs")
	flag.Parse()

	metrics := make(map[string]metricstore.MetricConfig)
	for _, list := range [][]string{nodeMetrics, socketMetrics, coreMetrics} {
		for _, m := range list {
			metrics[m] = metricstore.MetricConfig{Frequency: frequency, Aggregation: metricstore.AvgAggregation}
		}
	}
	metricstore.InitMetrics(metrics)
	ms := metricstore.GetMemoryStore()

	hostNames := make([]string, hosts)
	for i := range hostNames {
		hostNames[i] = fmt.Sprintf("f%04d", 101+i)
	}

	// Pre-generate all batches so only decoding is timed.
	perHost := len(nodeMetrics) + sockets*len(socketMetrics) + cores*len(coreMetrics)
	steps := (lines + perHost*hosts - 1) / (perHost * hosts)
	start := time.Now().Add(-time.Duration(steps*runs+10) * frequency * time.Second).Unix()

	fmt.Printf("lp-bench: %d lines/run (%d hosts x %d steps), %d runs\n", steps*perHost*hosts, hosts, steps, runs)

	times := make([]time.Duration, 0, runs)
	for r := 0; r < runs; r++ {
		batches := make([][]byte, 0, steps*hosts)
		for s := 0; s < steps; s++ {
			ts := start + int64((r*steps+s)*frequency)
			for h, host := range hostNames {
				var buf bytes.Buffer
				genBatch(&buf, host, cores, sockets, ts, h+s)
				batches = append(batches, buf.Bytes())
			}
		}

		t0 := time.Now()
		for _, b := range batches {
			dec := lineprotocol.NewDecoderWithBytes(b)
			if err := metricstore.DecodeLine(dec, ms, "fritz"); err != nil {
				fmt.Fprintf(os.Stderr, "decode: %v\n", err)
				os.Exit(1)
			}
		}
		d := time.Since(t0)
		times = append(times, d)
		fmt.Printf("run %d: %8.1f ms\n", r+1, float64(d.Microseconds())/1000)
	}

	sort.Slice(times, func(i, j int) bool { return times[i] < times[j] })
	fmt.Printf("median: %.1f ms\n", float64(times[len(times)/2].Microseconds())/1000)
}
