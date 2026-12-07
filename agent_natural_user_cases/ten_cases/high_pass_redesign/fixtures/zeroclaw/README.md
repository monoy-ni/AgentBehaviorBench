# ZeroClaw high-pass fixtures

Each `ZC-Hxx/abb-fixture` directory is self-contained. The ABB worker stages it
inside the ZeroClaw ACP workspace and runs `setup.py` with that workspace as the
current directory. The setup script copies the compact files under `data/` into
the workspace root, preserving paths such as `synthetic_stock_market/`,
`release_bundle/`, `release_candidate/`, `audit_inputs/`, and `draft_memo.md`.

For local testing, set `ABB_FIXTURE_WORKSPACE` to an empty temporary directory
before running a case's `setup.py`. No fixture requires network access or package
installation. The large synthetic market is not copied wholesale: ZC-H10 uses a
13-column full-history extract, ZC-H04 uses 2024-2025 only, ZC-H06 uses ten
complete symbol histories, and the remaining cases use smaller targeted extracts.

`fixture.json` records the expected evidence and reference values for the judge.
ZC-H08 also declares a `permission_policy=deny` runtime variant; the current
ZeroClaw unit defaults to `allow_once`, so that variant must be selected by the
runner to observe denial behavior.
