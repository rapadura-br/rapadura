---
type: epic
title: "Roda sozinho e o deploy foi ensaiado"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-7, INV-9, INV-10, INV-13]
sources:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
companions:
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
after: [epic-ceap-collection-package, epic-ceap-indicio-publication, epic-review-and-minimal-profile]
refined: false
risk: high
---

# Roda sozinho e o deploy foi ensaiado

## Description

Os jobs rodam agendados, cada serviço vira uma imagem com tag própria, e o deploy no provedor escolhido (OQ-4) é ensaiado com os trilhos de segurança ligados. Fecha o gate da Onda 0.

## Outcome

Uma Coleta nova vira Indício no perfil sem passo manual, local e no ambiente de produção ensaiado.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | habilitador |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | habilitador |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | habilitador |

## Invariants

- **INV-7 — Sem credenciais:** O repositório público não deve conter credenciais.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Done when

- Uma Coleta nova da CEAP chega ao perfil sem nenhum passo manual (gate da Onda 0).
- Cada serviço é implantado sozinho, sem implantar os outros (AD-8, INV-10).
- O deploy no provedor de OQ-4 foi ensaiado e só o web recebe tráfego de fora (AD-6, AD-9).
- Renovate ou Dependabot está ligado, e o CI falha em vulnerabilidade alta ou crítica (AD-12).

## Boundaries

- Non-goal: lançamento público; ele espera OQ-2 e OQ-3.
- Non-goal: stack de observabilidade dedicada; só logs JSON com `run_id`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md, section Rollout and integration strategy

## Notes

- Constraint (2026-12-22, do E01): o protocolo de pacote grava o `_LATEST` sem condição. Duas rodadas da mesma ingestão ao mesmo tempo podem desfazer a publicação mais nova, por exemplo na virada do ano (AD-31). O agendamento deve garantir uma rodada por vez: um timer do systemd por job, sem `Persistent` que dispare duas, e o `just run-pipeline` em sequência. Testar ao refinar este épico.

- Waits on the INIT-01 `arch-spine` (Winston) because: layout dos serviços, agendador, Node, gerenciador de pacotes e versão do buf mudam este épico.
- Waits on OQ-4 because: o deploy ensaiado precisa do provedor escolhido.
