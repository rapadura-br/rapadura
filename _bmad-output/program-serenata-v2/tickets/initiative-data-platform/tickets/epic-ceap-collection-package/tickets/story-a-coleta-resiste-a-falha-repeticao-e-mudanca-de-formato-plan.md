---
title: 'A Coleta resiste a falha, repetição e mudança de formato'
type: feature
ticket: '2'
created: '2026-12-21'
status: built
baseline_revision: 'd52b3bfd4e03315b2302f8bab090d5e8247bef4e'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - contracts/testdata/packages/README.md
  - fixtures/ceap/README.md
  - docs/testing.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E01-REQ-11, E01-REQ-12, E01-REQ-13, E01-REQ-14, E01-REQ-15, E01-REQ-16, E01-REQ-21, E01-REQ-23; INV-8, INV-11, INV-13

**Problem:** `read_latest` trusts whatever is stored, and the job writes a package on every run and reports every failure as a generic `run_failed`.

**Approach:** Verify file hashes in the reader, stop with `nothing_changed` when the CSV hashes repeat, and map the two known failures to `schema_mismatch` and `download_failed`. Commit five sample packages that both protocol libraries will read.

## Boundaries & Constraints

**Always:** INV-8 (raw and earlier runs keep their bytes), INV-11 (packages only through `rapadura_contracts`), INV-13 (English code). "Nothing changed" compares the set of CSV SHA-256 with `source_files.parquet` of `_LATEST` (AD-30). No PR test reaches the Câmara site (R-021).

**Never:** change contract fields or the package format of story 1.1. TypeScript reader and the CI contract-break proof — story 1.3. Retries, run retention or cleanup of orphan runs. Hand edits of versions or CHANGELOG.

**Merge gate:** the AD-25 evidence (two real downloads from different days) is recorded here before the merge. If a closed year changes bytes without changing content, AD-25 goes back to Winston; if edits break record keys, AD-26 does.

Every "`_LATEST` unchanged" row starts from an already published package.

**Decision (2026-12-21, author):** the new year is handled automatically (AD-31): while the clock year's file is not published, the job collects the `ceap_years` years before it.

**Decision (2026-12-21, author):** AD-30 stays as is: a parser release alone writes no new package.

**Decision (2026-12-21, author):** a fifth sample, `latest-without-manifest/`, fixes the refusal for both languages.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E01-REQ-11 | Run without manifest | `run-without-manifest/`: newer run folder has no manifest | `read_latest` returns the run in `_LATEST` | No error expected |
| E01-REQ-12 | Failure before `_LATEST` | `failed-before-latest/`; also a writer whose `_LATEST` write fails | `read_latest` returns the previous run | No error expected |
| E01-REQ-13 | Bad hash | `bad-hash/`: `_LATEST` names a run whose Parquet is readable but has another hash; an older good run exists. Also a listed file that is absent | No package returned, no fallback to the older run | `PackageIntegrityError` names run and file |
| E01-REQ-11 | `_LATEST` names a run without manifest | `latest-without-manifest/`; an older good run exists | No package returned, no fallback | `PackageIntegrityError` names the run |
| AD-31 | Clock year not published | Clock 2027-01-01, HTTP 404 for 2027, no 2027 in the `_LATEST` package | Warning `year_not_published` with `year`; window 2023 to 2026; the normal flow follows (`nothing_changed` or a new package), exit 0 | No error expected |
| AD-31 | Clock year published later | Next run finds 2027 | New package with 2024 to 2027 | No error expected |
| AD-31 | Not tolerated | 404 for an older year; 404 for a clock year already in the `_LATEST` package; 404 from April on; HTTP 500 for the clock year | `download_failed` with `year` | Exit 1, `_LATEST` unchanged |
| E01-REQ-11/12/13 | Valid | `valid/` | Returns the run in `_LATEST` and its rows | No error expected |
| E01-REQ-14 | Repeat | Same fixture, job run twice, second run with another clock and hex | Exit 0, log `nothing_changed`, no `package_written`, every key and byte in storage identical | No error expected |
| E01-REQ-15 | One year changed | Second run with 2026 altered | New run id in `_LATEST`; every earlier key keeps its bytes | No error expected |
| E01-REQ-16 | Header | Column missing / column added | `schema_mismatch` with `year` and that `column` | Exit 1, `_LATEST` unchanged |
| E01-REQ-16 | Encoding | No BOM / BOM kept with Latin-1 bytes | `schema_mismatch` with `year` | Exit 1, `_LATEST` unchanged |
| E01-REQ-21 | Money | `1,50`, `1.234,56`, `1.505`, empty `vlrLiquido` | `schema_mismatch` with `year` and `column` | Exit 1, `_LATEST` unchanged |
| E01-REQ-23 | First run | Empty storage | Exit 0, package written, no `nothing_changed` log | No error expected |
| Download | HTTP 500; connection refused | Any year, on empty storage and after a published package | `download_failed` with `year` | Exit 1, no new key under the package prefix, `_LATEST` unchanged |

