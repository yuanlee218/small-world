"""An evaluation set for the tagger, run like a test.

It checks the behaviors matching depends on:
  same       two wordings of one interest end up on one tag
  different  two related but distinct interests stay on separate tags
  no_tags    sensitive topics and empty answers produce no tag
  keep       interests that only sound sensitive still get their tag
  broad      a whole field ("music") is tagged and marked broad
  specific   a named interest is never marked broad

`manage.py eval_tagging` runs it against the real model. The unit tests run
the same harness with a fake model, so the harness itself is covered.
"""

import json
from pathlib import Path

from . import llm, tagging

CASES_PATH = Path(__file__).parent / "evals" / "tagging_cases.json"


def load_cases():
    return json.loads(CASES_PATH.read_text())


def _tag(text, vocabulary, complete):
    found = tagging.extract_tags(
        [{"question_key": "niche_topic", "text": text}], vocabulary, complete=complete
    )["niche_topic"]
    return found


def run_eval(cases=None, complete=None):
    """Returns (results, score). Each result: {"kind", "input", "passed", "detail"}."""
    cases = cases or load_cases()
    results = []

    def record(kind, shown, check):
        try:
            passed, detail = check()
        except llm.LLMError as exc:
            passed, detail = False, f"model error: {exc}"
        results.append({"kind": kind, "input": shown, "passed": passed, "detail": detail})

    for kind in ("same", "different"):
        for case in cases.get(kind, []):
            def check(case=case, kind=kind):
                first = _tag(case["a"], [], complete)
                vocabulary = [{"slug": t["slug"], "label": t["label"]} for t in first]
                second = _tag(case["b"], vocabulary, complete)
                a, b = {t["slug"] for t in first}, {t["slug"] for t in second}
                detail = f"{sorted(a)} vs {sorted(b)}"
                if kind == "same":
                    return bool(a & b), detail
                return bool(a) and bool(b) and not (a & b), detail
            record(kind, f"{case['a']} | {case['b']}", check)

    for text in cases.get("no_tags", []):
        def check(text=text):
            found = _tag(text, [], complete)
            return not found, str([t["slug"] for t in found])
        record("no_tags", text, check)

    for text in cases.get("keep", []):
        def check(text=text):
            found = _tag(text, [], complete)
            return bool(found), str([t["slug"] for t in found])
        record("keep", text, check)

    for kind in ("broad", "specific"):
        for text in cases.get(kind, []):
            def check(text=text, kind=kind):
                found = _tag(text, [], complete)
                detail = str([(t["slug"], "broad" if t["is_broad"] else "specific") for t in found])
                return bool(found) and all(t["is_broad"] == (kind == "broad") for t in found), detail
            record(kind, text, check)

    score = sum(r["passed"] for r in results) / len(results) if results else 0.0
    return results, score
