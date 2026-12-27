# RuntimeLens v0.2.11

Release preparation: a public replay of the current version, a README that can be followed from the clone, and one wrong number that the recording showed. Tests are in `tests/test_replay.py` and `tests/test_delivery.py`.

| Area | Was | Now |
| --- | --- | --- |
| `rl.py propose --also` | Printed the exposure of the planned fields only: 7, while the scope to sign held 9 | Counts every field in the proposal. The signed scope itself was always complete |
| `replay/index.html` | Two failures of v0.1, with an analysis written into the page | Three customers, one log line, three causes, recorded in the Compose lab. The page stores the judge's answers and has no judge of its own |
| README | Began after the clone, did not say that `make` and `venv` are needed, no build badge, no list of what is untested | All added, with the scaling decision and a screenshot of the replay |

## The replay

```bash
python rl.py init && make up && python replay/record.py
```

`record.py` uses the same commands as the README and rewrites one block of the page. It stops if a lab token or the salt is in the recording. The tests then ask the real planner and judge again, so **changing the hypothesis pack, the planner or the judge means recording again**.

The page holds pseudonyms made with the salt of a lab that has been deleted, and ids of made-up requests. It loads nothing, sends nothing and calls no model. Its own content security policy tells the browser to refuse both.

## Upgrading

Nothing to migrate. Only the operator CLI behaves differently.

## Publishing: the owner's steps

Steps 1 to 3 were done on 27 December 2026, except the required reviewer in step 2. The rest is open. Each one is visible to everybody.

1. Merge, and wait until `main` is green.
2. Settings, Pages: choose "GitHub Actions" as the source. Settings, Environments, `github-pages`: add yourself as a required reviewer and allow `main` only.
3. Actions, `pages`: run the workflow on `main` and approve it. The address will be `https://rajarshi1-source.github.io/FaultGlyph/`.
4. Open it on a phone. Then put the address in the README and in the "Website" field of the repository.
5. Replace the repository description, which promises more than was tested. Suggested: *Request-scoped, reviewer-signed runtime snapshots for live CPython services. A tested lab, not a production release.*
6. Tag `v0.2.11` on `main` and write a release that points at this file. Do not publish a package: the name is not cleared.

To take the page down: Settings, Pages, "Unpublish site".

## The name

**The project is called FaultGlyph since 27 December 2026.** `runtimelens` was free on PyPI, but about ten other GitHub repositories use the name, one of them a runtime diagnostics platform for .NET.

| Looked up on 27 December 2026 | FaultGlyph |
| --- | --- |
| PyPI, npm | Free |
| Other GitHub repositories with the name | None |
| `.com` and `.dev` | No registration found |
| Web search | No software with this name |
| WIPO Global Brand Database, exact and similar spelling | No match. Its Indian records end on 27 March 2026 |
| IP India, directly | **Not checked** |

This is a search, not legal clearance. Ask a trademark attorney before publishing a package or selling anything.

ProbeWarrant was considered and dropped: Tenuo already gives AI agents signed "warrants".

**Renamed:** the repository, the README, the replay page, the check in `deploy/switch-replay.sh`, and the titles of the main documents. **Not renamed:** the package, the `RL_` settings, `rl.py`, the metrics, the Grafana dashboard, the skills, and documents that record the past. Old GitHub links redirect as long as nobody creates a new repository called `RuntimeLens` in the same account.
