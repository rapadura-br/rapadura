---
type: epic
title: "O revisor decide e o perfil mostra"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-2, INV-3, INV-6, INV-10, INV-11, INV-12, INV-13]
sources:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
companions:
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
after: [epic-ceap-indicio-publication]
refined: false
risk: medium
---

# O revisor decide e o perfil mostra

## Description

O serviço web carrega o pacote `publication` no próprio Postgres, mostra um perfil mínimo com o rótulo de não verificado, deixa o revisor logado confirmar ou descartar, e a decisão volta à inteligência pelo pacote `review-decisions`.

## Outcome

O autor revisa um Indício da CEAP e, depois da rodada seguinte da inteligência, o perfil mostra a decisão.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | habilitador |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | habilitador |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | habilitador |

## Invariants

- **INV-2 — Rótulo não verificado:** SE um Indício não tem Decisão de revisão, ENTÃO o serviço de visualização deve mostrar o rótulo "não verificado".
- **INV-3 — Indício não é culpa:** O serviço de visualização deve apresentar cada Indício como algo a checar, nunca como prova de crime.
- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício, ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-12 — Dentro da LGPD:** O programa deve tratar dado pessoal só com base legal prevista na LGPD.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Done when

- O perfil de um parlamentar mostra os Indícios da CEAP, e os que não têm Decisão de revisão aparecem como "não verificado" (INV-2).
- Só um revisor logado com segundo fator confirma ou descarta um Indício (AD-12).
- Uma decisão de revisão aparece no pacote `review-decisions/v1` e o perfil a reflete depois da rodada seguinte da inteligência.
- As páginas públicas saem renderizadas no servidor e enviam Content Security Policy restritiva (AD-10, AD-12).

## Boundaries

- Non-goal: busca por nome, priorizador da fila e perfil modelo B completo (INIT-06, Onda 1).
- Non-goal: identidade visual; a tela da Onda 0 é mínima até o `ux-system` da Sally.
- Touch point: `contracts/` — acrescenta o contrato `review-decisions`; owner: epic-ceap-collection-package.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md, section Rollout and integration strategy

## Notes

- Waits on the INIT-01 `arch-spine` (Winston) because: layout dos serviços, agendador, Node, gerenciador de pacotes e versão do buf mudam este épico.
