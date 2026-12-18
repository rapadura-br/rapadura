---
type: initiative
title: "INIT-01 — Plataforma de dados e rastreabilidade"
parent: program-serenata-v2
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
sources:
  - _bmad-output/program-serenata-v2/program-serenata-v2.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
companions:
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
after: []
risk: high
---

# INIT-01 — Plataforma de dados e rastreabilidade

## Description

Os três serviços independentes rodam com a arquitetura final, contratos, CI e caminho de deploy, e uma Regra da CEAP atravessa os três. Onda 0 do [roadmap](../../roadmap.md). Detalhe em [PRD do programa](../../prd-program-serenata-v2/prd-program-serenata-v2.md#initiative-map).

## Outcome

Uma Coleta nova vira Indício no perfil sem passo manual, rodando local, e o deploy foi ensaiado.

## Boundaries

- Non-goal: requisitos detalhados antes da descoberta própria desta iniciativa (PRD ou refinamento).

## References

- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md, section Initiative map
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
- roadmap — _bmad-output/program-serenata-v2/roadmap.md

## Notes

- Parked: "deveria ser microserviços e não um grande monolito"; "podemos inclusive transformar em 3 repos apartados" (resolvido por AD-1: um repositório, serviços independentes).
- Parked: pensar desde já onde vai ser o deploy, para o processo ser tranquilo depois.
- Decision (2026-12-15): a nota do PRD "Postgres + Django para o serviço" foi substituída pela AD-10 (React Router v8 + Vite em TypeScript, Postgres 18).
