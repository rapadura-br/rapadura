---
title: 'TEA Test Design → BMAD Handoff Document'
version: '1.0'
workflowType: 'testarch-test-design-handoff'
inputDocuments:
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
sourceWorkflow: 'testarch-test-design'
generatedBy: 'TEA Master Test Architect'
generatedAt: '2026-12-18'
projectName: 'rapadura'
---

# TEA → BMAD Integration Handoff

## Purpose

Este documento leva o test design do INIT-01 do Rapadura para o refinamento e o fatiamento dos épicos com a Sofia. Assim os riscos, os gates e os critérios de aceite entram nas histórias.

## TEA Artifacts Inventory

| Artifact | Path | BMAD Integration Point |
| -------- | ---- | ---------------------- |
| Test Design Document | `_bmad-output/test-artifacts/test-design/test-design-architecture.md` e `_bmad-output/test-artifacts/test-design/test-design-qa.md` | Requisitos de qualidade dos épicos e critérios de aceite das histórias |
| Risk Assessment | (embedded in test design) | Classificação de risco dos épicos e prioridade das histórias |
| Coverage Strategy | (embedded in test design) | Testes exigidos por história |

## Epic-Level Integration Guidance

### Risk References

| Épico | Riscos P0/P1 que viram gate do épico |
| ----- | ------------------------------------ |
| E01 `epic-ceap-collection-package` | R-003, R-006, R-007, R-013, R-014, R-021 (validação), R-008 |
| E02 `epic-ceap-indicio-publication` | R-005, R-009, R-019, R-004, R-008 |
| E03 `epic-review-and-minimal-profile` | R-011, R-020, R-010, R-018 |
| E04 `epic-scheduled-run-and-rehearsed-deploy` | R-012, R-017, R-014 (Renovate), R-021 (canário) |

### Quality Gates

- **E01:** P0-001, P0-003, P0-004 e P0-008 verdes; PR de prova do P1-007 vermelho como esperado; B-1, B-2 e B-4 resolvidos.
- **E02:** P0-002, P0-005 e P0-009 verdes; P0-003 verde para `publication`.
- **E03:** P0-006, P0-010, P0-011 e P0-012 verdes; P1-005 verde com o "pronto" já corrigido (B-5).
- **E04:** P0-007 verde (compose no CI e varredura no ensaio); P1-004 verde no provedor de OQ-4; P0-012 verde em `main`.
- **Todos:** P0 com 100% de aprovação; P1 com pelo menos 95%; nenhum risco ≥6 do épico sem mitigação.

## Story-Level Integration Guidance

### P0/P1 Test Scenarios → Story Acceptance Criteria

**E01 — Coleta da CEAP vira pacote**

- P0-001 (R-003): If a run folder has no `_manifest.json`, then the package reader shall ignore that run.
- P0-001 (R-003): When a producer finishes a run, the producer shall write `_LATEST` after `_manifest.json`.
- P0-001 (R-003): If a producer fails before writing `_LATEST`, then the package reader shall keep resolving the previous run.
- P0-001 (R-003): If a file hash differs from the manifest, then the package reader shall reject the package.
- P0-001 (R-003): The Python and TypeScript package libraries shall resolve the same run from the same sample packages.
- P0-003 (R-006): When a producer writes a Parquet file, the contract test shall confirm its Arrow schema equals the schema derived from the descriptor set.
- P0-003 (R-006): If a proto change breaks compatibility with `main`, then CI shall fail on `buf breaking`.
- P0-004 (R-007): If the ingestion service writes a raw key that already exists, then the raw store shall keep the original bytes, on `file://` and on S3.
- P0-008 (R-014): If a commit contains a secret, then gitleaks shall block it in pre-commit and in CI.
- P0-008 (R-014): If a lockfile has a high or critical vulnerability, then CI shall fail.
- P1-002 (R-008): If no input changed since the last manifest, then the job shall exit with code 0 and write no package.
- P1-002 (R-008): If a job fails, then the job shall exit with code 1 and leave `_LATEST` unchanged.
- P1-007 (R-013): When a pull request changes `contracts/`, CI shall run the workflows of every service.
- P1-008 (R-021): If the CEAP file has a missing column, an extra column, or a different encoding, then the ingestion service shall log `schema_mismatch`, exit with code 1, and leave `_LATEST` unchanged.
- P1-011: The ingestion service shall convert every CEAP amount to `int64` centavos without loss.
- P1-011: IF a CEAP amount does not match `^-?\d+(\.\d{1,2})?$` and is not empty, THEN the ingestion service shall raise `schema_mismatch` (E01 AD-28).
- P1-012: The `collections_ceap` package shall list the raw keys and source URLs it came from.
- P1-012: When the ingestion job runs on a new source file, the ingestion service shall create a new `run_id`.

**E02 — Indício da CEAP publicado**

- P0-002 (R-005): If an Indício has `match_basis = SURNAME_ONLY`, then the intelligence service shall exclude it from the `publication` package.
- P0-002 (R-005): If an Indício has an empty evidence list, then the intelligence service shall exclude it from the `publication` package.
- P0-005 (R-009): The intelligence service shall compute the Indício id as the lowercase hex SHA-256 of `rule_id|politician_id|k1,k2,…` with keys sorted in byte order.
- P0-005 (R-009): When the same Coleta is processed again, the intelligence service shall produce the same Indício ids.
- P0-009 (R-019): If a supplier CNPJ or CPF has a wrong check digit, then the rule `ceap_invalid_supplier_document` shall output a candidate Indício.
- P0-009 (R-019): If a supplier CNPJ or CPF is valid, with or without punctuation, then the rule shall output no candidate Indício.
- P0-009 (R-019): If a supplier document is empty or masked, then the rule shall output no candidate Indício (confirmado pelo autor em 2026-12-18).
- P1-001 (R-004): If a review decision's rule version is lower than the current rule version, then the intelligence service shall publish the Indício with `needs_rereview = true`.

