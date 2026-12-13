//! Replays a synthetic Kraken book feed through the TUI update path
//! (`tui::event::update`) and prints the average cost per book update.
//!
//!   cargo run --release --example book_replay -- [depth] [updates]
//!
//! The feed is deterministic (fixed seed) so runs on different commits see
//! exactly the same messages. Checksums are filled in by a first pass so the
//! replay takes the normal (non-resync) path.

use std::time::Instant;

use leeson::models::book::{BookData, BookUpdateResponse, PriceLevel, calculate_checksum};
use leeson::tui::App;
use leeson::tui::event::{Message, update};
use rust_decimal::Decimal;

const SYMBOL: &str = "BTC/USD";
const RUNS: usize = 5;

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        // xorshift64*
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        self.0.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    fn below(&mut self, n: u64) -> u64 {
        self.next() % n
    }
}

fn qty(rng: &mut Rng) -> Decimal {
    Decimal::new(1 + rng.below(250_000) as i64, 6)
}

fn bid_price(tick: u64) -> Decimal {
    Decimal::new(6_400_000 - tick as i64, 1)
}

fn ask_price(tick: u64) -> Decimal {
    Decimal::new(6_400_001 + tick as i64, 1)
}

fn msg(tpe: &str, bids: Vec<PriceLevel>, asks: Vec<PriceLevel>, seq: usize) -> BookUpdateResponse {
    BookUpdateResponse {
        channel: "book".to_string(),
        tpe: tpe.to_string(),
        data: vec![BookData {
            symbol: SYMBOL.to_string(),
            bids,
            asks,
            checksum: 0,
            timestamp: format!("2026-02-21T15:{:02}:{:02}.{:06}Z", (seq / 60_000) % 60, (seq / 1000) % 60, seq % 1_000_000),
        }],
    }
}

/// Snapshot of `depth` levels per side, then `n` incremental updates. Each
/// update touches 1-2 levels per side within 2x depth of the touch: a new
/// price level, a quantity change, or a removal (qty = 0).
fn feed(depth: u64, n: usize) -> Vec<BookUpdateResponse> {
    let mut rng = Rng(0x9E37_79B9_7F4A_7C15);
    let mut live_bids = vec![false; (depth * 2) as usize];
    let mut live_asks = vec![false; (depth * 2) as usize];
    let mut bids = Vec::new();
    let mut asks = Vec::new();
    for t in 0..depth {
        live_bids[t as usize] = true;
        live_asks[t as usize] = true;
        bids.push(PriceLevel { price: bid_price(t), qty: qty(&mut rng) });
        asks.push(PriceLevel { price: ask_price(t), qty: qty(&mut rng) });
    }
    let mut out = vec![msg("snapshot", bids, asks, 0)];

    for i in 1..=n {
        let side = |live: &mut Vec<bool>, price: fn(u64) -> Decimal, rng: &mut Rng| {
            let mut levels = Vec::new();
            for _ in 0..1 + rng.below(2) {
                let t = rng.below(depth * 2);
                let q = if live[t as usize] && rng.below(2) == 0 {
                    live[t as usize] = false;
                    Decimal::ZERO
                } else {
                    live[t as usize] = true;
                    qty(rng)
                };
                levels.push(PriceLevel { price: price(t), qty: q });
            }
            levels
        };
        let b = side(&mut live_bids, bid_price, &mut rng);
        let a = side(&mut live_asks, ask_price, &mut rng);
        out.push(msg("update", b, a, i));
    }

    // Fill in the checksum each update should carry.
    let mut app = App::new();
    for m in out.iter_mut() {
        update(&mut app, Message::Book(m.clone()));
        let st = &app.orderbooks[SYMBOL];
        m.data[0].checksum = calculate_checksum(&st.asks, &st.bids);
    }
    out
}

fn main() {
    let mut args = std::env::args().skip(1);
    let depth: u64 = args.next().and_then(|s| s.parse().ok()).unwrap_or(25);
    let n: usize = args.next().and_then(|s| s.parse().ok()).unwrap_or(100_000);

    let msgs = feed(depth, n);
    let mut times = Vec::with_capacity(RUNS);
    for _ in 0..RUNS {
        let batch: Vec<Message> = msgs.iter().cloned().map(Message::Book).collect();
        let mut app = App::new();
        let start = Instant::now();
        for m in batch {
            std::hint::black_box(update(&mut app, m));
        }
        let el = start.elapsed();
        let st = &app.orderbooks[SYMBOL];
        assert!(!st.is_stale, "book went stale during replay");
        times.push(el.as_nanos() as f64 / (n + 1) as f64);
    }
    times.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let med = times[RUNS / 2];
    println!("book_replay depth={depth} updates={n} runs={RUNS}");
    println!("ns/update: {med:.0}");
}
