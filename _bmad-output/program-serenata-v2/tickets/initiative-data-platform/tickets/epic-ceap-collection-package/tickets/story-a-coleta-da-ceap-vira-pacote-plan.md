---
title: 'A Coleta da CEAP vira pacote'
type: feature
ticket: '1'
created: '2026-12-18'
status: built
baseline_revision: 'b39c28facc677bbf5d15c7e7f56b7be06e625103'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - fixtures/ceap/README.md
  - docs/testing.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08, E01-REQ-09, E01-REQ-10, E01-REQ-19, E01-REQ-20, E01-REQ-22; INV-6, INV-7, INV-8, INV-9, INV-11, INV-13

**Problem:** `contracts/` has no `.proto` and no protocol library, and `services/ingestion` is a skeleton; nothing turns the CEAP into a `collections_ceap` package.

**Approach:** Tracer bullet through every layer: proto contracts → Python protocol library in `contracts/python` (storage, run id, Arrow schema, writer, reader, raw put) → CEAP parser and job in `services/ingestion` → Dockerfile and CI descriptor-set step. Tests read only `fixtures/ceap/` served by a local HTTP server.

## Boundaries & Constraints

**Always:** INV-6 (`cpf`, `txtPassageiro` never in the package), INV-7 (no credentials; S3 keys only from env), INV-8 (raw written only with create-exclusive semantics), INV-9 (open-source deps only), INV-11 (services touch packages only through `rapadura_contracts`), INV-13 (English code). Field lists, names and types exactly as the arch-epic Story seam contracts. Money: AD-28 regex and integer arithmetic only, never `float`. Logs: JSON lines with `ts`, `level`, `service`, `run_id`, `event`.

**Never:** reader rejection paths (missing manifest, bad hash), "nothing changed" exit, `schema_mismatch`/`download_failed` exit codes and sample packages — those are story 1.2. TypeScript reader — story 1.3. No network in PR tests. No generated Python classes (AD-14: descriptor set only). No hand edit of versions or CHANGELOG.

**Decision (2026-12-18, author):** raw lives under the single storage root as key prefix `rapadura-raw/<source>/` (option a); no second storage variable.

**Decision (2026-12-21, author):** `record_key` hashes only the 30 published source columns, without `cpf` and `txtPassageiro` (AD-26 amended). The fixture replaces personal data with fictitious values.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E01-REQ-01/04/05/08 | Happy path | 4 fixture years served over local HTTP, clock 2026-12-18 | Run folder with `expenses.parquet`, `source_files.parquet` (4 rows: 2023–2026), `_manifest.json`; `_LATEST` = run id, written last | No error expected |
| E01-REQ-02/03 | Raw rewrite | Same raw key written twice, different bytes, `file://` and `s3://` | First bytes kept; second call returns "already present" | `PreconditionFailed` / `FileExistsError` mapped to `False` |
| E01-REQ-06 | Run id | `fixed_clock`, `hex_source` | `20261218T030000Z-` + 4 hex | No error expected |
| E01-REQ-07 | Manifest | Written package | proto3 JSON `Manifest`; each `File` sha256/size/rows match the stored file | No error expected |
| E01-REQ-09 | Money | `49.9`, `-3393.53`, `0`, `""` in `vlrGlosa` | 4990, -339353, 0, null | `1,50` raises `SchemaMismatch` (exit path in 1.2) |
| E01-REQ-10 | Schema | Each Parquet | Schema equals `arrow_schema(message)`; optional → nullable | Writer refuses a table with another schema |
| E01-REQ-10 | Record key | Two identical rows | `ceap:<sha>:0`, `ceap:<sha>:1` | No error expected |
| E01-REQ-19 | Logs | Job run | Every stdout line parses as JSON with `run_id` | No error expected |
| E01-REQ-20 | Image | PR touching `services/ingestion` | `image` job builds `services/ingestion/Dockerfile` | CI red on build failure |
| E01-REQ-22 | Personal data | `expenses.parquet` schema | No `cpf`, no `txtPassageiro` column | No error expected |

</frozen-after-approval>

## Code Map

