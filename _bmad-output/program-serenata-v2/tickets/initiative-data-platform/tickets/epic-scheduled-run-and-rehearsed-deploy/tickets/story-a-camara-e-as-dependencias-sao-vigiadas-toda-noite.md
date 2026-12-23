---
id: 1
type: story
title: "A Câmara e as dependências são vigiadas toda noite"
parent: epic-scheduled-run-and-rehearsed-deploy
covers: [E04-REQ-01, E04-REQ-02, E04-REQ-03, E04-REQ-04, E04-REQ-05, E04-REQ-06, E04-REQ-07]
okrs: []
invariants: [INV-6, INV-7, INV-9, INV-13]
context: [_bmad-output/test-artifacts/test-design/test-design-architecture.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, fixtures/ceap/README.md, .github/workflows/security.yml, services/ingestion/Dockerfile, docs/ci.md]
after: ["1.2"]
refined: true
hitl: false
risk: medium
---

# A Câmara e as dependências são vigiadas toda noite

## Description

O canário roda a ingestão contra o site real da Câmara toda noite e avisa quando ela falha. O Renovate abre PRs de atualização, e o gate do OSV do E01 continua valendo.

## Requirements

- **E04-REQ-01 — Canário:** Toda noite, o workflow `canary.yml` deve rodar a imagem da ingestão contra `https://www.camara.leg.br/cotas`, com armazenamento `file://` temporário.
- **E04-REQ-02 — Alerta:** SE o canário sair com 1, ENTÃO o workflow deve abrir a issue `canary`, ou comentar na que estiver aberta.
- **E04-REQ-03 — Fim do alerta:** QUANDO o canário sair com 0 e houver issue `canary` aberta, o workflow deve fechá-la com o link da execução.
- **E04-REQ-04 — Alerta sem dado:** O texto da issue deve conter só evento, ano, coluna, linha numérica e link da execução, nunca o conteúdo da linha.
- **E04-REQ-05 — Renovate:** O `renovate.json` deve cobrir os lockfiles uv e pnpm, as imagens dos Dockerfiles e do compose, e as actions fixadas por SHA.
- **E04-REQ-06 — Arquivos do release:** O Renovate deve ignorar `CHANGELOG.md`, `version.txt` e `.release-please-manifest.json`.
- **E04-REQ-07 — Gate de vulnerabilidade:** SE um PR do Renovate trouxer vulnerabilidade alta ou crítica, ENTÃO o job `osv` de `security.yml` deve falhar.

## Invariants & Boundaries

- Binding invariants: INV-6 — alerta sem dado da fonte, INV-7 — só `GITHUB_TOKEN`, sem segredo novo, INV-9 — Renovate e ferramentas abertas, INV-13 — código em inglês
- Must not change: a validação de schema e os eventos `schema_mismatch` e `download_failed` do E01. O canário usa a imagem como ela é, sem modo novo.
- Must not change: o job `osv` e o `scripts/ci/osv_gate.py` do E01. Os PRs do Renovate só passam por eles.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| R-021 · 01 | Disparo manual de `canary.yml` com a URL real | Saída 0, log `run_finished`, nenhum arquivo fora da pasta temporária | `workflow_dispatch` e log do job |
| P1-008 · 01–02 | Disparo manual com `RAPADURA_CEAP_BASE_URL` num servidor local que serve a fixture com coluna a mais | Saída 1, `schema_mismatch`, issue `canary` aberta | `workflow_dispatch` com input de URL |
| 02 | Segunda falha com issue já aberta | Um comentário novo, nenhuma issue duplicada | `scripts/ci/tests/test_canary_alert.py::test_second_failure_comments_on_open_issue` |
| 03 | Sucesso com issue aberta | Issue fechada com o link | `scripts/ci/tests/test_canary_alert.py::test_success_closes_open_issue` |
| 04 · INV-6 | Log com `schema_mismatch` e um campo extra com texto da fonte | Texto da issue sem o campo extra | `scripts/ci/tests/test_canary_alert.py::test_issue_body_keeps_only_allowed_fields` |
| 05–06 | `renovate.json` | Validador aceita, e os três arquivos do release estão em `ignorePaths` | `renovate-config-validator` no CI e `scripts/ci/tests/test_renovate_config.py::test_release_files_ignored` |
| 07 · P0-008 | PR do Renovate | Job `osv` roda no PR e bloqueia CVSS ≥ 7,0 | `scripts/ci/tests/test_osv_gate.py` (existente) e o primeiro PR do Renovate |

Verify: Disparar o workflow do canário com uma URL que devolve CSV com coluna a mais e ver a issue aberta. Disparar de novo com a URL real e ver a issue fechada. Ver o primeiro PR do Renovate e o gate do OSV nele.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-scheduled-run-and-rehearsed-deploy/epic-scheduled-run-and-rehearsed-deploy.md, Requirements e Notes
- test-design — _bmad-output/test-artifacts/test-design/test-design-architecture.md, R-014 e R-021
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-008, P1-008 e Nightly
- fixture — fixtures/ceap/README.md
- architecture — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md, AD-12

## Notes

- Decision (2026-12-22, Winston, com a delegação do autor): o canal é a issue `canary` no repositório, aberta e fechada pelo workflow com o `GITHUB_TOKEN`. Custo zero, nenhum segredo novo.
- Assumption: instalar o app do Renovate na organização é um passo do autor, que é dono da organização. O build deixa o `renovate.json` pronto e para nesse ponto.
- Assumption: a ingestão real usa cerca de 2,1 GB e 14 s (E01 S2). O runner padrão do GitHub cabe nisso.
- Assumption: o workflow agendado do GitHub para depois de 60 dias sem atividade num repositório público. O autor reativa quando isso acontecer.
