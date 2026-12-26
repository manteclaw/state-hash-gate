# state-hash-gate

Free, open-source (MIT), single-file, dependency-free Python. A hash
gate for watch/scan cron jobs: gather a cheap snapshot first, and only
do the expensive deep-dive (agent run, API crawl, report) when the
snapshot actually changed.

## Why

Polling jobs burn tokens/compute re-reading unchanged state. This gate
hashes a cheap snapshot (counts, ids, statuses) and tells the caller
whether anything changed since the last *completed* run.

## Usage

```sh
snapshot_cmd | python3 state_hash_gate.py check --key my-job
# exit 0  = UNCHANGED -> stay silent, end run
# exit 10 = CHANGED / first run -> do the deep-dive
# exit 2  = gate error -> fail open, treat as CHANGED (never skip silently)

# Only after the deep-dive/report for that snapshot completes:
snapshot_cmd | python3 state_hash_gate.py commit --key my-job
```

Committing only after success means a failed run re-detects the change
next time instead of swallowing it.

## Semantics

- JSON snapshots are canonicalized (sorted keys, compact) before
  hashing, so key order and whitespace never cause false changes.
  Non-JSON input is hashed as raw bytes (surrounding whitespace stripped).
- Keep volatile fields (timestamps, run ids) out of the snapshot --
  the caller owns snapshot design.
- State lives in `--state-dir`, else `$STATE_HASH_GATE_DIR`, else
  `~/.state-hash-gate/<key>.json`. Only the SHA-256 hash and timestamps
  are stored, never the raw snapshot.
- Keys are validated (`[A-Za-z0-9._-]`, max 81 chars); path traversal
  is rejected. State writes are atomic (tmp file + rename).

## Install / test

No dependencies (stdlib only, Python 3.8+). Copy `state_hash_gate.py`
into your project, or clone and run from the repo root.

```sh
python3 -m unittest discover -s tests -v
```

## License

MIT -- see [LICENSE](LICENSE). This is a free tool; it is not a paid product.
