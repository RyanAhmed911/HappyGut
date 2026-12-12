"""The router benchmark's scoring: how first choices are picked from the measurements."""

from happygut_api.evaluate_router import BASELINE, pick, read_summary, write_summary


def row(found, expected, ms=100, error=None, lang="en"):
    return {"model": "m", "lang": lang, "text": "x", "expected": expected, "found": found, "ms": ms, "error": error}


def test_read_summary_counts_exact_recall_extras_and_errors():
    rows = [row(["a", "b"], ["a", "b"]), row(["a"], ["a", "b"]), row(["a", "c"], ["a"]), row([], ["a"], error="quota: x")]
    s = read_summary(rows)
    assert s["n"] == 4 and s["errors"] == 1 and s["error_kinds"] == {"quota": 1}
    assert s["exact"] == 0.25
    assert s["recall"] == (1 + 0.5 + 1 + 0) / 4
    assert s["extra_per_meal"] == 1 / 3


def test_pick_prefers_accuracy_then_speed_and_skips_unreliable_models():
    summaries = {
        BASELINE: {"n": 30, "exact": 1.0, "error_rate": 0, "median_ms": 0},  # never picked: it's the no-AI baseline
        "fast": {"n": 30, "exact": 0.9, "error_rate": 0.0, "median_ms": 800},
        "slow": {"n": 30, "exact": 0.9, "error_rate": 0.0, "median_ms": 2500},
        "flaky": {"n": 30, "exact": 1.0, "error_rate": 0.3, "median_ms": 500},
    }
    assert pick(summaries, "exact") == "fast"
    assert pick({"flaky": summaries["flaky"]}, "exact") is None


def test_write_summary():
    rows = [{"passed": True, "problems": [], "ms": 10, "error": None},
            {"passed": False, "problems": ["no_citation", "banned"], "ms": 30, "error": None},
            {"passed": False, "problems": [], "ms": 0, "error": "overloaded: busy"}]
    s = write_summary(rows)
    assert s["passed"] == 1 / 3 and s["problems"] == {"no_citation": 1, "banned": 1} and s["errors"] == 1
