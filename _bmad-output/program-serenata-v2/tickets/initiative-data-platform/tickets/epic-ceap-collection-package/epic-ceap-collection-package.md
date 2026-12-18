---
type: epic
title: "Uma Coleta da CEAP vira pacote"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-7, INV-8, INV-9, INV-10, INV-11, INV-13]
sources:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
companions:
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
after: []
refined: false
risk: medium
---

# Uma Coleta da CEAP vira pacote

## Description

O repositório nasce com os três serviços, `contracts/` em proto3 com buf e CI por serviço, e o serviço de ingestão grava uma Coleta da CEAP como pacote `collections` versionado.

## Outcome

O autor roda o job de ingestão e vê a Coleta da CEAP gravada como pacote com raw imutável, manifesto e `_LATEST`.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | habilitador |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | habilitador |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | habilitador |

## Invariants

- **INV-7 — Sem credenciais:** O repositório público não deve conter credenciais.
- **INV-8 — Raw imutável:** O serviço de ingestão nunca deve sobrescrever uma Coleta já gravada.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Done when

- O job de ingestão grava um pacote `collections/v1/<run_id>/` da CEAP com `_manifest.json` e `_LATEST` escrito por último (AD-2, AD-3).
- Rodar o job de novo cria um novo `run_id` e não altera a Coleta já gravada (INV-8).
- O CI roda só o workflow da pasta alterada, executa `buf breaking` e o scanner de segredos (AD-1, AD-11, INV-7).
- O teste de contrato confirma que o Parquet gravado bate com a mensagem proto do `collections` (AD-11).

## Boundaries

- Non-goal: regras de negócio sobre os dados; a ingestão só coleta (contrato `collections`).
- Non-goal: CEAPS do Senado e outras fontes (INIT-02 em diante).
- Touch point: `contracts/` — define o primeiro contrato; os épicos 2 e 3 acrescentam os seus.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md, section Rollout and integration strategy

## Notes

- Waits on the INIT-01 `arch-spine` (Winston) because: layout dos serviços, agendador, Node, gerenciador de pacotes e versão do buf mudam este épico.
