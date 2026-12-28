---
type: initiative
title: "INIT-02 — Gastos de mandato"
parent: program-rapadura
covers: [INIT-02]
okrs: [OKR-1, OKR-3]
sources:
  - _bmad-output/program-rapadura/program-rapadura.md
  - _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md
companions:
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
after: [initiative-data-platform, initiative-review-and-profile]
risk: medium
---

# INIT-02 — Gastos de mandato

## Description

CEAP da Câmara e CEAPS do Senado com as regras herdadas da Rosie. Onda 1 do [roadmap](../../roadmap.md). Detalhe em [PRD do programa](../../prd-program-rapadura/prd-program-rapadura.md#initiative-map).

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

### Regras da Rosie medidas na CEAP real (2026-12-27)

Lidas no [código da Rosie](https://github.com/okfn-brasil/serenata-de-amor/tree/main/rosie/rosie) e medidas na CEAP de 2023 a 2026. Insumo para a próxima Regra; a escolha é do autor.

**Teto mensal por subcota.** Os limites da Rosie param em 2017. Os vigentes, com a origem de cada um:

| Subcota | Limite mensal | Vigência | Origem |
| --- | --- | --- | --- |
| 3 · Combustíveis | R$ 9.392,00 | desde 01/02/2023 (antes, R$ 6.000,00 segundo a Rosie; não conferido no ato) | Ato da Mesa 270/2023 |
| 120 · Locação de veículos | R$ 12.713,00 | até o reajuste de 27/05/2025 | Ato da Mesa 183/2017 |
| 120 · Locação de veículos | R$ 18.970,42 | desde 27/05/2025 (calculado: IPCA de maio/2017 a fevereiro/2025, tabela 1737 do IBGE; 73 meses da CEAP param neste valor exato) | Ato da Mesa 196/2025, art. 4º |
| 122 · Táxi, pedágio e estacionamento | R$ 2.700,00 | desde 01/04/2015 | Ato da Mesa 4/2015 |
| 8 · Segurança | R$ 8.700,00 | desde 01/04/2015 | Ato da Mesa 4/2015 |

- O [texto consolidado do Ato 43/2009](https://www2.camara.leg.br/legin/int/atomes/2009/atodamesa-43-21-maio-2009-588364-normaatualizada-cd-mesa.html) ainda mostra R$ 12.713,00 para locação. Usar esse valor criaria cerca de 1.500 falsos positivos.
- O Ato da Mesa 281/2026 corrige os limites pelo IPCA a partir de 01/02/2027. A Regra precisa dos valores novos antes disso.
- **Resultado (2026-12-28): a Regra do teto não foi construída, porque não acharia nada.** Somar o valor do documento menos a glosa cria falsos positivos: a fonte repete a mesma nota numa linha de ajuste, e há notas pagas só em parte. Pelo valor pago (`net_value_cents` com o sinal trocado nestas subcotas), a Câmara já corta no teto: 2.037 meses param exatamente nele. Fora janeiro de 2023, 7 meses passam do teto, todos com devolução registrada.
- Em janeiro de 2023, 13 deputados passam do limite antigo de combustível e só um passa do novo. A Câmara parece ter aplicado o limite novo antes da vigência.
- Uma Regra futura que some valores pagos precisa antes definir o significado do líquido (AD-28).

**Mesma nota paga mais de uma vez (rejeitada pelo autor em 2026-12-28: aponta erro de controle, não algo suspeito; não é da Rosie).** Mesmo deputado, fornecedor, número, data e valor da nota, em registros com `document_id` diferentes, e soma paga maior que o valor da nota: 457 grupos, 203 deles com nota de R$ 100 ou mais e 37 com nota de R$ 1.000 ou mais. Ficam fora telefonia, Correios, passagens aéreas e auxílio-moradia, os códigos da Câmara no lugar do CNPJ e números de nota com menos de 3 caracteres.

- Open question: explicações inocentes, como número de nota digitado errado ou uma nota que cobre dois meses. O revisor confere abrindo os documentos.

As próximas Regras estão em [Fornecedores com vínculo que o cidadão precisa ver](../initiative-companies-and-links/tickets/epic-linked-suppliers/epic-linked-suppliers.md).

**Refeição de preço atípico.** Com o critério da Rosie só para restaurantes conhecidos (média mais três desvios, mais de 3 deputados e 20 notas), são 140 notas de 72 deputados, com mediana de R$ 127. Uma em cada três fica abaixo de R$ 100.

### Ideia de futuro (pós-v1): rastreador do dinheiro

- Open question: um **rastreador do dinheiro** que segue cada verba e auxílio (CEAP, verba de gabinete, auxílio-moradia, emendas) até o destino final (fornecedor, empresa, sócios, favorecido) e mostra se os valores fazem sentido frente aos pares e a referências de mercado. Cruza INIT-02, INIT-04 e INIT-05; pede descoberta própria de produto (John) antes de virar escopo.
- Decision: o rastreador fica fora do primeiro refinamento do INIT-02 e volta num segundo refinamento, como funcionalidade nova depois da v1 (autor, 2026-12-18).

## References

- prd-program — _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md, section Initiative map
- arch-enterprise — _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
- roadmap — _bmad-output/program-rapadura/roadmap.md