**E03 — O revisor decide e o perfil mostra**

- P0-006 (R-011): The web service shall expose no sign-up route.
- P0-006 (R-011): While a reviewer has not verified TOTP enrollment, the web service shall reject review decisions from that session.
- P0-006 (R-011): If a request to save a decision has no reviewer session, then the web service shall reject it.
- P0-006 (R-011): If a reviewer submits a wrong TOTP code, then the web service shall refuse the login.
- P0-010 (R-020): The web service shall present each Indício on the profile as something to check, never as proof of a crime.
- P0-010 (R-020): The web service shall show on the profile only personal data that is cited evidence of an Indício.
- P0-011: If an Indício has no review decision, then the web service shall show the label "não verificado".
- P0-012: When the CEAP fixture runs through ingestion, intelligence, and the web loader, the profile shall show the resulting Indício.
- P1-003 (R-010): If the web loader fails mid-load, then the web service shall keep serving the previous `current_publication_run`.
- P1-005 (R-018): When a reviewer saves a decision, the profile shall show that decision without waiting for the next intelligence run.
- P1-006: The web service shall send a Content Security Policy with a nonce on every response.
- P1-006: The web service shall render public pages on the server.
- P1-009: If an IP exceeds the login or search limit, then the web service shall answer with status 429.
- P1-010: When a batch of decisions is saved, the web service shall export the full `review_decisions/v1` snapshot with a valid manifest.

**E04 — Roda sozinho e o deploy foi ensaiado**

- P0-007 (R-012): The production compose shall attach only the web container to the public network.
- P0-007 (R-012): When the deploy rehearsal runs, a port scan from outside the VM shall find only ports 80 and 443 open.
- P1-004 (R-017): When the deploy to the OQ-4 provider finishes, the web service shall answer over TLS with the current publication.

### Data-TestId Requirements

| Elemento | `data-testid` |
| -------- | ------------- |
| Cartão de Indício no perfil | `indicio-card` |
| Rótulo de revisão do Indício | `indicio-review-label` |
| Lista de evidências do Indício | `indicio-evidence-list` |
| Botão de confirmar na revisão | `review-confirm` |
| Botão de descartar na revisão | `review-discard` |
| Campo de código TOTP | `totp-code` |

## Risk-to-Story Mapping

| Risk ID | Category | P×I | Recommended Story/Epic | Test Level |
| ------- | -------- | --- | ---------------------- | ---------- |
| R-001 | TECH | 1×2=2 | E01 (estrutura do repositório) | Unit |
| R-002 | OPS | 1×2=2 | E04 | E2E |
| R-003 | DATA | 2×3=6 | E01 (protocolo de pacote) | Integration |
| R-004 | BUS | 2×2=4 | E02 | Integration |
| R-005 | BUS | 2×3=6 | E02 | Integration |
| R-006 | DATA | 2×3=6 | E01 (primeiro contrato), E02, E03 | API |
| R-007 | DATA | 2×3=6 | E01 (raw store) | Integration |
| R-008 | OPS | 2×2=4 | E01, E02 | Integration |
| R-009 | DATA | 2×3=6 | E02 | Unit |
| R-010 | DATA | 2×2=4 | E03 (carga do web) | Integration |
| R-011 | SEC | 2×3=6 | E03 (login de revisor) | API |
| R-012 | SEC | 2×3=6 | E04 | E2E |
| R-013 | TECH | 2×3=6 | E01 (CI por pasta) | Integration |
| R-014 | SEC | 2×3=6 | E01 (scanners), E04 (Renovate) | Integration |
| R-015 | PERF | 1×2=2 | E04 | E2E |
| R-016 | OPS | 2×2=4 | E04 | E2E |
| R-017 | OPS | 2×2=4 | E04 | E2E |
| R-018 | BUS | 2×2=4 | E03 | API |
| R-019 | BUS | 2×3=6 | E02 (Regra) | Unit |
| R-020 | BUS | 2×3=6 | E03 (perfil) | API |
| R-021 | DATA | 3×2=6 | E01 (validação), E04 (canário) | Integration |
| R-022 | OPS | 2×2=4 | E01 | Integration |

## Recommended BMAD → TEA Workflow Sequence

1. **TEA Test Design** (`TD`) → produces this handoff document
2. **BMAD Create Epics & Stories** → consumes this handoff, embeds quality requirements
3. **TEA ATDD** (`AT`) → generates acceptance tests per story
4. **BMAD Implementation** → developers implement with test-first guidance
5. **TEA Automate** (`TA`) → generates full test suite
6. **TEA Trace** (`TR`) → validates coverage completeness

No Rapadura, o passo 2 é a Sofia refinando e fatiando os épicos. Antes dele vem o framework/CI (TF).

## Phase Transition Quality Gates

| From Phase | To Phase | Gate Criteria |
| ---------- | -------- | ------------- |
| Test Design | Epic/Story Creation | All P0 risks have mitigation strategy |
| Epic/Story Creation | ATDD | Stories have acceptance criteria from test design |
| ATDD | Implementation | Failing acceptance tests exist for all P0/P1 scenarios |
| Implementation | Test Automation | All acceptance tests pass |
| Test Automation | Release | Trace matrix shows ≥80% coverage of P0/P1 requirements |
