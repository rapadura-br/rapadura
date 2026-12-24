---
title: "Rapadura — Program PRD"
template: prd-program
label: "Program PRD"
version: 1.1.0
status: final
created: "2026-12-14"
updated: "2026-12-14"
sources:
  - docs/superpowers/specs/2026-12-14-rapadura-design.md
---

# Rapadura — Program PRD

## Table of Contents

- [Problem and vision](#problem-and-vision)
- [OKRs](#okrs)
- [Scope and non-goals](#scope-and-non-goals)
- [Invariants](#invariants)
- [Shared nouns and seams](#shared-nouns-and-seams)
- [Initiative map](#initiative-map)
- [Rollout and integration strategy](#rollout-and-integration-strategy)
- [Deferred decisions and risks](#deferred-decisions-and-risks)

## Problem and vision
Este documento é para o autor do projeto e para quem for construir as iniciativas. Ele parte do design em [2026-12-14-rapadura-design.md](../../../docs/superpowers/specs/2026-12-14-rapadura-design.md).

**Problema:** o cidadão comum não tem como saber, de forma fácil e com fonte, se um político é confiável. Os dados que mostram indícios de irregularidade são abertos, mas estão espalhados por várias bases (Câmara, Senado, TSE, CGU, Receita) que ninguém cruza. A Operação Serenata de Amor (OKBR, 2016) provou o modelo com o reembolso da Cota Parlamentar, mas está parada há cerca de 2 anos e nunca saiu dessa única base.

**Visão:** qualquer brasileiro digita o nome de um político, de presidente a vereador, e vê os fatos e indícios que os dados públicos mostram. Cada item tem fonte e diz se uma pessoa já conferiu. Indícios com prova suficiente viram rascunho de denúncia, que só sai após revisão humana. O uso pesa mais em período eleitoral.

**Por quê:** é um projeto social de uma pessoa, movido pela indignação com políticos que acham que podem passar todo mundo pra trás.

## OKRs
Sucesso, nas palavras do autor: alguém olhando para o projeto e conseguindo **prender políticos, influenciar votos e viralizar**, sem que o autor seja preso ou morto por isso.

As faixas são uma bússola, não compromisso: é um projeto pessoal, tocado com calma; se não der certo, fica de aprendizado (decisão do autor).

| OKR | Medida | Base | Passable | Good | Excellent | Como medir | INITs |
|---|---|---|---|---|---|---|---|
| **OKR-1 — Responsabilização** | Denúncias protocoladas que abriram procedimento (MPF, TCU, CGU) | 0 | 1 | 5 | 20, com 1 devolução de dinheiro ou condenação | Protocolo e acompanhamento no Fala.BR ou no órgão | INIT-06, INIT-07 |
| **OKR-2 — Voto informado** | Pessoas únicas que abriram um perfil durante a campanha eleitoral | 0 | 10 mil | 100 mil | 1 milhão | Analytics próprio sem rastreio pessoal | INIT-03, INIT-06 |
| **OKR-3 — Alcance** | Matérias de imprensa que citam um achado do projeto | 0 | 1 | 5 veículos nacionais | Pauta recorrente na cobertura eleitoral | Clipping manual | INIT-06 |

Contramétricas:
- **Precisão dos 🟡** (protege OKR-2 e OKR-3): parcela de indícios publicados como "não verificado" que a revisão depois descarta.
- **Exposição jurídica** (protege OKR-1 e OKR-3): ações judiciais ou notificações recebidas.

## Scope and non-goals
**Tipo de programa:** greenfield. Do Serenata original, só ideias e regras da Rosie são reaproveitadas, não o sistema.

**Critério de ordem (decisão do autor):** do mais fácil para o mais difícil. A eleição municipal de 2028 não antecipa a esfera municipal.

**Agora (Onda 1):**
- Plataforma de dados (INIT-01), Gastos de mandato da Câmara e do Senado (INIT-02), revisão e perfil modelo B (INIT-06).
- Tudo roda local.

**Ondas seguintes:**
- Eleitoral/TSE de todos os cargos (INIT-03), após o gate da Onda 1.
- Empresas e vínculos (INIT-04) e Emendas (INIT-05), após o TSE.
- Denúncias (INIT-07) e perfil comparativo modelo C, quando houver indícios confirmados.
- Esfera estadual (INIT-08), depois municipal (INIT-09).
- Hospedagem pública, após consulta jurídica (OQ-2).

**Nunca:**
- Nota única de honestidade (modelo A).
- Envio automático de denúncia.
- Dependência de serviço pago ou proprietário.
- IA generativa onde regra, estatística ou modelo clássico resolve.

## Invariants

Regras escritas em português no padrão EARS (decisão do autor). Todo código é em inglês.

- **INV-1 — Fonte obrigatória:** O serviço de inteligência deve anexar a versão da Regra e os registros-fonte a todo Indício.
- **INV-2 — Rótulo não verificado:** SE um Indício não tem Decisão de revisão, ENTÃO o serviço de visualização deve mostrar o rótulo "não verificado".
- **INV-3 — Indício não é culpa:** O serviço de visualização deve apresentar cada Indício como algo a checar, nunca como prova de crime.
- **INV-4 — Sobrenome fora do público:** SE um Vínculo se apoia só em sobrenome igual, ENTÃO o serviço de inteligência deve manter o Indício fora do perfil público.
- **INV-5 — Denúncia com revisão:** SE uma Denúncia não tem aprovação humana, ENTÃO o serviço de visualização deve bloquear a exportação dela.
- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício nem identificação pública do mandato (nome parlamentar, partido e UF), ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-7 — Sem credenciais:** O repositório público não deve conter credenciais.
- **INV-8 — Raw imutável:** O serviço de ingestão nunca deve sobrescrever uma Coleta já gravada.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-12 — Dentro da LGPD:** O programa deve tratar dado pessoal só com base legal prevista na LGPD.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Shared nouns and seams
Três serviços separados, propostos pelo autor:

```mermaid
flowchart LR
  F[Fontes públicas] --> I[Serviço de ingestão]
  I -->|dados brutos + manifesto| N[Serviço de inteligência]
  N -->|entidades + indícios| V[Serviço de visualização]
  V -->|decisões de revisão| N
```

Decisão do autor: cada iniciativa atravessa os três serviços e entrega uma fatia usável. Os serviços são a arquitetura; as iniciativas são domínios.

| Noun | O que é | Estados | Dono (sistema de registro) |
|---|---|---|---|
| **Coleta** | Um arquivo baixado de uma fonte, com URL, data e hash no manifesto | baixada → validada | Ingestão |
| **Político** | Pessoa com mandato ou candidatura, com cargo, esfera, UF e município | candidato, em exercício, ex | Inteligência |
| **Pessoa** | Pessoa física canônica, ligada aos registros de cada fonte | — | Inteligência |
| **Empresa** | CNPJ canônico, com situação, abertura, CNAE e sócios | ativa, inapta, baixada | Inteligência |
| **Vínculo** | Ligação entre registros, com probabilidade de match | proposto → aceito / rejeitado | Inteligência |
| **Regra** | Lógica versionada que gera Indícios, com gravidade fixa | ativa, aposentada | Inteligência |
| **Indício** | Achado de uma Regra sobre um Político, com evidências | gerado → 🟡 publicado → 🔴 confirmado / descartado; revisar de novo | Inteligência |
| **Decisão de revisão** | Confirmação ou descarte por um humano, com motivo | — | Visualização |
| **Denúncia** | Rascunho a partir de Indícios confirmados | rascunho → aprovada → enviada | Visualização |

```mermaid
erDiagram
  POLITICO ||--o{ INDICIO : recebe
  REGRA ||--o{ INDICIO : gera
  INDICIO }o--o{ COLETA : cita
  INDICIO ||--o{ DECISAO_DE_REVISAO : tem
  PESSOA ||--o| POLITICO : "é"
  PESSOA }o--o{ EMPRESA : "sócia de (Vínculo)"
  DENUNCIA }o--|{ INDICIO : usa
```

| Seam | O que cruza | Contrato | Lados |
|---|---|---|---|
| Ingestão → Inteligência | Coletas brutas e manifesto | Schema versionado por fonte em Parquet | Ingestão publica; Inteligência consome |
| Inteligência → Visualização | Políticos, Indícios, evidências, perfis | Tabelas versionadas exportadas para o Postgres | Inteligência publica; Visualização consome |
| Visualização → Inteligência | Decisões de revisão | Export versionado das decisões | Visualização publica; Inteligência consome (identidade estável do Indício) |
| Fontes externas → Ingestão | APIs e dumps oficiais | Formato de cada órgão (fora do nosso controle) | Órgão público; Ingestão |

## Initiative map
Ordem: do mais fácil para o mais difícil (decisão do autor).

### INIT-01: Plataforma de dados e rastreabilidade
Fundação dos três serviços, construída inteira antes das outras iniciativas (decisão do autor: investir mais no core para depois só acrescentar fontes e regras). Inclui ingestão com raw imutável e manifesto, camada analítica DuckDB + dbt, contratos entre serviços, CI e caminho de deploy. Pronto quando uma Coleta nova vira Indício no perfil sem passo manual e o deploy foi ensaiado. Move: todos os OKRs (habilitador). Depende de: nada.
Saved for this initiative:
- Abordagem 2: DuckDB + Parquet + dbt para o pesado, Postgres + Django para o serviço.
- "deveria ser microserviços e não um grande monolito"; "podemos inclusive transformar em 3 repos apartados".
- Pensar desde já onde vai ser o deploy, para o processo ser tranquilo depois.

### INIT-02: Gastos de mandato
CEAP da Câmara e CEAPS do Senado, com as regras herdadas da Rosie. Pronto quando os 594 parlamentares em exercício têm perfil com gastos e Indícios. Move: OKR-1, OKR-3. Depende de: INIT-01, INIT-06.

### INIT-03: Eleitoral (TSE)
Candidatos de todos os cargos, doações, despesas de campanha e bens declarados, de 2018 a 2026. Pronto quando qualquer candidato do período tem perfil eleitoral e a regra de Patrimônio roda. Move: OKR-2. Depende de: INIT-01, INIT-06.

### INIT-04: Empresas e vínculos
Base CNPJ da Receita, quadro societário, CEIS/CNEP e resolução de entidades (Splink). Pronto quando fornecedores e doadores ligam a Empresas e sócios com probabilidade. Move: OKR-1, OKR-3. Depende de: INIT-02, INIT-03.
Saved for this initiative:
- Match só por sobrenome nunca gera indício público; vai só para a fila de revisão.

### INIT-05: Emendas parlamentares
Favorecidos diretos das emendas de cada parlamentar (Portal da Transparência). Pronto quando a regra Doador ↔ beneficiário roda. Move: OKR-1. Depende de: INIT-03, INIT-04.

### INIT-06: Revisão e perfil público
Fila de revisão humana, priorizador, busca e perfil por político (modelo B, depois C). Pronto quando o autor revisa um Indício e o perfil reflete a decisão. Move: OKR-2, OKR-3. Depende de: INIT-01.

### INIT-07: Denúncias
Rascunho de denúncia por LLM local a partir de Indícios confirmados. Pronto quando um rascunho aprovado é exportável para o canal do órgão. Move: OKR-1. Depende de: INIT-06 e Indícios confirmados.

### INIT-08: Esfera estadual
Governadores e deputados estaduais, com as fontes estaduais que existirem. Move: OKR-1, OKR-2. Depende de: INIT-03, INIT-04.

### INIT-09: Esfera municipal
Prefeitos e vereadores, com Querido Diário e extração de diários oficiais. Move: OKR-1, OKR-2. Depende de: INIT-03, INIT-04.

**Onda 1:** INIT-01, INIT-02 e INIT-06, porque a CEAP é a base mais limpa e prova os três serviços de ponta a ponta.

## Rollout and integration strategy
Greenfield, com ondas progressivas:

| Onda | Entrega | Gate para avançar |
|---|---|---|
| 0 — Fundação | INIT-01 completo: os três serviços independentes com a arquitetura final, contratos, CI e caminho de deploy definido; uma Regra da CEAP atravessa os três | Coleta → Indício → revisão → perfil sem passo manual, rodando local e com deploy ensaiado |
| 1 — Mandato federal | INIT-01, INIT-02, INIT-06 (modelo B), local | Todos os parlamentares com perfil; precisão dos 🟡 medida |
| 2 — Eleitoral | INIT-03 | Perfis de candidatos de todos os cargos |
| 3 — Dinheiro e empresas | INIT-04, INIT-05 | Vínculos com probabilidade; regras de empresa rodando |
| 4 — Responsabilização | INIT-07, perfil modelo C | Primeira Denúncia protocolada (OKR-1 Passable) |
| 5 — Estadual | INIT-08 | — |
| 6 — Municipal | INIT-09 | — |

Lançamento público (Alpha fechado → público) entra entre as ondas depois de OQ-2 e OQ-3, não antes.

Gatilhos de rollback:
- IF uma ação judicial ou notificação cita um Indício, THEN o autor despublica os 🟡 daquela Regra até revisar.
- IF a parcela de 🟡 descartados de uma Regra passar do limite (OQ-6), THEN o serviço de inteligência para de publicar 🟡 dessa Regra.

## Deferred decisions and risks
| OQ | Decisão | Dono | Até quando |
|---|---|---|---|
| **OQ-1 — Nome do projeto** | Escolher um nome brasileiro e autêntico. Ideia do autor: "Piracanjuba" (marca registrada de laticínios: risco de conflito de marca). | Autor | Antes da hospedagem pública |

| **OQ-2 — Consulta jurídica** | Revisão com advogado de LGPD, difamação e direito eleitoral | Autor | Antes do lançamento público |
| **OQ-3 — Conversa com órgãos** | Conversa com a Receita Federal (e outros órgãos) sobre riscos de uso dos dados | Autor | Antes do lançamento público |
| **OQ-4 — Hospedagem** | Onde hospedar barato; o caminho de deploy entra na Onda 0 | Autor + arquitetura | Onda 0 |
| **OQ-7 — Repositórios** | Um repositório com serviços independentes ou um repositório por serviço | Arquitetura (Winston) | Início da Onda 0 |
| **OQ-6 — Limite de descarte** | Parcela máxima de 🟡 descartados por Regra antes de pausar a publicação | Autor | Depois da Onda 1, com dados reais. Até lá, sem limite (decisão do autor). |
| **OQ-5 — Data de lançamento** | Quando abrir ao público, em relação à eleição de 2028 | Autor | Fim da Onda 2 |

Riscos:
- **Falso positivo e homônimo:** INV-2, INV-4, revisão humana e contramétrica de precisão.
- **Jurídico (LGPD, difamação, eleitoral):** INV-3, INV-6, OQ-2.
- **Volume da base CNPJ:** DuckDB/Parquet e filtro cedo pelas Empresas presentes nas outras bases.
- **Fonte muda formato:** INV-8, manifesto e testes de contrato na ingestão.
- **Projeto de uma pessoa:** repositório público e documentação para outras pessoas continuarem.