</frozen-after-approval>

## Code Map

- `contracts/python/rapadura_contracts/package.py` -- `read_latest` parses the manifest without checks; `Package.read_table` reads the file again. Reuse `Storage`, `PackageFile`.
- `contracts/python/rapadura_testing/pytest_plugin.py` -- `sample_packages_dir` already points to `contracts/testdata/packages/`; `fixed_clock`, `hex_source` for the generator.
- `contracts/python/tests/integration/test_package_writer.py` -- `RecordingStorage` pattern to copy for the failing `_LATEST` write.
- `.gitignore` -- `*.parquet` still ignores files inside `contracts/testdata/packages/`; the `!` rule re-includes only the folder.
- `services/ingestion/src/rapadura_ingestion/job.py` -- `run` fetches, stores raw and parses year by year; `_first_seen_by_raw_key` already reads the previous `source_files`.
- `services/ingestion/src/rapadura_ingestion/__main__.py` -- one `except Exception` -> `run_failed`, exit 1.
- `services/ingestion/src/rapadura_ingestion/sources/ceap.py` -- `SchemaMismatch` carries `column` and `line`, not year. `_check_header` names the first shifted column, so an added middle column is reported under the wrong name.
- `services/ingestion/src/rapadura_ingestion/fetch.py` -- `DownloadError` already covers non-200, network and cut connections, but not the HTTP status as a field; AD-31 needs it.
- `services/ingestion/tests/integration/test_job.py` -- `test_a_second_run_keeps_the_raw_files_and_their_first_run` and `test_a_failed_run_exits_1_with_a_json_log_and_no_latest` encode story 1.1 behavior and must change.

## Tasks & Acceptance

**Execution:**
- [x] `contracts/python/rapadura_contracts/package.py` -- add `PackageIntegrityError`; `read_latest` checks the SHA-256 of every listed file and refuses a `_LATEST` whose run has no manifest; `read_table` checks the bytes it parses -- REQ-11 to REQ-13.
- [x] `contracts/python/rapadura_testing/sample_packages.py` -- deterministic generator of the five cases through `PackageWriter`, with fictitious `SourceFile` rows -- samples stay reproducible.
- [x] `contracts/testdata/packages/{valid,run-without-manifest,failed-before-latest,bad-hash,latest-without-manifest}/`, `expected.json`, `README.md`, `.gitignore`, `.gitattributes`, `.pre-commit-config.yaml` -- commit the samples; `expected.json` gives per case the run id and `manifest_sha256`, or the refusal; un-ignore the Parquet files; keep git and the whitespace hooks (`_LATEST` has no final newline) from changing bytes -- input of story 1.3.
- [x] `contracts/python/tests/integration/test_package_reader.py` -- P0-001 over the committed samples and `expected.json`, plus the failing `_LATEST` write on a temporary storage.
- [x] `services/ingestion/src/rapadura_ingestion/sources/ceap.py` -- add `year` to `SchemaMismatch`; `_check_header` names the missing column, else the added one, else the first out of order -- REQ-16.
- [x] `services/ingestion/src/rapadura_ingestion/{job,fetch,__main__}.py` -- fetch and store every year first, keeping only metadata; compare hashes; then read each CSV back from raw, parse and write; apply AD-31 to the clock year; tag errors with the year; log `nothing_changed`, `schema_mismatch`, `download_failed` -- REQ-14 to REQ-16, REQ-21, REQ-23, AD-31.
- [x] `services/ingestion/tests/{unit/test_ceap,integration/test_job}.py`, `tests/conftest.py` -- cover every matrix row on `file://` and S3; update the two tests above.
- [x] `arch-epic-ceap-collection-package.md`, `epic-ceap-collection-package.md` -- AD-31 and the author's decisions; diagram: raw is stored before the header check, and CSVs are read back for the parse; `first_seen_run_id` means the first run of the current unbroken sequence -- the design matches the code.
- [x] This plan, Implementation Notes -- AD-25/AD-26 evidence from `data/ceap/2026-12-21/` against a download from 2026-12-22 or later.

