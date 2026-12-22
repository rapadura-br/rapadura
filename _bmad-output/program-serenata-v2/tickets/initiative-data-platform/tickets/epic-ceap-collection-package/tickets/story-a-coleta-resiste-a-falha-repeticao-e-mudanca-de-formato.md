---
id: 2
type: story
title: "A Coleta resiste a falha, repetição e mudança de formato"
parent: epic-ceap-collection-package
covers: [E01-REQ-11, E01-REQ-12, E01-REQ-13, E01-REQ-14, E01-REQ-15, E01-REQ-16, E01-REQ-21, E01-REQ-23]
invariants: [INV-8, INV-11, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, contracts/testdata/packages/README.md, fixtures/ceap/README.md]
after: [1]
refined: true
hitl: false
risk: high
---

# A Coleta resiste a falha, repetição e mudança de formato

## Description

A Coleta da história 1 passa a aguentar os caminhos ruins: o leitor de pacote nunca devolve um run pela metade ou adulterado, e o job não grava pacote repetido nem pacote de um arquivo com formato novo. Esta história também grava os pacotes de exemplo que a história 3 lê em TypeScript.

## Requirements

- **E01-REQ-11 — Run sem manifesto:** SE uma pasta de run não tem `_manifest.json`, ENTÃO `read_latest` deve ignorar esse run.
- **E01-REQ-12 — Falha antes do `_LATEST`:** SE o produtor falha antes de gravar `_LATEST`, ENTÃO `read_latest` deve resolver o run anterior.
- **E01-REQ-13 — Hash divergente:** SE o SHA-256 de um arquivo difere do manifesto, ENTÃO `read_latest` deve recusar o pacote com erro.
- **E01-REQ-14 — Nada mudou:** SE os pares (ano, `content_sha256`) são iguais aos do `source_files.parquet` do `_LATEST`, ENTÃO o job deve sair com 0 (AD-30).
- **E01-REQ-14 — Sem pacote repetido:** SE nada mudou, ENTÃO o job não deve gravar pasta de run nem alterar o `_LATEST`.
- **E01-REQ-15 — Arquivo novo:** QUANDO um CSV da fonte muda, o job deve gravar um run id novo.
- **E01-REQ-15 — Runs anteriores intactos:** QUANDO o job grava um run novo, os arquivos dos runs anteriores devem manter os mesmos bytes (INV-8).
- **E01-REQ-16 — Formato mudou:** SE o cabeçalho, o BOM ou a codificação de um CSV muda, ENTÃO o job deve registrar `schema_mismatch` com ano e coluna.
- **E01-REQ-16 — Saída do `schema_mismatch`:** QUANDO o job registra `schema_mismatch`, o job deve sair com 1 sem alterar o `_LATEST`.
- **E01-REQ-21 — Dinheiro fora do formato:** SE um valor de dinheiro não casa com `-?[0-9]+(\.[0-9]{1,2})?`, não cabe em `int64` centavos ou não é vazio, ENTÃO o job deve registrar `schema_mismatch` (AD-28).
- **E01-REQ-21 — Vazio em campo obrigatório:** SE um valor vazio cai em campo de dinheiro não `optional`, ENTÃO o job deve registrar `schema_mismatch` (AD-28).
- **E01-REQ-21 — `_LATEST` intacto:** QUANDO um valor de dinheiro gera `schema_mismatch`, o job deve sair com 1 sem alterar o `_LATEST`.
- **E01-REQ-23 — Primeira rodada:** SE não existe `_LATEST`, ENTÃO o job deve gravar o primeiro pacote, sem registrar `nothing_changed`.
- **Falha de download:** SE o download falha na rede ou responde HTTP diferente de 200, ENTÃO o job deve registrar `download_failed`.
- **Saída do `download_failed`:** QUANDO o job registra `download_failed`, o job deve sair com 1 sem gravar pacote.

## Invariants & Boundaries

- Binding invariants: `INV-8` (raw imutável), `INV-11` (contratos entre serviços), `INV-13` (código em inglês)
- Must not change: os campos do contrato e o formato do pacote da história 1.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| REQ-11 | `contracts/testdata/packages/run-without-manifest/` | Run sem manifesto ignorado | P0-001 (Python) |
| REQ-12 | `failed-before-latest/` | Resolve o run anterior | P0-001 (Python) |
| REQ-13 | `bad-hash/` | Erro de hash; nenhum dado devolvido | P0-001 (Python) |
| REQ-11 a 13 | `valid/` | Resolve o run do `_LATEST` | P0-001 (Python) |
| REQ-14 | Job duas vezes com a mesma fixture | Segunda rodada: exit 0, log `nothing_changed`, nenhuma pasta nova | P1-002 |
| REQ-15 | Segunda rodada com um ano alterado | Run id novo; bytes dos runs antigos iguais | P1-012 |
| REQ-16 | Coluna faltando, coluna nova, sem BOM, Latin-1 | `schema_mismatch` com o ano e, quando houver, a coluna; exit 1; `_LATEST` igual | P1-008 |
| REQ-21 | `1,50`, `1.234,56`, `1.505`, vazio em `vlrLiquido` | `schema_mismatch` com o ano e a coluna; exit 1; `_LATEST` igual | P1-008, P1-011 |
| REQ-23 | Armazenamento vazio | Exit 0, pacote gravado, sem log `nothing_changed` | P1-002 |
| Download | HTTP 500 no servidor de fixture | `download_failed`, exit 1, nada gravado no pacote | Teste de integração |

Verify: `just ingestion::ci` e `just contracts::ci` passam com os quatro pacotes de exemplo em `contracts/testdata/packages/`.

Evidência manual, fora do CI: a comparação dos dois downloads reais (Notes). Nenhum teste de PR acessa o site da Câmara (R-021).

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md, section Requirements
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, sections Component and state flows, AD-25, AD-28, AD-30
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-001, P1-002, P1-008, P1-011, P1-012
- testdata — contracts/testdata/packages/README.md

## Notes

- Resolved (2026-12-22): a suposição caiu; ver as AD-25 e AD-30 revisadas. Pergunta original: a AD-25 supõe que a Câmara regera o CSV com os mesmos bytes quando o conteúdo não muda. Quem constrói esta história baixa a CEAP real à mão em dois dias diferentes, compara o SHA-256 do CSV de 2023 e anota o resultado no plano; se mudar, a AD-25 volta para o Winston antes do merge.
- Risco alto: além dos critérios, rodar o job duas vezes contra o S3 local e listar o bucket para conferir que a segunda rodada não criou nenhum objeto.
