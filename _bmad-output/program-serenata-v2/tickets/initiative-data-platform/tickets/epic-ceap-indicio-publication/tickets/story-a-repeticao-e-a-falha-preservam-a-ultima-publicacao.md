---
id: 2
type: story
title: "A repetição e a falha preservam a última publicação"
parent: epic-ceap-indicio-publication
covers: [E02-REQ-02, E02-REQ-03, E02-REQ-14, E02-REQ-20, E02-REQ-21, E02-REQ-22, E02-REQ-23, E02-REQ-24, E02-REQ-25]
invariants: [INV-1, INV-10, INV-11, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/collections_ceap/v1/expense.proto, contracts/proto/rapadura/collections_ceap/v1/source_file.proto]
after: [1]
refined: true
hitl: false
risk: high
---

# A repetição e a falha preservam a última publicação

## Description

O autor repete o job de S1 com entradas sintéticas sem esperar pelo PR #15. S3 reutiliza a leitura e a publicação seguras desta história.

## Requirements

- **E02-REQ-02 — Coleta completa:** SE faltar qualquer Parquet obrigatório no pacote ou manifesto, ENTÃO o leitor deve rejeitar a Coleta.
- **E02-REQ-03 — Integridade:** SE a integridade falhar, ENTÃO o leitor deve recusar a entrada antes de comparar runs.
- **E02-REQ-14 — Origem verificável:** SE a origem não for única, ENTÃO o produtor deve impedir a publicação daquela referência.
- **E02-REQ-20 — Linhagem:** QUANDO o ponteiro mudar durante a leitura, o manifesto deve citar somente a entrada fixada.
- **E02-REQ-21 — Publicação:** O leitor deve ignorar runs parciais.
- **E02-REQ-22 — Primeira publicação:** SE faltar a primeira Coleta, ENTÃO o job deve terminar com código 1.
- **E02-REQ-23 — Repetição:** QUANDO a mesma Coleta íntegra retornar na versão 1, o job deve terminar com código 0 sem escrita.
- **E02-REQ-24 — Reavaliação:** QUANDO B substituir A, o produtor deve publicar B em outro run.
- **E02-REQ-25 — Falha:** SE a rodada falhar, ENTÃO o leitor deve continuar vendo a última publicação íntegra.

## Invariants & Boundaries

- Binding invariants: INV-1 — fonte, INV-10 — independência, INV-11 — contratos, INV-13 — inglês
- Must not change: Executar em file:// e no S3 local com a Regra fixa na versão 1. A paridade entre linguagens fica no E01.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| P1-002 · 22–24 | Sem Coleta, depois A, A novamente e B | 1 sem publicação, primeira saída, 0 sem escrita, novo run preservando A | Integração nos dois armazenamentos |
| P0-001 · 03, 21 | Run sem manifesto ou hash divergente, mesmo com id repetido | Nenhum run parcial selecionado. Entrada apontada inválida recusada | Protocolo Python |
| P0-001, P1-002 · 21, 25 | Falha no dbt, após Parquets ou antes de trocar o ponteiro | 1, ponteiro anterior intacto ou ausente na estreia | Injeção de falhas |
| 02–03 | Cada arquivo ausente ou omitido do manifesto. Divergência de produtor, dataset, versão, run ou schema | Código 1 antes do processamento, mesmo em repetição | Mutação isolada |
| 14 | Referência órfã, ambígua ou de outro Político | Código 1, rodada não publicada e último ponteiro intacto (ou ausente na estreia) | Integração |
| 20 | Troca de A para B após resolução, JSON de A com espaços | Somente A e hash dos bytes originais de A. B só na próxima rodada | Leitor instrumentado |
| INV-10, INV-11, INV-13 | Job isolado | Só contratos versionados entre serviços e código em inglês | CI e revisão do diff |

Verify: Conferir códigos de saída, objetos e ponteiros nos dois armazenamentos após repetição, troca de entrada e falha. Executar `just contracts::ci` e `just intelligence::ci`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-20
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P1-002, P0-001
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest
- contract — contracts/proto/rapadura/collections_ceap/v1/expense.proto, Expense
- contract — contracts/proto/rapadura/collections_ceap/v1/source_file.proto, SourceFile

## Notes

- Decision (2026-12-22, Winston, com a delegação do autor): uma referência de evidência que não resolve uma despesa única da Coleta fixada interrompe a rodada com código 1 e mantém a última publicação (E02-REQ-14). Publicar um Indício sem origem verificável quebraria a INV-1.
- Assumption: risco alto por perda da última publicação. Após falha de escrita, repetir a rodada em outro processo e conferir a recuperação.
