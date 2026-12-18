---
type: initiative
title: "INIT-02 — Gastos de mandato"
parent: program-serenata-v2
covers: [INIT-02]
okrs: [OKR-1, OKR-3]
sources:
  - _bmad-output/program-serenata-v2/program-serenata-v2.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
companions:
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
after: [initiative-data-platform, initiative-review-and-profile]
risk: medium
---

# INIT-02 — Gastos de mandato

## Description

CEAP da Câmara e CEAPS do Senado com as regras herdadas da Rosie. Onda 1 do [roadmap](../../roadmap.md). Detalhe em [PRD do programa](../../prd-program-serenata-v2/prd-program-serenata-v2.md#initiative-map).

## Outcome

Os 594 parlamentares em exercício têm perfil com gastos e Indícios.

## Boundaries

- Non-goal: requisitos detalhados antes da descoberta própria desta iniciativa (PRD ou refinamento).

## Discovery inputs

Insumos para a descoberta desta iniciativa, registrados em 2026-12-18 a pedido do autor. Não são requisitos: entram no PRD ou no refinamento, que decide escopo e forma.

Origem: post da thenews.cc de 2026-12-17 sobre a sessão de madrugada antes do recesso. Os valores abaixo vêm do post e **não foram verificados**; a descoberta confere cada um no ato oficial da Mesa da Câmara.

- Open question: mostrar no perfil e numa página geral a **linha do tempo dos limites** (teto da verba de gabinete, valor da CEAP por UF, auxílio-moradia), cada mudança com o ato de origem. Segundo o post, o teto da verba de gabinete foi de R$ 133.170,54 (jan/2026) para R$ 165.806,07 e agora para R$ 197.894,37 por mês (+48,6% no ano); CEAP e auxílio-moradia serão corrigidos pela inflação, com valores ainda não divulgados.
- Open question: tratar as **novas despesas liberadas na CEAP** (condomínio e IPTU de imóvel alugado em Brasília, recarga de carro elétrico, escolha de assento especial em voo), mostrando quem passa a usar cada uma, quanto e com qual fornecedor. Depende de como os dados abertos da Câmara vão categorizar essas despesas.
- Open question: mostrar a **verba de gabinete por deputado**: quantos secretários parlamentares, quanto do teto cada gabinete usa e como isso se compara aos pares. Fonte candidata: dados de pessoal de gabinete publicados pela Câmara.
- Open question: até onde vai o rótulo nessas visões. Gasto dentro da regra é **fato com fonte**, não Indício (INV-3); só o que foge da regra vira Indício (INV-1).

### Ideia de futuro (pós-v1): rastreador do dinheiro

- Open question: um **rastreador do dinheiro** que segue cada verba e auxílio (CEAP, verba de gabinete, auxílio-moradia, emendas) até o destino final (fornecedor, empresa, sócios, favorecido) e mostra se os valores fazem sentido frente aos pares e a referências de mercado. Cruza INIT-02, INIT-04 e INIT-05; pede descoberta própria de produto (John) antes de virar escopo.
- Decision: o rastreador fica fora do primeiro refinamento do INIT-02 e volta num segundo refinamento, como funcionalidade nova depois da v1 (autor, 2026-12-18).

## References

- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md, section Initiative map
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
- roadmap — _bmad-output/program-serenata-v2/roadmap.md