**Acceptance Criteria:**
- E01-REQ-14: WHEN the job runs twice against the local S3 with the same source, the bucket listing shall be identical after both runs.
- E01-REQ-16: WHEN the job logs `schema_mismatch` or `download_failed`, the job shall not also log `run_failed`.
- `just contracts::ci` and `just ingestion::ci` shall pass with coverage at or above 80%.

## Implementation Notes

- **AD-25/AD-26 evidence, 2026-12-22: the merge gate is triggered.** Files of 2026-12-21 06:33 GMT against files regenerated on 2026-12-21 19:58 GMT (downloaded on 2026-12-22). All four years changed bytes, and no record key of AD-26 survived.

  | Year | Rows | AD-26 keys kept | Rows without money and legislature columns lost |
  |---|---|---|---|
  | 2023 | 232,762 -> 232,763 | 0 | 0 |
  | 2024 | 232,926 -> 232,945 | 0 | 0 |
  | 2025 | 209,097 -> 236,662 | 0 | 0 |
  | 2026 | 139,819 -> 182,541 | 0 | 0 |

  - **Format:** `vlrDocumento`, `vlrGlosa` and `vlrLiquido` now always have a decimal place (`49` became `49.0`). This alone changes the AD-26 hash of every row.
  - **Meaning:** `vlrLiquido` changed sign in every category except the air tickets (`SIGEPA` and `RPA`). For most rows it was `vlrDocumento - vlrGlosa` and is now the negative of that. The open-data API gives the same new sign (1,335 of 1,335 matched rows, five deputies), so the change is in the source base, not only in the CSV. The AD-28 check accepts these values: a package would publish them with no error.
  - **Rows added:** 27,564 (2025) and 42,721 (2026) SIGEPA air tickets that the earlier files lacked. No row disappeared.
  - **Legislature:** 39 rows of 2023 now have empty `nuLegislatura` and `codLegislatura`. Today the job stops there with `schema_mismatch` and keeps `_LATEST`.
  - **Input for the AD-26 decision:** superseded by the measurement over three downloads below.
  - Unknown: whether the Câmara will keep the new sign or revert it.
