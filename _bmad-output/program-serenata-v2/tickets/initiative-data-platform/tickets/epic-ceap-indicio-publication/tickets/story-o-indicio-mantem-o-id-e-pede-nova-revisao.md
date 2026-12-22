---
id: 3
type: story
title: "O Indício mantém o id e pede nova revisão"
parent: epic-ceap-indicio-publication
covers: [E02-REQ-16, E02-REQ-17, E02-REQ-20, E02-REQ-23, E02-REQ-24, E02-REQ-25, E02-REQ-26, E02-REQ-27, E02-REQ-28, E02-REQ-29, E02-REQ-30]
invariants: [INV-1, INV-6, INV-10, INV-11, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto]
after: [2]
refined: false
hitl: false
risk: high
---

# O Indício mantém o id e pede nova revisão

## Description

Após o acordo com E03, o job de S2 sinaliza decisões antigas em um snapshot sintético. S4 usa esse fluxo com a Coleta do E01.

## Requirements

- **E02-REQ-16 — Estabilidade:** QUANDO só o snapshot mudar, o Indício deve conservar o id.
- **E02-REQ-17 — Conteúdo:** O leitor deve identificar o Indício associado à decisão.
- **E02-REQ-20 — Linhagem:** O manifesto deve citar o snapshot consumido mesmo quando vazio.
- **E02-REQ-23 — Repetição:** QUANDO as entradas íntegras se repetirem, o produtor deve evitar nova escrita.
- **E02-REQ-24 — Reavaliação:** QUANDO apenas o snapshot mudar, o job deve gerar outra publicação.
- **E02-REQ-25 — Falha:** SE o acesso falhar, ENTÃO o job deve terminar com código 1 sem alterar o ponteiro.
- **E02-REQ-26 — Antes da revisão:** SE ainda não existir snapshot, ENTÃO o manifesto deve citar apenas a Coleta.
- **E02-REQ-27 — Decisões:** O job deve substituir integralmente as decisões anteriores pelas do snapshot fixado.
- **E02-REQ-28 — Snapshot perdido:** SE desaparecer o snapshot já consumido, ENTÃO o job deve preservar a publicação anterior.
- **E02-REQ-29 — Nova revisão:** SE a decisão anteceder a versão atual, ENTÃO o job deve sinalizar nova revisão inclusive em descartes.
- **E02-REQ-30 — Sem pendência de nova revisão:** SE a versão coincidir ou faltar decisão correspondente, ENTÃO o job deve manter o sinal falso.

## Invariants & Boundaries

- Binding invariants: INV-1 — fonte, INV-6 — dados pessoais, INV-10 — independência, INV-11 — contratos, INV-13 — inglês
- Must not change: O acordo com E03 antecede esta história. O exportador e o estado de revisão pertencem ao web. As propostas de E02-REQ-24 e E02-REQ-27 não integram o aceite.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| P1-001 · 17, 27, 29–30 | Snapshot com versão inferior, igual, outro id ou descarte anterior | Sinal verdadeiro apenas para versão inferior do mesmo id, inclusive descarte | Integração dbt |
| P1-002 · 20, 23–24, 26 | Sem snapshot duas vezes, primeiro snapshot vazio, repetição | Duas publicações ao todo. Segunda inclui ambas as entradas e seus hashes. Repetições retornam 0 sem escrita | Inspeção dos manifestos |
| P0-005 · 16 | Mesma Coleta reconstruída após troca do snapshot | Mesmo id para as mesmas chaves, Regra e Político | Comparação com vetor fixo |
| P0-001, P1-002 · 25, 28 | Manifesto ou Parquet ausente, hash errado, ponteiro perdido após consumo ou acesso negado na estreia | 1 sem troca do ponteiro de saída | Integração |
| 27, 30 | Snapshot completo substitui outro e omite uma decisão anterior | Decisão removida não afeta a saída. Sem dados pessoais do revisor | Comparação entre rodadas |
| INV-10, INV-11, INV-13 | Job isolado | Só contratos versionados entre serviços e código em inglês | CI e revisão do diff |

Verify: Comparar id, versão, nova revisão e linhagem entre rodadas com e sem decisões. Executar `just contracts::ci` e `just intelligence::ci`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-20
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P1-001, P1-002, P0-005, P0-001
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest

## Notes

- Unknown: Qual contrato de snapshot com descriptor o E03 disponibilizará e como o responsável pelo protocolo resolverá o conflito de E02-REQ-24 com AD-18?
- Assumption: risco alto por reutilização de decisão antiga. Comparar manualmente a lista de pendências com um histórico sintético de três versões.
- Open question: após o acordo em E02-REQ-24, validar a troca isolada de v1 para v2 com e sem achados. Se houver reprocessamento, conferir id estável, versão atualizada e repetição sem escrita.
