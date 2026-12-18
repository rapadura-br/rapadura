---
type: program
title: "Rapadura (Serenata v2)"
okrs: [OKR-1, OKR-2, OKR-3]
sources:
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
  - docs/superpowers/specs/2026-12-14-serenata-v2-design.md
companions:
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
  - _bmad-output/program-serenata-v2/roadmap.md
risk: high
---

# Rapadura (Serenata v2)

## Description

Qualquer brasileiro digita o nome de um político, de presidente a vereador, e vê os fatos e indícios que os dados públicos mostram, com fonte e com o rótulo de revisão humana. Indícios confirmados viram Denúncia só após aprovação humana. Base: [PRD do programa](prd-program-serenata-v2/prd-program-serenata-v2.md) e [arquitetura](arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md).

## Outcome

O cidadão vota informado e órgãos de controle recebem denúncias com prova, medidos por OKR-1 a OKR-3.

## OKRs

As faixas são uma bússola, não compromisso (decisão do autor).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Children |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento (MPF, TCU, CGU) | 0 | 1 | 5 | 20, com 1 devolução de dinheiro ou condenação | Protocolo e acompanhamento no Fala.BR ou no órgão | INIT-06, INIT-07 |
| OKR-2 | Pessoas únicas que abriram um perfil durante a campanha eleitoral | 0 | 10 mil | 100 mil | 1 milhão | Analytics próprio sem rastreio pessoal (ferramenta em OQ-8) | INIT-03, INIT-06 |
| OKR-3 | Matérias de imprensa que citam um achado do projeto | 0 | 1 | 5 veículos nacionais | Pauta recorrente na cobertura eleitoral | Clipping manual | INIT-06 |

Contramétricas: precisão dos 🟡 (parcela de "não verificado" que a revisão descarta) e exposição jurídica (ações ou notificações recebidas).

## Capabilities

| ID | Capability / Workstream | Owning Children | OKRs Moved |
| --- | --- | --- | --- |
| INIT-01 | Plataforma de dados e rastreabilidade | initiative-data-platform | OKR-1, OKR-2, OKR-3 |
| INIT-02 | Gastos de mandato (CEAP, CEAPS) | initiative-mandate-spending | OKR-1, OKR-3 |
| INIT-03 | Eleitoral (TSE), todos os cargos | initiative-electoral | OKR-2 |
| INIT-04 | Empresas e vínculos (CNPJ, CEIS/CNEP, Splink) | initiative-companies-and-links | OKR-1, OKR-3 |
| INIT-05 | Emendas parlamentares | initiative-parliamentary-amendments | OKR-1 |
| INIT-06 | Revisão e perfil público (modelo B, depois C) | initiative-review-and-profile | OKR-2, OKR-3 |
| INIT-07 | Denúncias com LLM local e aprovação humana | initiative-complaints | OKR-1 |
| INIT-08 | Esfera estadual | initiative-state-sphere | OKR-1, OKR-2 |
| INIT-09 | Esfera municipal | initiative-municipal-sphere | OKR-1, OKR-2 |

## Invariants

- **INV-1 — Fonte obrigatória:** O serviço de inteligência deve anexar a versão da Regra e os registros-fonte a todo Indício.
- **INV-2 — Rótulo não verificado:** SE um Indício não tem Decisão de revisão, ENTÃO o serviço de visualização deve mostrar o rótulo "não verificado".
- **INV-3 — Indício não é culpa:** O serviço de visualização deve apresentar cada Indício como algo a checar, nunca como prova de crime.
- **INV-4 — Sobrenome fora do público:** SE um Vínculo se apoia só em sobrenome igual, ENTÃO o serviço de inteligência deve manter o Indício fora do perfil público.
- **INV-5 — Denúncia com revisão:** SE uma Denúncia não tem aprovação humana, ENTÃO o serviço de visualização deve bloquear a exportação dela.
- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício, ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-7 — Sem credenciais:** O repositório público não deve conter credenciais.
- **INV-8 — Raw imutável:** O serviço de ingestão nunca deve sobrescrever uma Coleta já gravada.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-12 — Dentro da LGPD:** O programa deve tratar dado pessoal só com base legal prevista na LGPD.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Done when

- Cada gate de onda do [roadmap](roadmap.md) passou, da Onda 0 à Onda 6.
- Pelo menos 1 Denúncia protocolada abriu procedimento num órgão (OKR-1 Passable).
- Pelo menos 10 mil pessoas únicas abriram um perfil durante uma campanha eleitoral (OKR-2 Passable).
- Pelo menos 1 matéria de imprensa citou um achado do projeto (OKR-3 Passable).
- Nenhum Indício público viola INV-2 a INV-6, conferido por amostra antes de cada lançamento.

## Boundaries

- Non-goal: nota única de honestidade (modelo A).
- Non-goal: envio automático de denúncia.
- Non-goal: dependência de serviço pago ou proprietário.
- Non-goal: IA generativa onde regra, estatística ou modelo clássico resolve.
- Non-goal: reaproveitar o sistema do Serenata original; só ideias e regras da Rosie.

## References

- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
- roadmap — _bmad-output/program-serenata-v2/roadmap.md
- design — docs/superpowers/specs/2026-12-14-serenata-v2-design.md

## Notes

- Decision (2026-12-15): corte em iniciativas adotado literalmente do Initiative Map do PRD; ondas ficam como gates no roadmap, não como iniciativas.
- Decision (2026-12-15): ordem de construção INIT-01, INIT-06, INIT-02, INIT-03, INIT-04, INIT-05, INIT-07, INIT-08, INIT-09, conforme as dependências do PRD.
- Decision (2026-12-15): OQ-1 (nome) antecipada de "antes da hospedagem pública" para "antes da primeira linha de código da Onda 0" (autor).
- Decision (2026-12-15): OQ-4 (provedor) entra na Onda 0, porque o gate da Onda 0 exige deploy ensaiado; antes a arquitetura dizia "antes do primeiro deploy".
- Decision (2026-12-15): a AD-10 da arquitetura substitui a nota "Postgres + Django" salva no INIT-01 do PRD.
- Decision (2026-12-15): OQ-7 (repositórios) resolvida pela AD-1: um repositório com serviços independentes.
- Decision (2026-12-18): OQ-1 fechada. Nome do projeto: **Rapadura** ("é doce, mas não é mole não"), chamada "puxa a ficha". Domínio `rapadura.org.br` (livre em 2026-12-18), organização GitHub `rapadura-br`, forma no código `rapadura`. Checagem de marca no INPI (classes 42 e 45) fica com a consulta jurídica (OQ-2).
- Open question: OQ-2 — consulta jurídica (LGPD, difamação, direito eleitoral). Dono: autor. Prazo: antes do lançamento público.
- Open question: OQ-3 — conversa com a Receita Federal e outros órgãos. Dono: autor. Prazo: antes do lançamento público.
- Open question: OQ-4 — provedor de produção e armazenamento (S3 ou R2). Dono: autor com Winston. Prazo: gate da Onda 0.
- Open question: OQ-5 — data de lançamento em relação à eleição de 2028. Dono: autor. Prazo: fim da Onda 2.
- Open question: OQ-6 — limite de descarte dos 🟡 por Regra. Dono: autor. Prazo: fim da Onda 1; até lá, sem limite.
- Open question: OQ-8 — ferramenta de medição de acesso sem rastreio para OKR-2. Dono: autor. Prazo: antes do lançamento público.