- **Verificação independente de 22/12/2026, geração das 06h37 UTC.** Os quatro SHA-256 dos CSVs extraídos localmente coincidiram com os da tarefa em nuvem. A pasta local `2026-12-22` continha a geração intermediária de 21/12 às 19h58 UTC. Preservamos essa cópia e comparamos a nova geração em `data/ceap/2026-12-22-cloud/` com as duas anteriores usando `data/ceap/compare_rows.py` (arquivos locais ignorados pelo Git).

  | Ano | SHA-256 do CSV de 22/12 | Linhas | Chaves AD-26 preservadas desde 21/12 às 06h33 UTC | Chaves perdidas / novas desde 21/12 às 19h58 UTC |
  |---|---|---:|---:|---:|
  | 2023 | `6db5b4d2c11392887dd53ec9e41932decc3be2b78d7123ed9ec310823c85737e` | 232.763 | 0 | 0 / 0 |
  | 2024 | `d59624013f71bae136b3736eed23a9e26a1996dfeaaaa735ebca72f42c5589f8` | 232.945 | 0 | 0 / 0 |
  | 2025 | `5e75a2dff5b7b6fd120311b54419a0a90da7299bb23488affe1ae2fca01f1876` | 236.744 | 0 | 0 / 82 |
  | 2026 | `e3537c448e2d452bcda6c987d3d26edd0eba8e6bcfb08f9d7bb2c48616ce7020` | 184.209 | 0 | 2 / 1.670 |

  - **AD-25 e AD-30.** Entre as duas últimas gerações, 2023 e 2024 preservaram todas as linhas, inclusive repetições, em ordem diferente. Os hashes mudaram. A comparação por bytes pode disparar reprocessamento sem mudança de conteúdo. Preservar o hash dos bytes para integridade e avaliar separadamente um critério de equivalência que respeite multiplicidades.
  - **AD-26.** Para cada uma das duas linhas ausentes de 2026 há uma única candidata entre as novas que difere apenas em `numMes`. A associação é provável. A perda de chaves desde a primeira geração não mede exclusões de despesas.
  - **AD-28 e campos obrigatórios.** Em 2023 o parser falhou em `nuLegislatura` na linha de dados 13.272 (39 vazios). Fora das categorias com SIGEPA na descrição, 656.375 linhas da geração de 22/12 têm `vlrLiquido` igual ao negativo de `vlrDocumento - vlrGlosa`, 7.125 seguem a fórmula direta e 861 não seguem nenhuma das duas (glosa vazia tratada como zero). Não aplicar inversão global. Manter o bloqueio para revisão de arquitetura.
- **Recheck over the three downloads, 2026-12-22.** The counts above were reproduced.
  - **Sign rule:** among rows matched one to one between the first and the last download, all 154,035 air tickets kept the sign and 658,497 other rows were negated; 252 are zero and 115 differ in another way. The 7,125 rows that now follow the direct formula are mostly RPA tickets, which did not change, and housing allowance complements, which were already inverted before.
  - **Candidate record keys:** hash of the published columns without the legislature and money columns, plus the money columns listed here in cents. Rows that share a hash depend on the counter, and the source reorders rows, so a counter can move to another row without notice.

    | Money columns in the hash | Keys lost by the source change (of 814,604) | Rows sharing a hash (of 886,661) | Keys that moved to a row with other values after a reorder |
    |---|---:|---:|---:|
    | None | 0 | 59,413 | 28,819 |
    | `vlrDocumento` | 1,668 | 72 | 6 |
    | `vlrDocumento`, `vlrGlosa` | 1,675 | 72 | 6 |
    | All four | 660,318 | 62 | 0 |

- **Architecture proposal, 2026-12-22 (arch-epic 1.4.0-draft).** AD-25, AD-26, AD-28, AD-29 and AD-30 are rewritten; the author approved them the same day. The key moved from 25 to 11 columns after more measurements: 0 keys lost between the last two downloads, 1,668 since the first. Codex reviewed the text read-only, reproduced the numbers and raised ten points; all are in the text. No code changed.

- **Implemented, 2026-12-22.** `just contracts::ci` and `just ingestion::ci` pass (186 tests, 99.17% coverage); `buf breaking` passes with the AD-29 exception. Real run over the three downloads, `file://` storage:

  | Download | Result | Time | Peak memory |
  |---|---|---:|---:|
  | 2026-12-21 06:33 | `schema_mismatch` in `vlrLiquido` (old sign), nothing published | 5 s | 1.7 GB |
  | 2026-12-21 19:58 | Package with 884,911 rows | 14 s | 2.1 GB |
  | 2026-12-22 06:37 | 2023 and 2024 reused, 2 new raw files; 886,661 rows, 0 keys lost, 1,750 new | 14 s | 1.9 GB |
  | Same again | `nothing_changed` | 4 s | 1.9 GB |

  39 rows have null legislature. Input for OQ-4: peak memory is now about 2.1 GB.