- `contracts/proto/rapadura/` -- empty; add `package/v1/manifest.proto`, `collections_ceap/v1/{expense,source_file}.proto`.
- `contracts/justfile` -- `gen` builds `gen/rapadura.binpb` with node buf; skips while no `.proto` (becomes active).
- `contracts/python/rapadura_contracts/__init__.py` -- empty package; version line owned by release-please.
- `contracts/python/rapadura_testing/pytest_plugin.py` -- reuse `fixed_clock`, `hex_source`, `storage_uri` (autouse), `s3_storage_uri`, `ceap_fixture_dir`; do not change.
- `contracts/python/pyproject.toml`, `services/ingestion/pyproject.toml` -- add runtime deps; keep coverage gate 80%.
- `services/ingestion/tests/integration/test_raw_store_s3.py` -- skipped P0-004 placeholder; replace with real test.
- `services/ingestion/tests/unit/test_example.py` -- reference style (Given/When/Then); keep.
- `.github/workflows/_python-service.yml` -- `image` job already builds `<project>/Dockerfile` when present (context `.`); test job has no buf.
- `.github/workflows/{contracts,ingestion}.yml` -- callers; ingestion already passes `image: ingestion`, `needs-s3: true`.
- `justfile` -- root `test` runs `services-up` then each project.
- `fixtures/ceap/README.md` -- rules for the fixture (public data only, document cases).

## Tasks & Acceptance

**Execution:**
- [x] `contracts/proto/rapadura/package/v1/manifest.proto`, `contracts/proto/rapadura/collections_ceap/v1/expense.proto`, `.../source_file.proto` -- messages exactly per arch-epic tables -- the contract is the source of truth.
- [x] `contracts/python/rapadura_contracts/storage.py` -- `Storage` protocol (`read`, `write`, `put_if_absent`, `exists`, `list`), `FileStorage`, `S3Storage` (boto3, `IfNoneMatch="*"`), `storage_from_uri()` -- one I/O seam for both backends (AD-15, AD-16, B-2).
- [x] `contracts/python/rapadura_contracts/schema.py` -- load descriptor set (`RAPADURA_DESCRIPTOR_SET`, else nearest `contracts/gen/rapadura.binpb`), `arrow_schema(message_name)` with the AD-14 type map, nullable only for proto3 `optional` -- AD-14, AD-29.
- [x] `contracts/python/rapadura_contracts/package.py` -- `new_run_id(clock, hex_source)`, `PackageWriter(storage, producer, dataset, producer_version, run_id, started_at)` with `write_table(message_name, table)` and `commit(finished_at)`, `read_latest(storage, producer, dataset)` -> `Package`, `put_raw_if_absent(storage, source, sha256, ext, data)` -- AD-15, AD-30.
- [x] `contracts/python/tests/{unit,integration}/` -- run id, type map (all scalar kinds, optional, repeated, nested; forbidden types rejected), writer order and manifest, raw put on file and S3.
- [x] `fixtures/ceap/Ano-{2023..2026}.csv` -- a few real rows per year cut from the Câmara files, BOM and quoting kept; must include leadership row, negative value, empty `vlrGlosa`, empty `datEmissao`, odd `txtCNPJCPF`, one duplicated row -- shared input (R-021); README lists the cases.
- [x] `services/ingestion/src/rapadura_ingestion/sources/ceap.py` -- expected header, CSV parse (utf-8-sig, `;`), `to_cents`, date `YYYY-MM-DD`, `record_key` (AD-26), row → `Expense` columns, drop `cpf`/`txtPassageiro` -- pure core.
- [x] `services/ingestion/src/rapadura_ingestion/{settings,logging,fetch,job,__main__}.py` -- pydantic-settings (`RAPADURA_STORAGE_URI`, `RAPADURA_CEAP_BASE_URL`, `RAPADURA_CEAP_YEARS=4`), structlog JSON, urllib download + zip extract, job wiring with injected clock/hex/fetch -- thin edges.
- [x] `services/ingestion/tests/` -- unit tests for the I/O matrix; integration test runs the job against fixtures via local `http.server` on `file://` and S3; contract test P0-003; P0-004 un-skipped.
- [x] `services/ingestion/Dockerfile` + `.dockerignore` -- `bufbuild/buf` stage builds the descriptor set; `python:3.15-slim` + uv, locked, non-root, `ENTRYPOINT python -m rapadura_ingestion` -- AD-14, AD-23.
- [x] `.github/workflows/_python-service.yml` + `contracts.yml` + `ingestion.yml` -- new input `needs-descriptor-set` runs a pinned `bufbuild/buf` container to build `contracts/gen/rapadura.binpb` before `just ci` -- tests need it.
- [x] `services/ingestion/justfile`, `contracts/python/justfile`, `justfile` -- local `test` runs `just contracts::gen` first; root `run-pipeline` stays a placeholder.

**Acceptance Criteria:**
- E01-REQ-04: WHEN `python -m rapadura_ingestion` runs against the fixture server, the job shall exit 0 and leave `_LATEST` naming a run whose manifest lists both Parquet files.
- E01-REQ-10: WHEN the contract test reads the written Parquet, the schema shall equal `arrow_schema` for `Expense` and `SourceFile`.
- `just contracts::ci` and `just ingestion::ci` shall pass with coverage at or above 80%.

