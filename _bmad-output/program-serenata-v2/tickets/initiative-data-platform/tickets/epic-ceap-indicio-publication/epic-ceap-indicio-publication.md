---
type: epic
title: "Um Indício da CEAP é publicado"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-1, INV-6, INV-9, INV-10, INV-11, INV-13]
sources:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
companions:
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
after: [epic-ceap-collection-package]
refined: false
risk: medium
---

# Um Indício da CEAP é publicado

## Description

O serviço de inteligência lê o pacote `collections` da CEAP, modela com DuckDB e dbt, roda uma Regra herdada da Rosie e publica Indícios com id estável no pacote `publication`.

## Outcome

O autor roda o job de inteligência e vê Indícios da CEAP publicados com fonte, versão da Regra e id estável.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | habilitador |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | habilitador |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | habilitador |

## Invariants

- **INV-1 — Fonte obrigatória:** O serviço de inteligência deve anexar a versão da Regra e os registros-fonte a todo Indício.
- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício, ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Done when

- O job de inteligência lê só o `_LATEST` do `collections/v1` e grava um pacote `publication/v1/<run_id>/` (AD-2, AD-3).
- Cada Indício publicado carrega a versão da Regra e os registros-fonte (INV-1).
- Reprocessar a mesma Coleta gera os mesmos ids de Indício (AD-4).
- O teste de contrato confirma que o Parquet do `publication` bate com a mensagem proto (AD-11).

## Boundaries

- Non-goal: mais de uma Regra da CEAP; o restante das regras da Rosie fica no INIT-02.
- Non-goal: resolução de entidades com Splink (INIT-04).
- Touch point: `contracts/` — acrescenta o contrato `publication`; owner: epic-ceap-collection-package.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md, section Rollout and integration strategy

## Notes

- Waits on the INIT-01 `arch-spine` (Winston) because: layout dos serviços, agendador, Node, gerenciador de pacotes e versão do buf mudam este épico.