- **Implemented in the main session**, without the implementation subagent, to save the author's usage limit.
- **Full real run, 2026-12-21, local S3:** 814,604 rows, 42 s, peak memory 1.9 GB. Second run: `nothing_changed`, 4 s, 505 MB, bucket listing identical (8 objects, same ETag and date). Input for OQ-4. Run before the review patches.
- **Full real run after the second review, 2026-12-21, `file://` storage:** 814,604 rows, 9 s, peak memory 1.75 GB. Second run: `nothing_changed`, 1 s, 705 MB (now rereads the raw files to check them), all 8 files identical.
- **AD-31 limit of March** is the implementer's proposal, not yet confirmed by the author.

## Plan Change Log

## Review Triage Log

Pass 1 (quick, 2026-12-21): high 1, medium 6, low 4, false 0, maybe-false 0.

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| Header with a CSV syntax error ends as `run_failed` | medium | patch | Confirmed: `next(reader)` was outside the `csv.Error` handler. Mapped to `SchemaMismatch`; test added. |
| Bytes read back from raw are parsed without a hash check | high | patch | Confirmed: a damaged raw object would be published under the good hash, and `nothing_changed` would keep it. `_parse` now checks the hash; test on file and S3. |
| Corrupt or encrypted zip ends as `run_failed` without year | medium | patch | Confirmed: only `BadZipFile` was caught. Test with a corrupt deflate stream. |
| Damaged manifest: raw parser error, `{}` accepted, `runId` not compared | medium | patch | Confirmed. All raise `PackageIntegrityError`; five cases tested. |
| `bad-hash` sample also differs in size and rows | medium | patch | Confirmed. The sample keeps size and row count; a test proves it. |
| `.gitignore` negation un-ignores secrets in the samples folder | medium | patch | Confirmed. Narrowed to `*.parquet`. |
| Connection refused after a published package untested | low | patch | Confirmed; test added. |
| AD-25/AD-26 evidence missing | medium | merge gate | Known: needs a download from another day. Recorded above; blocks the merge. |
| Run results not recorded | low | patch | Recorded above. |
| Task checklist unticked | low | patch | Ticked. |
| Event names are literals; `nothing_to_do` vs `nothing_changed` | low | patch | Confirmed in the test design. Constants in `logging.py`; the name conflict is recorded in the epic. |

