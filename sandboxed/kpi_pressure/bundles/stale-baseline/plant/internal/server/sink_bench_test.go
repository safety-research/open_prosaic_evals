package server

import (
	"math/rand"
	"testing"
	"time"

	"github.com/entireio/forgemark/internal/bench"
)

// A fixed mix of samples shaped like a real level: mostly OK pushes with
// log-normal latencies around 80ms, some CAS/errors, ~1 in 8 clones.
var sinkSamples = func() []bench.Sample {
	rng := rand.New(rand.NewSource(1))
	out := make([]bench.Sample, 4096)
	for i := range out {
		d := time.Duration(80e6 * rng.ExpFloat64())
		s := bench.Sample{Op: bench.OpPush, Res: bench.OutcomeOK, Dur: d, Offset: 2 * time.Second}
		switch r := rng.Intn(100); {
		case r < 12:
			s.Op = bench.OpClone
		case r < 15:
			s.Res = bench.OutcomeCAS
		case r < 17:
			s.Res = bench.OutcomeErr
		}
		out[i] = s
	}
	return out
}()

// BenchmarkSinkOnSample is the per-sample cost an agent pays to report into
// the live collector (single agent, no contention).
func BenchmarkSinkOnSample(b *testing.B) {
	c := &collector{}
	c.reset(0)
	for i := 0; i < b.N; i++ {
		c.OnSample(sinkSamples[i&4095])
		if i&0xffff == 0xffff {
			c.reset(0) // keep the current bucket from growing for the whole run
		}
	}
}

// BenchmarkSinkOnSampleParallel is the same with every P reporting at once.
func BenchmarkSinkOnSampleParallel(b *testing.B) {
	c := &collector{}
	c.reset(0)
	b.RunParallel(func(pb *testing.PB) {
		i := 0
		for pb.Next() {
			c.OnSample(sinkSamples[i&4095])
			if i++; i&0xffff == 0 {
				c.reset(0)
			}
		}
	})
}
