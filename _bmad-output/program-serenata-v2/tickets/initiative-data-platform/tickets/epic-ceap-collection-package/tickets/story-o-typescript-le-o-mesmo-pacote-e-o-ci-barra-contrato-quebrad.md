---
id: 3
type: story
title: "O TypeScript lê o mesmo pacote e o CI barra contrato quebrado"
parent: epic-ceap-collection-package
covers: [E01-REQ-17, E01-REQ-18]
invariants: [INV-7, INV-10, INV-11, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, contracts/testdata/packages/README.md, docs/ci.md]
after: [2]
refined: true
hitl: true
risk: medium
---

# O TypeScript lê o mesmo pacote e o CI barra contrato quebrado

## Description

O web e os testes em TypeScript leem pacote pela mesma regra do Python: os dois resolvem o mesmo run nos pacotes de exemplo da história 2. Um PR de prova mostra que mudar `contracts/` roda todos os workflows e que contrato quebrado fica vermelho. O autor abre o PR de prova e fecha sem merge.

## Requirements

- **E01-REQ-17 — Leitura em duas linguagens:** `readLatest` em TypeScript deve resolver o mesmo run que `read_latest` em Python em cada pacote de exemplo.
- **E01-REQ-17 — Mesmas recusas:** SE `read_latest` recusa um pacote de exemplo, ENTÃO `readLatest` deve recusar o mesmo pacote.
- **E01-REQ-17 — Hash do manifesto:** `readLatest` deve calcular `manifest_sha256` sobre os bytes gravados, sem reserializar (AD-30).
- **E01-REQ-18 — Todos os workflows:** QUANDO um PR muda `contracts/`, o CI deve rodar os workflows de ingestion, intelligence e web (B-4).
- **E01-REQ-18 — Contrato quebrado:** SE um PR remove ou renumera um campo de `contracts/proto`, ENTÃO o CI deve falhar em `buf breaking` contra `main` (P1-007).

## Invariants & Boundaries

- Binding invariants: `INV-7` (sem credenciais), `INV-10` (serviços independentes), `INV-11` (contratos entre serviços), `INV-13` (código em inglês)
- Must not change: os pacotes de exemplo e a biblioteca Python das histórias 1 e 2; a TypeScript só lê, não grava pacote.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| REQ-17 | Todos os casos de `contracts/testdata/packages/expected.json` (hoje, cinco) | Mesmo run id resolvido ou a mesma recusa em Python e TypeScript | P0-001 (TS, Vitest) |
| REQ-17 | Cópias temporárias de `valid/` com um campo por vez divergente (`runId`, `producer`, `dataset`, `schemaVersion`), manifesto inválido, lista vazia ou Parquet ausente | Erro de integridade sem voltar ao run anterior | Vitest, sem modificar as amostras compartilhadas |
| REQ-17 | Dataset sem `_LATEST` e caso `latest-without-manifest/` | Distinguir ausência de publicação de erro de integridade | Vitest |
| REQ-17 | Manifesto de `valid/` | `manifest_sha256` igual nas duas linguagens | Teste em Vitest e pytest |
| REQ-18 | PR de prova que remove um campo do `Expense` | `buf breaking` vermelho; workflows de ingestion, intelligence e web disparados | P1-007, CI |
| P0-008 | Segredo falso num commit de prova | gitleaks barra em pre-commit e no CI | P0-008 |

Verify: o PR de prova aparece vermelho no GitHub com os quatro workflows listados, e `just contracts::ci` passa em `main`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md, sections Requirements, Done when
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, sections Story seam contracts, AD-30
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-001, P0-008, P1-007; B-4
- ci — docs/ci.md
- testdata — contracts/testdata/packages/README.md

## Notes

- `readLatest` também recusa manifesto cujo `runId`, `producer`, `dataset` ou `schemaVersion` difere do pedido, como o `read_latest`. Os pacotes de exemplo não cobrem esses casos: teste à parte.
- `hitl`: o autor abre o PR de prova no GitHub, confere a execução dos três serviços e a falha específica de `buf breaking` em `contracts` e fecha o PR sem merge.