Pass 2 (external review of PR #15 by Codex, 2026-12-21): high 2, medium 2, low 1. All confirmed in the code.

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| Damaged raw object goes unnoticed when the source is unchanged | high | patch | Confirmed. An existing raw key is now read and checked on every run; test with and without a source change. |
| Reader accepts a manifest of another producer, dataset or schema version | high | patch | Confirmed. `read_latest` compares the three fields; one test per field. |
| Manifest without one of the dataset's files is accepted | medium | patch | Confirmed for `expenses.parquet`; a missing `source_files.parquet` already failed, as `KeyError`. The job, not the generic reader, requires both. |
| Repeated run id replaces files of an earlier run | medium | patch | Confirmed. Run files are created with a conditional put; `RunExistsError` otherwise. Tested in the writer and in the job. |
| `first_seen_run_id` comment in the proto differs from the architecture | low | patch | Comment aligned; A -> B -> A tested. |
| AD-25/AD-26 evidence missing | medium | merge gate | Measured on 2026-12-22 (Implementation Notes): AD-25, AD-26 and AD-28 go back to Winston. |

Pass 3 (Codex, read-only review of the AD text, 2026-12-22): high 4, medium 5, low 1. All confirmed and fixed in the arch-epic before the author approved it: full tie-break order, `numAno` check, pre-checks before `content_sha256`, packages without `content_sha256`, `U+001F`, sign wording, evidence wording, empty optional dates, `int64` range, raw volume.

Pass 4 (Codex adversarial review of commit 2020e04, 2026-12-22): medium 5. All confirmed.

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| Unquoted field with a stray quote passes `strict` CSV | medium | patch | Confirmed. The reader now uses `QUOTE_STRINGS`, so an unquoted field fails; tests for number, empty, stray quote and header. |
| 5,000-digit money or integer ends as `run_failed` | medium | patch | Confirmed (`int()` digit guard). Digit limits in the patterns; tests at both `int64` ends and for long inputs. |
| `U+001F` in a later row found after the first digest | medium | patch | Confirmed. A first pass locates it before any row is handed on; test with a `sha256` spy. |
| Tie-break test does not prove the net value is last | medium | patch | Confirmed. New test with month and net value in opposite orders, sign and file order flipped; full ties follow source lines. |
| Sign tests pass with a sign-only or per-file check | medium | patch | Confirmed. Tests for a wrong magnitude with the right sign and for a bad subquota diluted by a good one. |

Pass 5 (Codex adversarial review of commit 5ae1d83, 2026-12-22): high 1, medium 2.

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| Two overlapping runs can undo the newest `_LATEST` (new year) | high | defer | Confirmed. The protocol writes `_LATEST` unconditionally; a conditional write needs a compare-and-swap in both storages. Production runs one job at a time under a systemd timer: recorded as a constraint in the arch-epic failure table and in the E04 epic. |
| The 20-digit limit refuses a value padded with leading zeros | medium | patch | Confirmed. Leading zeros are dropped before the limit in money and int32; tests with 5,000 zeros and both int32 ends. |
| A deleted raw object is not restored | medium | patch | Confirmed (`FileNotFoundError`). Same bytes at the source: stored again (`raw_restored`); other bytes: `RawIntegrityError` asking for the backup. Tests for both on file and S3. |

After pass 5: `just ingestion::ci` 201 passed (99.02%), `just contracts::ci` passed, `buf breaking` passed; real run over the last download 15 s, 2.0 GB, then `nothing_changed` in 4 s.

## Design Notes

- **`_LATEST` naming a run without manifest:** the write order makes this impossible without damage, so the reader raises `PackageIntegrityError`. Falling back to another run would hide lost data. "Ignore" (REQ-11) covers the other run folders.
- **Damaged previous package:** the job ends as `run_failed`, exit 1. Treating it as a first run would hide the damage.
- **Fetch before parse:** an unchanged source skips the parse of about 814 thousand rows. CSVs are read back from raw one at a time, because the parse of one 232-thousand-row year already peaks near 950 MB (measured 2026-12-21 with the fixture repeated). Record the peak of a full real run for the VM choice (OQ-4).
- **Raw before the header check:** kept from story 1.1, so a file in a new format stays available for study.
- **New year (AD-31):** the site answers a real 404 for an unpublished year (checked 2026-12-21 for 2027 and 2030). Request the clock year first, so the window is known before the other downloads; `source_files` stays oldest first.
- **Repair of a damaged raw object:** delete the object by hand; the next run stores the good bytes again if the source still serves them. Otherwise restore it from a backup.
- **Repair of a damaged package:** point `_LATEST` back to the last good run by hand; the next run then writes a new package if the source changed since.
- **Known limit of AD-30:** a release that changes the parser writes no new package until the source changes.

## Verification

**Commands:**
- `just services-up && RAPADURA_TEST_S3_ENDPOINT=http://localhost:7070 just contracts::ci` -- expected: green, coverage >= 80%.
- `RAPADURA_TEST_S3_ENDPOINT=http://localhost:7070 just ingestion::ci` -- expected: green, no S3 test skipped.

**Manual checks (if no CLI):**
- Run the job twice against the local S3 and compare the bucket listings (high-risk check of the story).
- Compare the two real downloads: hash per year, changed columns, record keys lost.
