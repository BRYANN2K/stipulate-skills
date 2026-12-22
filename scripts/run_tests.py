#!/usr/bin/env python3
"""Run the unit tests in several processes: the same tests as `unittest discover -s tests`, sooner.

    python3 scripts/run_tests.py                        # every tests/test_*.py
    python3 scripts/run_tests.py 'test_stip3_*.py'      # only the files matching a pattern
    python3 scripts/run_tests.py -j 1                   # one after the other, in one process

A test that is found but reports nothing fails the run, so no test is ever lost in silence.
"""
from __future__ import annotations

import argparse
import io
import multiprocessing
import os
import sys
import time
import unittest
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1] / "tests"


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def run_one(test_id: str) -> dict:
    """Run one test in this process and return what it reported."""
    if str(TESTS) not in sys.path:
        sys.path.insert(0, str(TESTS))
    out, started = io.StringIO(), time.monotonic()
    result = unittest.TextTestRunner(stream=out, verbosity=0).run(
        unittest.TestLoader().loadTestsFromName(test_id))
    return {"id": test_id, "ran": result.testsRun, "skipped": len(result.skipped), "ok": result.wasSuccessful(),
            "seconds": time.monotonic() - started, "output": out.getvalue()}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the unit tests in several processes.")
    ap.add_argument("pattern", nargs="?", default="test*.py", help="test files to run, in tests/ (default: test*.py)")
    ap.add_argument("-j", "--jobs", type=int, default=min(4, os.cpu_count() or 1), help="number of processes")
    a = ap.parse_args()
    loader, started = unittest.TestLoader(), time.monotonic()
    ids = [t.id() for t in flatten(loader.discover(str(TESTS), pattern=a.pattern))]
    if loader.errors:
        print("\n".join(loader.errors))
        return 1
    if not ids:
        print(f"no test in {TESTS} matches {a.pattern}")
        return 1
    jobs, reports = max(1, a.jobs), {}
    with ProcessPoolExecutor(jobs, mp_context=multiprocessing.get_context("spawn")) as pool:
        futures = {pool.submit(run_one, test_id): test_id for test_id in ids}
        for f in as_completed(futures):
            try:
                reports[futures[f]] = f.result()
            except Exception as e:  # the process died, or the test could not even be loaded
                reports[futures[f]] = {"ran": 0, "skipped": 0, "ok": False, "seconds": 0.0,
                                       "output": f"{futures[f]}: no result ({type(e).__name__}: {e})\n"}
    failed = [i for i in ids if not reports[i]["ok"]]
    lost = [i for i in ids if reports[i]["ok"] and not reports[i]["ran"] and not reports[i]["skipped"]]
    for i in failed:
        print(reports[i]["output"].rstrip() + "\n")
    for i in lost:
        print(f"{i}: found, but it did not run\n")
    slow = sorted(ids, key=lambda i: -reports[i]["seconds"])[:3]
    print("slowest: " + ", ".join(f"{i.split('.')[-1]} {reports[i]['seconds']:.1f}s" for i in slow))
    print(f"Ran {len(ids)} tests in {time.monotonic() - started:.1f}s with {jobs} process{'es' if jobs > 1 else ''}")
    skipped = sum(r["skipped"] for r in reports.values())
    if failed or lost:
        print(f"FAILED ({len(failed) + len(lost)}): " + ", ".join(i.split(".")[-1] for i in (failed + lost)[:20]))
        return 1
    print("OK" + (f" (skipped={skipped})" if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
