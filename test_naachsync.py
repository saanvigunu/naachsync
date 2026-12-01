#!/usr/bin/env python3
"""Tests for naachsync. Stdlib only: python3 -m unittest -v"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import naachsync as ns


def run_cli(argv):
    buf = io.StringIO()
    err = None
    with redirect_stdout(buf):
        try:
            ns.main(argv)
        except SystemExit as e:
            err = e
    return buf.getvalue(), err


class NaachSyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = os.path.join(self.tmp.name, "routines.json")

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *cli_args):
        return run_cli(["--data", self.data, *cli_args])

    def new_routine(self, name="opener", bpm="100"):
        argv = ["new", name]
        if bpm is not None:
            argv += ["--bpm", bpm]
        out, err = self.cli(*argv)
        self.assertIsNone(err, msg=out)

    def add_move(self, name, start, counts, formation=None, routine="opener"):
        argv = ["add", routine, "--name", name, "--start", str(start),
                "--counts", str(counts)]
        if formation:
            argv += ["--formation", formation]
        out, err = self.cli(*argv)
        self.assertIsNone(err, msg=out)

    def read_data(self):
        with open(self.data, "r", encoding="utf-8") as f:
            return json.load(f)

    def test_new_routine(self):
        self.new_routine()
        data = self.read_data()
        self.assertEqual(data["routines"]["opener"]["bpm"], 100)
        self.assertEqual(data["routines"]["opener"]["moves"], [])

    def test_new_rejects_duplicate(self):
        self.new_routine()
        _, err = self.cli("new", "opener", "--bpm", "100")
        self.assertIsNotNone(err)

    def test_add_stores_move_and_range(self):
        self.new_routine()
        self.add_move("bhangra burst", 25, 16)
        moves = self.read_data()["routines"]["opener"]["moves"]
        self.assertEqual(moves[0]["start"], 25)
        self.assertEqual(moves[0]["counts"], 16)
        self.assertEqual(moves[0]["formation"], "full team")

    def test_add_rejects_bad_counts(self):
        self.new_routine()
        _, err = self.cli("add", "opener", "--name", "x", "--start", "0", "--counts", "8")
        self.assertIsNotNone(err)
        _, err = self.cli("add", "opener", "--name", "x", "--start", "1", "--counts", "0")
        self.assertIsNotNone(err)

    def test_add_rejects_unknown_routine(self):
        _, err = self.cli("add", "ghost", "--name", "x", "--start", "1", "--counts", "8")
        self.assertIsNotNone(err)

    def test_timeline_orders_by_count(self):
        self.new_routine()
        self.add_move("second", 9, 8)
        self.add_move("first", 1, 8)
        out, _ = self.cli("timeline", "opener")
        self.assertLess(out.index("first"), out.index("second"))

    def test_timeline_empty_is_honest(self):
        self.new_routine()
        out, _ = self.cli("timeline", "opener")
        self.assertIn("no moves yet", out)

    def test_sync_math(self):
        # 100 bpm -> each count is 0.6s; count 9 starts at 4.8s = 0:04.8
        self.new_routine(bpm="100")
        self.add_move("hit", 9, 8)
        out, _ = self.cli("sync", "opener")
        self.assertIn("0:04.8", out)

    def test_sync_requires_bpm(self):
        self.new_routine(bpm=None)
        self.add_move("hit", 1, 8)
        _, err = self.cli("sync", "opener")
        self.assertIsNotNone(err)

    def test_check_flags_overlap_same_formation(self):
        self.new_routine()
        self.add_move("a", 1, 8, formation="front line")
        self.add_move("b", 5, 8, formation="front line")
        out, _ = self.cli("check", "opener")
        self.assertIn("overlap", out)

    def test_check_ignores_overlap_across_formations(self):
        self.new_routine()
        self.add_move("a", 1, 8, formation="front line")
        self.add_move("b", 5, 8, formation="back line")
        out, _ = self.cli("check", "opener")
        self.assertNotIn("overlap in", out)

    def test_check_flags_long_gap(self):
        self.new_routine()
        self.add_move("a", 1, 8)
        self.add_move("b", 25, 8)  # counts 9-24 empty = 16 counts
        out, _ = self.cli("check", "opener")
        self.assertIn("gap", out)
        self.assertIn("16 counts", out)

    def test_check_clean_routine(self):
        self.new_routine()
        self.add_move("a", 1, 8)
        self.add_move("b", 9, 8)
        out, _ = self.cli("check", "opener")
        self.assertIn("no overlaps or long gaps", out)

    def test_sample_is_labeled_fictional_and_usable(self):
        sample_path = os.path.join(self.tmp.name, "sample.json")
        out, err = run_cli(["--data", sample_path, "sample"])
        self.assertIsNone(err)
        with open(sample_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.assertIn("FICTIONAL", data["notice"])
        self.assertIn("FICTIONAL", out)
        out, _ = run_cli(["--data", sample_path, "timeline", "fictional-opener"])
        self.assertIn("bhangra burst", out)
        out, _ = run_cli(["--data", sample_path, "sync", "fictional-opener"])
        self.assertIn("0:00.0", out)

    def test_sample_refuses_to_overwrite(self):
        self.new_routine()
        _, err = self.cli("sample")
        self.assertIsNotNone(err)


if __name__ == "__main__":
    unittest.main()
