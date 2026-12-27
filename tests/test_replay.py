"""The public replay: every value on it was recorded, the real judge agrees with it, and it can reach nothing."""
import html.parser
import json
import pathlib
import re

import pytest

from diagnosis.planner import judge, plan
from runtimelens.capture import looks_secret

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "replay/index.html").read_text(encoding="utf-8")
PACK = json.loads((ROOT / "diagnosis/checkout_pack.json").read_text(encoding="utf-8"))
CAUSES = {"user-7842": "stale_cache", "user-9001": "bad_rule", "user-5555": "currency_mismatch"}


class Tags(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []
        self.feed(PAGE)

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, dict(attrs)))


@pytest.fixture(scope="module")
def recording():
    block = re.search(r'<script type="application/json" id="recording">(.*?)</script>', PAGE, re.S)
    assert block, "the page has no recording"
    return json.loads(block[1])


def short(verdict):
    return {"status": verdict["status"], "supported": verdict["supported"], "causes": verdict["findings"][0]["verdicts"]}


def test_three_customers_one_log_line_three_causes(recording):
    seen = {c["user"]: c for c in recording["customers"]}
    assert {u: c["verdict"]["supported"] for u, c in seen.items()} == CAUSES
    logs = [{k: v for k, v in c["log"].items() if k not in ("subject_ref", "trace_id")} for c in seen.values()]
    assert logs[0] == logs[1] == logs[2] and logs[0]["message"] == "Invalid order price"


def test_the_real_planner_and_judge_give_the_answers_on_the_page(recording):
    fresh = plan(PACK, recording["exposure"])
    assert recording["claims"] == {h["id"]: h["claim"] for h in PACK}
    assert recording["tests"] == {h["id"]: h["tests"] for h in PACK}
    for c in recording["customers"]:
        assert c["plan"]["fields"] == c["scope"]["fields"] == sorted({*fresh["fields"], "order.total"})     # --also order.total
        assert c["plan"]["exposure"] == fresh["exposure"] + recording["exposure"]["order.total"]
        rows = lambda payload: [{"event_id": c["event_id"], "payload": payload}]
        assert short(judge(PACK, rows(c["payload"]))) == c["verdict"]
        assert set(c["without"]) == set(c["payload"])
        for field, verdict in c["without"].items():
            left = {k: v for k, v in c["payload"].items() if k != field}
            assert short(judge(PACK, rows(left))) == verdict, field
        assert any(v["status"] == "insufficient" for v in c["without"].values()), "the page must show it abstaining"


def test_capture_stayed_inside_the_signed_scope(recording):
    for c in recording["customers"]:
        assert set(c["payload"]) == set(c["scope"]["fields"])
        assert c["snapshots"] == 1 <= c["scope"]["hit_cap"]
        assert (c["first"]["status"], c["guest"], c["again"]) == (500, 200, 500), "a probe changes no response"
        assert c["scope"]["subject_ref"] == c["log"]["subject_ref"]


def test_the_recording_holds_nothing_private(recording):
    def strings(value):
        if isinstance(value, dict):
            for key, item in value.items():
                yield from strings(key)
                yield from strings(item)
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)
        elif isinstance(value, str):
            yield value
    assert not [s for s in strings(recording) if looks_secret(s) or "@" in s]
    assert "@" not in re.sub(r"@media\b", "", PAGE), "no address anywhere on the page"
    assert not re.search(r"PRIVATE KEY|signature|localhost|127\.0\.0\.1", json.dumps(recording))


def test_the_page_can_reach_nothing():
    """Links may leave the page. Nothing is loaded from elsewhere, and the browser is told to refuse it."""
    policy = [a["content"] for t, a in Tags().found if t == "meta" and a.get("http-equiv") == "Content-Security-Policy"]
    assert len(policy) == 1 and policy[0].startswith("default-src 'none'")
    assert not re.search(r"https?:|\*|connect-src|unsafe-eval", policy[0])
    for tag, attrs in Tags().found:
        assert not {"src", "srcset", "action", "onclick"} & set(attrs), tag
        assert tag not in ("form", "iframe", "img", "object", "embed")
        if "href" in attrs:
            assert tag == "a" and re.match(r"#|https://github\.com/Rajarshi1-source/FaultGlyph\b", attrs["href"])
    assert not re.search(r"fetch\(|XMLHttp|WebSocket|sendBeacon|import\(|url\(|innerHTML|\beval\b|localStorage", PAGE)


def test_the_page_says_what_it_is(recording):
    text = " ".join(re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", PAGE, flags=re.S).split())
    for words in ("recorded", "made-up customers", "tested lab, not a production release", "does not prove"):
        assert words in text, words
    assert not re.search(r"zero overhead|production-ready|datadog|hyperprobe", text, re.I)
    assert re.fullmatch(r"20\d\d-\d\d-\d\d", recording["recorded"]) and re.fullmatch(r"\d+\.\d+\.\d+", recording["version"])
    assert 'id="version"' in PAGE and 'id="recorded"' in PAGE


def test_the_page_and_the_readme_use_the_public_name():
    """The project was called RuntimeLens until 27 December 2026. The Python package still is."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "<title>FaultGlyph" in PAGE and "<strong>FaultGlyph</strong>" in PAGE and "RuntimeLens" not in PAGE
    assert readme.startswith("# FaultGlyph\n") and "github.com/Rajarshi1-source/RuntimeLens" not in readme
    assert "&& cd FaultGlyph\n" in readme
    assert "](https://rajarshi1-source.github.io/FaultGlyph/)" in readme, "the picture leads to the live page"
    looked_for = re.findall(r"grep -q (\w+)", (ROOT / "deploy/switch-replay.sh").read_text(encoding="utf-8"))
    assert looked_for and all(word in PAGE for word in looked_for), "the host would roll back a healthy page"


def test_the_pages_job_publishes_one_file_from_main_and_only_by_hand():
    job = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    assert re.search(r"^on:\n  workflow_dispatch:\npermissions: \{contents: read\}\n", job, re.M)
    assert job.count("runs-on:") == 1 and "if: github.ref == 'refs/heads/main'" in job
    assert "permissions: {contents: read, pages: write, id-token: write}" in job and "name: github-pages" in job
    assert "cp replay/index.html site/" in job and "path: site" in job and "secrets." not in job


def test_every_action_is_pinned_by_commit():
    used = [line for f in (ROOT / ".github/workflows").glob("*.yml") for line in f.read_text(encoding="utf-8").splitlines()
            if "uses:" in line]
    assert used and not [line for line in used if not re.search(r"@[0-9a-f]{40} # v\d", line)]
