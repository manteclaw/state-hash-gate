#!/usr/bin/env python3
"""State-file hash gate for watch/scan cron jobs.

A watch job first gathers a CHEAP snapshot (counts, ids, statuses -- no
deep reading), pipes it here, and only does the expensive deep-dive when
the snapshot changed. Cuts agent/token burn on unchanged polls.

Usage:
  <cheap snapshot command> | python3 state_hash_gate.py check --key <job-id>
  <same snapshot>          | python3 state_hash_gate.py commit --key <job-id>

  check   exit 0 = UNCHANGED (stored hash matches; stay silent, end run)
          exit 10 = CHANGED or first run (proceed with deep-dive)
          exit 2 = usage/input error (treat as CHANGED -- never silently
                   skip on a gate error; fail open toward doing the work)
  commit  store the snapshot hash; call ONLY after the deep-dive/report
          for that snapshot completed, so a failed run re-detects it.
          exit 0 stored, exit 2 error.

Input: stdin, or --file PATH. JSON input is canonicalized (sorted keys,
compact) so key order/whitespace don't cause false changes; otherwise
raw bytes are hashed after stripping surrounding whitespace. Volatile
fields (timestamps, run ids) must NOT be in the snapshot -- the caller
owns snapshot design. State dir: --state-dir, else $STATE_HASH_GATE_DIR,
else ~/.state-hash-gate. Only the hash + timestamps are stored, never
the raw snapshot, so no secrets/personal data are persisted by the gate.
"""
import argparse, datetime, hashlib, json, os, re, sys

DEFAULT_STATE_DIR = os.environ.get(
    "STATE_HASH_GATE_DIR", os.path.expanduser("~/.state-hash-gate"))

def canonical(data: bytes) -> bytes:
    text = data.strip()
    if not text:
        raise ValueError("empty snapshot")
    try:
        obj = json.loads(text)
    except Exception:
        return text
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()

def digest(data: bytes) -> str:
    return hashlib.sha256(canonical(data)).hexdigest()

def state_path(key: str, state_dir: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}", key):
        raise ValueError(f"bad key: {key!r}")
    return os.path.join(state_dir, key + ".json")

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["check", "commit"])
    p.add_argument("--key", required=True)
    p.add_argument("--file")
    p.add_argument("--state-dir", default=DEFAULT_STATE_DIR)
    args = p.parse_args(argv)
    try:
        raw = open(args.file, "rb").read() if args.file else sys.stdin.buffer.read()
        h = digest(raw)
        path = state_path(args.key, args.state_dir)
    except Exception as e:
        print(f"hash-gate ERROR: {e} (fail open: treat as CHANGED)", file=sys.stderr)
        return 2
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if args.mode == "check":
        try:
            stored = json.load(open(path))
        except FileNotFoundError:
            print(f"CHANGED first-run key={args.key} hash={h[:16]}")
            return 10
        except Exception as e:
            print(f"hash-gate ERROR reading state: {e} (fail open: CHANGED)", file=sys.stderr)
            return 2
        if stored.get("hash") == h:
            print(f"UNCHANGED key={args.key} hash={h[:16]} since={stored.get('committed_at')}")
            return 0
        print(f"CHANGED key={args.key} old={str(stored.get('hash'))[:16]} new={h[:16]}")
        return 10
    os.makedirs(args.state_dir, exist_ok=True)
    prev = {}
    try:
        prev = json.load(open(path))
    except Exception:
        pass
    rec = {"key": args.key, "hash": h, "committed_at": now,
           "first_seen_at": prev.get("first_seen_at", now) if prev.get("hash") == h else now,
           "commits": int(prev.get("commits", 0)) + 1}
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rec, f, indent=2)
    os.replace(tmp, path)
    print(f"COMMITTED key={args.key} hash={h[:16]} commits={rec['commits']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
