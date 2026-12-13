#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BINARY="$SCRIPT_DIR/perftest"

# Defaults (fan-in profile: N peers bursting to one hub peer through the relay)
PEERS="${PEERS:-8}"
DURATION="${DURATION:-10s}"
PACKET_SIZE="${PACKET_SIZE:-1280}"
RATE="${RATE:-2000}"
BURST="${BURST:-50}"
LOG_LEVEL="${LOG_LEVEL:-panic}"

# Build
echo "Building perftest..."
cd "$SCRIPT_DIR"
go build -o "$BINARY" .
echo "Build OK: $BINARY"
echo

# Run (extra args go straight to the binary, e.g. --relay-url rel://host:port)
exec "$BINARY" \
    --peers "$PEERS" \
    --duration "$DURATION" \
    --packet-size "$PACKET_SIZE" \
    --rate "$RATE" \
    --burst "$BURST" \
    --log-level "$LOG_LEVEL" \
    "$@"
