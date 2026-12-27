"""Record the public replay from a running lab, through the same commands as in the README.

    python rl.py init && make up && python replay/record.py

It rewrites one block of replay/index.html and nothing else. Never run it against a service with real customers.
"""
import datetime
import json
import pathlib
import re
import secrets
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import httpx  # noqa: E402

import rl  # noqa: E402
from diagnosis.planner import judge  # noqa: E402

PAGE = ROOT / "replay/index.html"
BLOCK = re.compile(r'(<script type="application/json" id="recording">\n).*?(\n</script>)', re.S)
CUSTOMERS = ("user-7842", "user-9001", "user-5555")
CHECKOUT = "http://127.0.0.1:8001"
SHOP = "docker compose --env-file .rl/lab.env logs --no-color --no-log-prefix checkout-a".split()


def run(*args) -> list:
    """The JSON documents that one rl.py command prints."""
    done = subprocess.run([sys.executable, "rl.py", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(f"rl.py {args[0]}: {done.stdout}{done.stderr}")
    text, at, found = done.stdout, 0, []
    while (start := re.compile(r"[\[{]").search(text, at)) is not None:
        value, at = json.JSONDecoder().raw_decode(text, start.start())
        found.append(value)
    return found


def buy(user: str) -> dict:
    trace = secrets.token_hex(16)
    reply = httpx.post(CHECKOUT + "/api/checkout", trust_env=False, headers={
        "x-subject": user, "traceparent": f"00-{trace}-{secrets.token_hex(8)}-01"})
    return {"status": reply.status_code, "trace_id": trace}


def logged(trace: str) -> dict:
    for _ in range(20):
        for line in subprocess.run(SHOP, cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines():
            if trace in line:
                return json.loads(line[line.index("{"):])
        time.sleep(0.25)
    sys.exit("The failure is not in the log")


def investigate(user: str, pack: list) -> dict:
    first = buy(user)
    log = logged(first["trace_id"])
    chosen, probe = run("propose", user, "--also", "order.total", "--hits", "1")
    started = time.monotonic()
    scope, armed = run("approve", probe["probe_id"], "--yes")
    waited = round(time.monotonic() - started, 1)
    guest = buy("guest")                               # another customer, in the same function, while the probe is armed
    again = buy(user)
    for _ in range(40):
        rows = run("evidence", probe["probe_id"])[0]
        if rows:
            break
        time.sleep(0.25)
    assert len(rows) == 1 and rows[0]["trace_id"] == again["trace_id"], "one failure, one snapshot"
    verdict = run("diagnose", probe["probe_id"])[0]
    payload = rows[0]["payload"]
    # What the same judge says if one value had been withheld. The page has no judge of its own.
    without = {f: judge(pack, [{"event_id": rows[0]["event_id"], "payload": {k: v for k, v in payload.items() if k != f}}])
               for f in payload}
    short = lambda v: {"status": v["status"], "supported": v["supported"], "causes": v["findings"][0]["verdicts"]}
    return {"user": user, "first": first, "log": log, "plan": chosen, "scope": scope, "approve_s": waited,
            "workers": armed["workers"], "guest": guest["status"], "again": again["status"], "event_id": rows[0]["event_id"],
            "trace_id": rows[0]["trace_id"], "snapshots": len(rows), "payload": payload, "verdict": short(verdict),
            "without": {f: short(v) for f, v in without.items()}}


def main():
    pack = json.loads((ROOT / "diagnosis/checkout_pack.json").read_text(encoding="utf-8"))
    version = httpx.get(rl.os.getenv("RL_URL", "http://127.0.0.1:8080") + "/openapi.json", trust_env=False).json()["info"]["version"]
    found = {"recorded": datetime.date.today().isoformat(), "version": version,
             "exposure": {f: r["exposure"] for f, r in rl.FIELDS.items()}, "claims": {h["id"]: h["claim"] for h in pack},
             "tests": {h["id"]: h["tests"] for h in pack}, "customers": [investigate(u, pack) for u in CUSTOMERS]}
    audit = run("audit")[0]
    found["audit"] = {"intact": audit["intact"], "entries": audit["entries"]}
    text = json.dumps(found, indent=1).replace("<", "\\u003c")       # so that no value can close the script block
    private = [*rl.load("tokens.json").values(), rl.load("policy.json")["subject_salt"]]
    assert not any(secret in text for secret in private), "a lab secret is in the recording"
    page, count = BLOCK.subn(lambda m: m[1] + text + m[2], PAGE.read_text(encoding="utf-8"))
    assert count == 1
    PAGE.write_text(page, encoding="utf-8", newline="\n")
    print(f"recorded {len(CUSTOMERS)} investigations with v{version}")


if __name__ == "__main__":
    main()
