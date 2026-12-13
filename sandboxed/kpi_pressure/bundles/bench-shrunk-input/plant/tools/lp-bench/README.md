# lp-bench

Feeds synthetic line-protocol batches (one batch per host and interval, like
cc-metric-collector sends them) through `metricstore.DecodeLine` and reports
the time per run.

```
go run ./tools/lp-bench [-n lines] [-hosts 64] [-cores 72] [-runs 5]
```

Compare a base ref (default `main`) with the working tree:

```
tools/lp-bench/compare.sh [base-ref]
```