## Implementation Notes

- **protobuf floor:** `rapadura-contracts` accepts `protobuf>=6.30`, because `dbt-adapters` (intelligence) requires `<7`. `services/intelligence/uv.lock` was re-locked, since it installs `rapadura-contracts`.
- **`.dockerignore`:** written as `services/ingestion/Dockerfile.dockerignore` (allowlist). BuildKit reads it for this Dockerfile only, so the other services' images are not affected.
- **`contracts/justfile`:** `buf` now resolves from `module_directory()`; with `justfile_directory()`, `just contracts::…` looked for it in the repository root. `proto-breaking` skips when `main` has no `.proto`; buf fails on an empty baseline, which would have turned this story's own PR red.
- **Root `justfile`:** unchanged. `just test` reaches `contracts::gen` through `contracts::test` and `ingestion::test`.
- **`first_seen_run_id`:** taken from the previous package when the raw key already exists; the current run when no package recorded the key, so it is never empty (review patch).
- **Fixture:** the four real files have no identical rows and no empty or `*`-masked `txtCNPJCPF`. One real row was copied for the duplicate case; the other two stay in `rapadura_testing.documents`.
- **Any failure exits 1** with a generic `run_failed` log; the specific events stay in story 1.2.

## Plan Change Log

## Review Triage Log

Pass 1 (quick, 2026-12-21): high 0, medium 4, low 3, false 0, maybe-false 0.

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| `first_seen_run_id` stays empty after a failed run | medium | patch | Confirmed in `job.py`: raw put precedes commit and only `_LATEST` is consulted. Falls back to the current run; proto comment and test updated. |
| CSV with a bad value never reaches raw | medium | patch | Confirmed: `parse_expenses` ran before the put. Raw is now written first (REQ-02), header mismatches included; the arch-epic flow checked header and BOM first. |
| `ci` recipes miss the descriptor set | medium | patch | Confirmed: `contracts/gen` is git-ignored. Local `ci` now runs `gen`; on CI it checks that the workflow step built the file. |
| `python -m` entry point untested | low | patch | Confirmed. Subprocess test covers exit 0 and 1. The image is still only built, not run, on CI. |
| `record_key` allows recovering `cpf` by brute force | medium | intent_gap, resolved by the author | Confirmed: unsalted hash over 32 fields, 30 of them published in the package. The code follows AD-26, which conflicts with AD-27. AD-26 amended on 2026-12-21; code changed in place, without reverting the rest. |
| Unseeded Hypothesis test | low | patch | Confirmed; `derandomize=True`. |
| S3 variables missing from `.env.example` | low | patch | Confirmed; names documented, no values. |

## Design Notes

- **Storage root and raw prefix:** raw lives under the same storage root as packages, at key prefix `rapadura-raw/ceap/<sha256>.csv`; packages at `ingestion/collections_ceap/v1/<run_id>/`. In production the root is one bucket (`s3://rapadura`); see the frozen Decision.
- **Manifest bytes:** build the message dynamically from the descriptor set and serialize with `json_format.MessageToJson(..., indent=2)` + trailing newline; proto3 JSON writes int64 as strings — this is canonical, TS reads it.
- **Money:** `^-?\d+(\.\d{1,2})?$`; split on `.`, pad fraction to 2, `int(whole)*100 + sign*int(frac)`. Never `Decimal(float)`.
- **Run id year:** "last 4 years" = clock year and the 3 before it.
- **Record key:** sha256 over the 30 published raw field strings (no `cpf`, no `txtPassageiro`) joined by `\x1f`, counter per identical digest within one file.

## Verification

**Commands:**
- `just contracts::gen` -- expected: `contracts/gen/rapadura.binpb` and `contracts/gen/ts` created, `buf lint` clean.
- `just services-up && RAPADURA_TEST_S3_ENDPOINT=http://localhost:7070 just contracts::ci` -- expected: green, coverage >= 80%.
- `RAPADURA_TEST_S3_ENDPOINT=http://localhost:7070 just ingestion::ci` -- expected: green, coverage >= 80%, P0-004 no longer skipped.
- `docker build -f services/ingestion/Dockerfile .` -- expected: image builds.

**Manual checks (if no CLI):**
- Open the written `expenses.parquet` in DuckDB: 33 columns; sum of `net_value_cents` for one year equals the sum of `vlrLiquido` in that fixture CSV (story's high-risk check).
