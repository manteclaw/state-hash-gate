import io, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import state_hash_gate as g

class TestGate(unittest.TestCase):
    def run_gate(self, mode, data, state):
        old = sys.stdin
        sys.stdin = io.TextIOWrapper(io.BytesIO(data))
        try:
            return g.main([mode, "--key", "job1", "--state-dir", state])
        finally:
            sys.stdin = old
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_gate("check", b'{"a":1}', d), 10)   # first run
            self.assertEqual(self.run_gate("commit", b'{"a":1}', d), 0)
            self.assertEqual(self.run_gate("check", b'{ "a" : 1 }', d), 0)  # canonical
            self.assertEqual(self.run_gate("check", b'{"a":2}', d), 10)   # changed
    def test_empty_fails_open(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_gate("check", b"  ", d), 2)
    def test_bad_key(self):
        with self.assertRaises(ValueError):
            g.state_path("../escape", "/tmp")
    def test_digest_stable(self):
        self.assertEqual(g.digest(b'{"b":2,"a":1}'), g.digest(b'{"a":1,"b":2}'))
if __name__ == "__main__":
    unittest.main()
