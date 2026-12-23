---
id: 3
type: story
title: "O Indício mantém o id e pede nova revisão"
parent: epic-ceap-indicio-publication
covers: [E02-REQ-16, E02-REQ-17, E02-REQ-20, E02-REQ-23, E02-REQ-24, E02-REQ-25, E02-REQ-26, E02-REQ-27, E02-REQ-28, E02-REQ-29, E02-REQ-30]
invariants: [INV-1, INV-6, INV-10, INV-11, INV-13]
context: [_bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/publication/v1/indicio.proto, _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md]
after: [2]
refined: true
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
- Must not change: O exportador e o estado de revisão pertencem ao web (E03). Esta história cria só o contrato `rapadura.review_decisions.v1` e uma fixture sintética; nenhum código do web.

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

- parent — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Requirements e Notes
- architecture — _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-20
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P1-001, P1-002, P0-005, P0-001
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest

## Notes

- Resolved (2026-12-23): Contrato do snapshot = D2 do E03, aprovado por Winston em 2026-12-22 ([épico E03](../../epic-review-and-minimal-profile/epic-review-and-minimal-profile.md), Notes e D2): `rapadura.review_decisions.v1.ReviewDecision` em `review_decisions.parquet`, campos obrigatórios `indicio_id`, `rule_version` (inteiro), `decision` (confirmado ou descartado), `decided_at` (UTC); uma decisão vigente por `indicio_id`; duplicata ou versão futura recusam o snapshot inteiro; publicado em `web/review_decisions/v1/<run_id>/` pelo protocolo comum, com `inputs=[]`. A D2 diz que o proto e a fixture saem antes do exportador para o E02 não esperar: esta história cria o proto em `contracts/proto/rapadura/review_decisions/v1/` (contrato primeiro, INV-11) e uma fixture sintética; o exportador continua no E03.
- Resolved (2026-12-23): E02-REQ-24 × AD-18 não conflitam. Um snapshot novo é uma entrada nova: o `inputs` do manifesto muda e a AD-18 manda reprocessar. Só a versão da Regra mudar implica código novo da inteligência, e o S2 (PR #27) já republica quando o `producerVersion` muda. Nenhum campo novo no Manifest.
- Assumption: risco alto por reutilização de decisão antiga. Comparar manualmente a lista de pendências com um histórico sintético de três versões.
- Verificar também: troca isolada da versão da Regra de v1 para v2 (novo `producerVersion`), com e sem achados: id estável, versão atualizada e repetição sem escrita.
