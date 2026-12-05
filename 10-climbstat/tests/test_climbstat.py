import json, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import climbstat as cs  # noqa: E402

CLI = [sys.executable, "-I", str(HERE / "climbstat.py")]


def run(*args):
    return subprocess.run(CLI + list(args), capture_output=True, text=True)


class Split(unittest.TestCase):
    def test_split_is_stable_and_disjoint(self):
        rows = [{"id": f"c{i}"} for i in range(200)]
        t1, s1 = cs.split(rows, 0.3, "id")
        t2, s2 = cs.split(list(reversed(rows)), 0.3, "id")
        self.assertEqual({r["id"] for r in s1}, {r["id"] for r in s2})
        self.assertFalse({r["id"] for r in t1} & {r["id"] for r in s1})
        self.assertTrue(40 <= len(s1) <= 80)

    def test_adding_cases_does_not_move_old_ones(self):
        old = [{"id": f"c{i}"} for i in range(50)]
        _, s_old = cs.split(old, 0.3, "id")
        _, s_new = cs.split(old + [{"id": f"x{i}"} for i in range(50)], 0.3, "id")
        self.assertTrue({r["id"] for r in s_old} <= {r["id"] for r in s_new})


class SealOpen(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "cases.jsonl").write_text("".join(json.dumps({"id": f"c{i}"}) + "\n" for i in range(40)))
        self.d = self.tmp / "split"
        self.assertEqual(run("seal", str(self.tmp / "cases.jsonl"), "--dir", str(self.d)).returncode, 0)

    def test_open_once_then_refuse(self):
        self.assertEqual(run("open", str(self.d), "--reason", "after.json").returncode, 0)
        r = run("open", str(self.d), "--reason", "peek")
        self.assertEqual(r.returncode, 4)
        self.assertEqual(run("open", str(self.d), "--reason", "v2", "--again").returncode, 0)
        self.assertEqual(len((self.d / "sealed.log").read_text().splitlines()), 2)

    def test_tamper_detected(self):
        with (self.d / "sealed.jsonl").open("a") as f:
            f.write('{"id": "planted"}\n')
        self.assertEqual(run("open", str(self.d), "--reason", "x").returncode, 3)

    def test_reseal_needs_force(self):
        self.assertEqual(run("seal", str(self.tmp / "cases.jsonl"), "--dir", str(self.d)).returncode, 2)


class Stats(unittest.TestCase):
    def test_ci_contains_mean_and_is_deterministic(self):
        vals = [1.0] * 15 + [0.0] * 9
        a, b = cs.summarize(vals), cs.summarize(vals)
        self.assertEqual(a, b)
        self.assertLessEqual(a["ci95"][0], a["mean"])
        self.assertGreaterEqual(a["ci95"][1], a["mean"])

    def test_one_case_flip_is_noise(self):
        before = [(f"c{i}", 1.0 if i < 15 else 0.0) for i in range(24)]
        after = [(k, 1.0 if k == "c15" else v) for k, v in before]
        self.assertEqual(cs.paired(before, after)["verdict"], "noise")

    def test_broad_gain_is_gain_and_loss_is_loss(self):
        before = [(f"c{i}", 0.0) for i in range(40)]
        after = [(k, 1.0 if i < 30 else 0.0) for i, (k, _) in enumerate(before)]
        self.assertEqual(cs.paired(before, after)["verdict"], "gain")
        self.assertEqual(cs.paired(after, before)["verdict"], "loss")

    def test_load_formats(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "a.json").write_text(json.dumps([1, 0, True]))
        (tmp / "b.json").write_text(json.dumps({"cases": [{"id": "x", "score": 0.5}]}))
        (tmp / "c.jsonl").write_text('{"id":"y","score":2}\n{"id":"z","score":3}\n')
        self.assertEqual([s for _, s in cs.load_scores(tmp / "a.json")], [1.0, 0.0, 1.0])
        self.assertEqual(cs.load_scores(tmp / "b.json"), [("x", 0.5)])
        self.assertEqual(cs.load_scores(tmp / "c.jsonl"), [("y", 2.0), ("z", 3.0)])


if __name__ == "__main__":
    unittest.main()
