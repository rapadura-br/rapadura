---
title: "Rapadura — Arquitetura da fundação (INIT-01)"
template: arch-spine
label: "Architecture Spine"
version: 1.0.0
status: final
created: "2026-12-18"
updated: "2026-12-29"
sources:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/program-rapadura/program-rapadura.md
  - _bmad-output/program-rapadura/roadmap.md
  - _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md
---

# Rapadura — Arquitetura da fundação (INIT-01)

## Table of Contents

- [Context and inherited invariants](#context-and-inherited-invariants) — o que já vem decidido
- [Coupling radar](#coupling-radar) — sinais que cruzam épicos
- [Design paradigm and boundaries](#design-paradigm-and-boundaries) — serviços, módulos, dependências
- [Invariants and decisions](#invariants-and-decisions) — AD-13 a AD-24
- [Consistency conventions](#consistency-conventions) — nomes, formatos, logs, config
- [Stack](#stack) — versões fixadas
- [Structural seed and operations](#structural-seed-and-operations) — pastas, deploy, backup, ERD
- [Contract index](#contract-index) — onde mora cada contrato
- [Capability map](#capability-map) — épico → serviço → decisões
- [Explicitly deferred decisions](#explicitly-deferred-decisions)
- [Open questions](#open-questions)

## Context and inherited invariants
Constrói a [iniciativa INIT-01](../initiative-data-platform.md) sob a [arquitetura do programa](../../../arch-enterprise-rapadura/arch-enterprise-rapadura.md). Gate da Onda 0 ([roadmap](../../../roadmap.md)): Coleta → Indício → revisão → perfil sem passo manual, rodando local e com deploy ensaiado. OKR-1 a OKR-3 são movidos só indiretamente (habilitador). Invariantes que mais pesam aqui: raw imutável (INV-8), fonte obrigatória (INV-1), rótulo não verificado (INV-2), dado pessoal só como evidência (INV-6), sem credenciais (INV-7), serviços independentes (INV-10), contratos entre serviços (INV-11), código em inglês (INV-13).

| AD herdado | Handle | Efeito aqui |
|---|---|---|
| AD-1 | Um repositório, serviços independentes | Layout de pastas e CI por pasta (AD-13) |
| AD-2 | Troca por pacotes de arquivos | Protocolo de pacote (AD-15) |
| AD-3 | Versionamento de contrato | `v<major>` no pacote e no `package` proto (AD-14) |
| AD-4 | Identidade estável do Indício | Fórmula exata do id (AD-19) |
| AD-5 | Portável entre nuvens | Só OCI, S3 e Postgres (AD-23) |
| AD-6 | Uma VM com Docker | Agendamento e compose (AD-18, AD-23) |
| AD-8 | Deploy por serviço | Imagem por serviço (AD-23) |
| AD-9 | Superfície pública só no web | Rede do compose (AD-23) |
| AD-10 | Web em React Router v8 sobre Vite | Internos do web (AD-21) |
| AD-11 | Contratos em Protobuf | Geração de tipos e ponte com Parquet (AD-14) |
| AD-12 | Trilhos de segurança do web | Login, CSP, rate limit (AD-22) |

## Coupling radar
| Sinal (notas salvas no INIT-01 e INIT-04) | Cruza | Tratamento |
|---|---|---|
| "deveria ser microserviços e não um grande monolito" | E01–E04 | Três serviços e um único ponto de código compartilhado: `contracts/` (AD-13) |
| "pensar desde já onde vai ser o deploy" | E01, E04 | Compose único com override por ambiente desde o E01 (AD-23) |
| Protocolo de pacote (`run_id`, manifesto, `_LATEST`) | E01, E02, E03 | Uma biblioteca de protocolo por linguagem dentro de `contracts/` (AD-15) |
| Leitura das decisões de revisão | E02, E03 | Snapshot completo lido como fonte dbt (AD-20) |
| Sobrenome nunca gera Indício público (INV-4) | INIT-04 | Campo `match_basis` já existe no contrato de Indício desde a Onda 0 [ASSUMPTION: o campo nasce agora para evitar quebra de contrato no INIT-04] |

## Design paradigm and boundaries
Camadas de dados (nomenclatura do autor): **raw → trusted → refined**.

| Camada | Onde mora | Dono |
|---|---|---|
| **raw** | Bucket `rapadura-raw`, arquivo original imutável (AD-16) | ingestion |
| **trusted** | Pacote `collections_ceap` e os modelos dbt `trusted/` | ingestion, intelligence |
| **refined** | Modelos dbt `refined/` e o pacote `publication` | intelligence |

Paradigma: **pipeline em lote orientado a pacotes**. Cada serviço é um programa independente que lê o `_LATEST` de pacotes de entrada e grava um pacote novo. Só o web tem processo contínuo. Dentro de cada serviço, núcleo funcional e bordas finas: leitura/escrita de pacote e I/O ficam nas bordas, regras e transformações no meio.

| Serviço | Módulos (Onda 0) | Dono de | Lê | Grava |
|---|---|---|---|---|
| `ingestion` (Python) | `sources/ceap`, `raw_store`, `packaging`, `cli` | Coleta | Site da Câmara | `rapadura-raw`, `ingestion/collections_ceap/v1` |
| `intelligence` (Python + dbt) | `dbt/` (staging, intermediate, marts, rules), `publish`, `cli` | Político, Regra, Indício | `collections_ceap/v1`, `review_decisions/v1` | `intelligence/publication/v1` |
| `web` (TypeScript) | `app/routes` (public, review), `app/server` (db, auth, loader), `scripts/` | Decisão de revisão, revisores | `publication/v1` e o próprio Postgres | `web/review_decisions/v1` |
| `contracts` | `proto/`, `gen/python`, `gen/ts`, `python/` e `ts/` (protocolo de pacote) | Schemas e protocolo | — | — |

Identidade: só o web autentica, e só revisores (AD-22). Auditoria: cada Decisão de revisão guarda revisor, data, motivo e a versão da Regra decidida. Telemetria para OKR-2 fica para OQ-8; a Onda 0 só registra logs com `run_id`.

```mermaid
flowchart LR
  subgraph contracts[contracts/]
    P[proto + gen] --- L[protocolo de pacote py/ts]
  end
  ING[services/ingestion] --> contracts
  INT[services/intelligence] --> contracts
  WEB[services/web] --> contracts
  ING -. pacote collections .-> INT
  INT -. pacote publication .-> WEB
  WEB -. pacote review_decisions .-> INT
```

## Invariants and decisions
### AD-13 — Layout do repositório e ferramentas de tarefa
- **Binds:** all
- **Prevents:** cada serviço inventar seu próprio jeito de rodar, testar e importar código do outro.
- **Rule:** The repository uses the layout in Structural seed. Each Python service has its own `pyproject.toml` and `uv.lock`. The web is a pnpm workspace package.
- **Rule:** A root `justfile` exposes `dev`, `test`, `lint`, `gen`, and `run-pipeline`. Each service exposes the same verbs inside its folder.
- **Rule:** A service imports code from another folder only through `contracts/`.

### AD-14 — Contratos proto, geração de tipos e ponte com Parquet
- **Binds:** E01, E02, E03
- **Prevents:** schema do Parquet divergir do proto; tipos gerados de jeitos diferentes por cada builder.
- **Rule:** Each dataset lives at `contracts/proto/rapadura/<dataset>/v<major>/`, with proto package `rapadura.<dataset>.v<major>`. `buf lint` uses the STANDARD rules.
- **Rule:** Generated artifacts are build outputs. Git ignores `contracts/gen/`. `just gen` creates them in dev; CI and each Dockerfile create them in a `bufbuild/buf` build stage.
- **Rule:** `buf build` writes the descriptor set `contracts/gen/rapadura.binpb`. Python code reads message definitions only from that descriptor set; Python uses no generated classes.
- **Rule:** `buf generate` writes TypeScript code (protobuf-es, local plugin from the pnpm workspace) to `contracts/gen/ts`.
- **Rule:** Each row message maps to an Arrow schema through one function in the contracts library. Producers write Parquet only with that schema.
- **Rule:** The type map is fixed: `string`→utf8, `int64`→int64, `int32`→int32, `bool`→bool, `double`→float64, enum→utf8 holding the value name, `repeated`→list, nested message→struct. Contracts use no `Timestamp`, `Any`, `map`, or `oneof`.
- **Rule:** A proto3 `optional` scalar maps to a nullable Arrow column; every other field maps to a non-nullable column (E01 AD-29).
- **Rule:** Package readers accept a new nullable field inside a nested struct, as they accept a new nullable column (E03 AD-36).
- **Why:** os Parquet nunca carregam Protobuf em execução (AD-11); o mapa fixo é a ponte única. Gerar no build é escolha do autor; o descriptor set evita gerador Python e mantém o build simples.

### AD-15 — Protocolo de pacote
- **Binds:** E01, E02, E03
- **Prevents:** leitor pegar pacote pela metade; dois produtores gravando formatos de `run_id` ou manifesto diferentes.
- **Rule:** `RAPADURA_STORAGE_URI` sets the storage root (`file://…` in dev, `s3://…` in prod). Code never builds paths outside the contracts package library.
- **Rule:** A run id is the UTC start time plus 4 random hex characters, for example `20261218T030000Z-a1b2`.
- **Rule:** A producer writes all Parquet files first, then `_manifest.json`, then `_LATEST`. `_LATEST` holds only the run id.
- **Rule:** `_manifest.json` is the proto3 JSON form of `rapadura.package.v1.Manifest`: run id, producer, dataset, schema version, start and end time, row count per file, SHA-256 per file, and the run id plus manifest hash of each input.
- **Rule:** A reader resolves `_LATEST`, then reads only files listed in that manifest. A reader ignores run folders without a manifest.
- **Rule:** Producers keep every run. Retention is decided later (Explicitly deferred decisions).

### AD-16 — Raw endereçado por conteúdo
- **Binds:** E01
- **Prevents:** sobrescrever uma Coleta (INV-8).
- **Rule:** The ingestion service stores each original file at `rapadura-raw/<source>/<sha256>.<ext>`. The ingestion service writes a raw file only when the key does not exist.
- **Rule:** On S3-compatible storage, the raw write uses a conditional put (`If-None-Match: *`).
- **Rule:** The `collections_ceap` package lists the raw keys and source URLs it came from.

### AD-17 — Contrato de Indício com evidência e base do match
- **Binds:** E02, E03, INIT-04
- **Prevents:** Indício sem fonte (INV-1); quebra de contrato quando o INIT-04 trouxer Vínculos.
- **Rule:** Each Indício row carries rule id, rule version, severity, politician id, evidence list, and `match_basis`.
- **Rule:** Each evidence item carries the source dataset, the raw key, and the source record key.
- **Rule:** `match_basis` takes the values `DIRECT_ID` or `SURNAME_ONLY`. IF `match_basis` is `SURNAME_ONLY`, THEN the intelligence service excludes the Indício from the publication package (INV-4).

### AD-18 — Jobs independentes, idempotentes e agendados
- **Binds:** E01, E02, E03, E04
- **Prevents:** orquestrador central acoplando serviços (INV-10); rodada repetida gerando trabalho ou pacote duplicado.
- **Rule:** Each job compares the input run ids in its last manifest with the current `_LATEST` of each input. IF no input changed, THEN the job exits with code 0 and writes no package.
- **Rule:** In production, systemd timers on the VM start each job with `docker compose run --rm <job>`. Ingestion runs daily, intelligence hourly, and the web loader every 15 minutes. The decision export runs after the web loader, in the same timer (E03 AD-38).
- **Rule:** In dev, `just run-pipeline` runs ingestion, intelligence, and the web loader in sequence.
- **Why:** cada job decide sozinho pelo `_LATEST`; nada precisa saber da ordem dos outros.

### AD-19 — Fórmula do id do Indício
- **Binds:** E02, E03
- **Prevents:** dois cálculos diferentes do id estável (AD-4) e decisões de revisão perdidas.
- **Rule:** The Indício id is the lowercase hex SHA-256 of `rule_id|politician_id|k1,k2,…`, where `k1..kn` are the identity keys of the finding sorted in byte order.
- **Rule:** Each rule outputs the identity keys: one or more distinct evidence record keys that name the finding. New evidence of the same finding keeps them, so the id and the Decisão de revisão stay (INIT-04, 2026-12-29). In `ceap_invalid_supplier_document` the only evidence is the only key, so no id changed.
- **Rule:** The intelligence service computes the id in one dbt macro. No other code computes the id.

### AD-20 — Inteligência em camadas dbt e leitura das decisões
- **Binds:** E02, E03
- **Prevents:** Regras espalhadas fora do dbt; decisões de revisão lidas de jeitos diferentes.
- **Rule:** The dbt project uses the folders `trusted/staging` (`stg_<source>__<entity>`), `trusted/intermediate` (`int_<topic>`), `rules` (`rule_<rule_id>`), and `refined` (`politicians`, `indicios`).
- **Rule:** Each rule model declares `rule_id`, `version`, and `severity` in its dbt `meta`. A rule model outputs one row per candidate Indício.
- **Rule:** The dbt variable `rules` lists the published rules, and `indicios` is their union. IF the list and the models in `rules` differ, THEN the build fails (INIT-04, 2026-12-29).
- **Rule:** The intelligence service rebuilds all models from the input packages on each run. The DuckDB file is a scratch file, not a store.
- **Rule:** The intelligence service reads the `review_decisions` snapshot as a dbt source. IF a decision's rule version is lower than the current rule version, THEN the Indício gets `needs_rereview = true` in the publication.

### AD-21 — Internos do web
- **Binds:** E03
- **Prevents:** carga parcial visível no site; acesso ao banco espalhado pelas rotas.
- **Rule:** The web service accesses Postgres only through Drizzle ORM in `app/server/db`. Drizzle Kit generates and applies migrations.
- **Rule:** The web loader reads Parquet with DuckDB for Node. The web loader writes one publication run in one transaction, then switches `current_publication_run` to that run.
- **Rule:** The web service shows a Decisão de revisão from its own Postgres as soon as the reviewer saves it.
- **Rule:** The web service exports the full `review_decisions` snapshot as a package after each saved decision batch, at most every 15 minutes.
- **Why:** o web é o sistema de registro das decisões; o perfil não precisa esperar a inteligência para refletir a decisão do revisor.

### AD-22 — Login de revisor e proteção do site público
- **Binds:** E03, E04
- **Prevents:** conta de revisor criada pela internet; login sem segundo fator (AD-12).
- **Rule:** The web service uses Better Auth with email and password plus the two-factor TOTP plugin. The web service rejects a reviewer session until TOTP enrollment is verified.
- **Rule:** The web service exposes no sign-up route. A CLI command `create-reviewer` creates reviewer accounts on the server.
- **Rule:** The web service rate-limits login and search requests per IP with the Better Auth limiter and one route middleware.
- **Rule:** The web service sends a Content Security Policy with nonces on every response.

### AD-23 — Imagens, compose e redes
- **Binds:** E01, E04
- **Prevents:** deploy de um serviço exigir outro (INV-10); jobs ou Postgres expostos à internet (AD-9).
- **Rule:** Each service builds one image `ghcr.io/rapadura-br/<service>:<git-sha>`. Python images use `python:3.15-slim` with uv; the intelligence image uses `python:3.14-slim` until dbt supports Python 3.15. The web image uses `node:26-slim`.
- **Rule:** `infra/compose.yaml` defines all services. `infra/compose.dev.yaml` and `infra/compose.prod.yaml` override per environment.
- **Rule:** Only the web container joins the public network, behind Caddy for TLS. Postgres and jobs stay on an internal network.
- **Rule:** A nightly job copies a `pg_dump` of the web database to object storage, unless OQ-4 picks a managed Postgres with its own backups.

### AD-24 — Verificação antes do merge
- **Binds:** all
- **Prevents:** um serviço quebrar contrato ou segurança sem o CI acusar.
- **Rule:** CI runs, per changed folder: lint, type check, unit tests, contract tests, and the image build.
- **Rule:** CI runs gitleaks on every pull request and every push to `main`, and OSV-Scanner on every lockfile. CI fails on any high or critical finding (AD-12).
- **Rule:** The test suite includes one end-to-end run: a CEAP fixture goes through the three services and a Playwright test sees the Indício on the profile.
- **Why:** o detalhe da estratégia de testes vem do Murat; esta regra fixa só o mínimo que os quatro épicos compartilham.

## Consistency conventions
| Concern | Convention |
|---|---|
| Camadas de dados | `raw`, `trusted`, `refined` em pastas, nomes de modelo e documentação |
| Nome do projeto no código | `rapadura` (pacotes Python `rapadura_<service>`, pacote JS `@rapadura/<name>`) |
| Datasets | snake_case, com fonte quando houver: `collections_ceap`, `publication`, `review_decisions` |
| Arquivos Parquet | Um por mensagem de linha, snake_case plural: `politicians.parquet`, `indicios.parquet` |
| Regras | `rule_id` em snake_case com prefixo da fonte (`ceap_<nome>`); versão inteira começando em 1 |
| Ids | Político: id da fonte com prefixo (`camara:<id>`); Indício: AD-19; Coleta: SHA-256 do arquivo |
| Dinheiro | `int64` em centavos (AD-11) |
| Datas | `YYYY-MM-DD`; instantes em UTC ISO 8601 com `Z` |
| Logs | JSON por linha: `ts`, `level`, `service`, `run_id`, `event`, campos extras. Python com structlog, Node com pino |
| Config | Variáveis `RAPADURA_*`, validadas na partida (pydantic-settings e zod). `.env.example` versionado, `.env` nunca |
| Código de saída dos jobs | 0 sucesso ou nada a fazer; 1 falha; nenhum pacote parcial fica com `_LATEST` |
| Texto ao público | pt-BR; Indício sempre como "algo a checar" (INV-3) |
| Idioma do código | Inglês em código, commits e identificadores (INV-13) |

## Stack
Versões conferidas na web em 2026-12-18 e atualizadas no mesmo dia para as estáveis mais novas (decisão do autor, registrada no [E01](../tickets/epic-ceap-collection-package/epic-ceap-collection-package.md)). O patch exato fica no lockfile.

| Name | Version |
|---|---|
| Python | 3.15 (o `intelligence` fica no 3.14 até o dbt suportar o 3.15) |
| uv | lockfile por serviço |
| DuckDB (Python e Node) | 2.0 LTS |
| dbt-duckdb | 1.12 |
| Node.js | 26 LTS |
| pnpm | 12 |
| React Router (modo framework) | 8 |
| Vite | 7 ou maior |
| Tailwind CSS | 4.3 |
| Drizzle ORM | 0.45 (estável; 1.0 ainda em RC) |
| Better Auth | 1.x estável, com plugin de 2FA |
| PostgreSQL | 19 |
| buf CLI | 1.76 |
| protobuf-es | 2 |
| Caddy | 2 |
| Formato de pacote | Parquet + `_manifest.json` |

Ferramentas sem versão fixada aqui (ficam no lockfile): pytest, Ruff, mypy, structlog, pydantic-settings, Vitest, Playwright, Biome, pino, zod, gitleaks, OSV-Scanner, Renovate.

## Structural seed and operations
```
rapadura/
├── justfile
├── .env.example
├── contracts/
│   ├── buf.yaml  buf.gen.yaml
│   ├── proto/rapadura/{package,collections_ceap,publication,review_decisions}/v1/*.proto
│   ├── gen/                           # gerado no build, fora do git (AD-14)
│   ├── python/rapadura_contracts/     # protocolo de pacote + proto→Arrow (AD-14, AD-15)
│   └── ts/                            # protocolo de pacote para o web
├── services/
│   ├── ingestion/     pyproject.toml uv.lock Dockerfile src/rapadura_ingestion/ tests/
│   ├── intelligence/  pyproject.toml uv.lock Dockerfile src/rapadura_intelligence/ dbt/ tests/
│   └── web/           package.json Dockerfile app/{routes,server} scripts/ drizzle/ tests/
├── infra/
│   ├── compose.yaml  compose.dev.yaml  compose.prod.yaml
│   ├── caddy/Caddyfile
│   └── systemd/*.service *.timer
├── fixtures/ceap/                     # amostra pequena para testes e e2e
├── .data/                             # storage local em dev (ignorado pelo git)
└── .github/workflows/{contracts,ingestion,intelligence,web}.yml
```

| Aspecto | Decisão |
|---|---|
| Ambientes | `dev` (máquina do autor, `.data/` local, Postgres em contêiner) e `prod` (VM). Sem staging: o ensaio de deploy usa a própria VM antes do lançamento |
| Provedor | OQ-4, no gate da Onda 0 |
| Envelope | Uma VM pequena; CEAP inteira cabe em poucos GB; sem SLO formal antes do lançamento público |
| Custo | Até US$ 20/mês no total (arquitetura do programa); sem dependência paga ou com cobrança por uso fora o armazenamento |
| Backups | `pg_dump` noturno para o armazenamento; pacotes já são imutáveis e versionados |
| Verificação antes do deploy | AD-24 verde e o e2e com a fixture da CEAP |

```mermaid
erDiagram
  COLETA ||--o{ EVIDENCIA : "origina"
  POLITICO ||--o{ INDICIO : recebe
  REGRA ||--o{ INDICIO : gera
  INDICIO ||--|{ EVIDENCIA : cita
  INDICIO ||--o{ DECISAO_DE_REVISAO : tem
  REVISOR ||--o{ DECISAO_DE_REVISAO : registra
```

## Contract index
| Contract | Status | Owning epic | Canonical path |
|---|---|---|---|
| `rapadura.package.v1.Manifest` | campos fechados ([E01 arch-epic](../tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md)) | E01 | `contracts/proto/rapadura/package/v1/manifest.proto` |
| `rapadura.collections_ceap.v1` | campos fechados ([E01 arch-epic](../tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md)) | E01 | `contracts/proto/rapadura/collections_ceap/v1/` |
| `rapadura.publication.v1` | mínimo publicado. Campos de exibição no [E03 arch-epic](../tickets/epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile.md) | E02 | `contracts/proto/rapadura/publication/v1/` |
| `rapadura.review_decisions.v1` | campos fechados | E03 | `contracts/proto/rapadura/review_decisions/v1/` |
| Tabelas do Postgres do web | definidas no [E03 arch-epic](../tickets/epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile.md) | E03 | `services/web/drizzle/` |

Os campos de cada contrato ficam com o épico dono (Explicitly deferred decisions).

## Capability map
| Épico | Onde mora | Decisões que o regem |
|---|---|---|
| E01 — Uma Coleta da CEAP vira pacote | `contracts/`, `services/ingestion`, CI | AD-13, AD-14, AD-15, AD-16, AD-23, AD-24 |
| E02 — Um Indício da CEAP é publicado | `services/intelligence` | AD-14, AD-15, AD-17, AD-18, AD-19, AD-20 |
| E03 — O revisor decide e o perfil mostra | `services/web` | AD-17, AD-20, AD-21, AD-22 |
| E04 — Roda sozinho e o deploy foi ensaiado | `infra/`, CI | AD-18, AD-22, AD-23, AD-24 |

## Explicitly deferred decisions
| Decisão | Dono | Quando revisitar |
|---|---|---|
| Campos de `publication` e de `review_decisions` | E02, E03 | Ao refinar cada épico |
| Tabelas e colunas do Postgres | E03 | Ao refinar o E03 |
| Retenção de runs antigos nos buckets | E04 | Quando o armazenamento passar de 5 GB |
| Cache persistente do DuckDB entre rodadas | INIT-02 ou INIT-04 | Quando a rodada completa passar de 30 minutos |
| Busca por nome (Postgres FTS com `unaccent` ou outra) | INIT-06 | Refinamento do INIT-06 |
| DuckLake (catálogo em Postgres, dados em Parquet) no lugar do protocolo de pacote | Winston | Quando precisarmos de histórico incremental ou volta no tempo, provável no INIT-03 ou INIT-04 |
| Postgres do web em contêiner na VM ou gerenciado (por exemplo AWS RDS) | Autor com Winston, em OQ-4 | Gate da Onda 0; o autor prefere banco gerenciado a Postgres na VM |
| Componentes de UI e identidade visual | Sally, antes da Onda 1 | `ux-system` do web |
| Layout do job de LLM | INIT-07 | Onda 4 |
| Estratégia de testes detalhada | Murat | Antes da primeira história |

## Open questions
- **OQ-4 — Provedor de produção:** herdada; precisa estar decidida no gate da Onda 0 (E04). Dono: autor com Winston.

Resolvidas em 2026-12-18 (decisão do autor):
- **OQ-9 — Regra da Onda 0:** `ceap_invalid_supplier_document`, fornecedor com CNPJ ou CPF inválido. Determinística e sem outra base. Detalhe no refinamento do E02.
- **OQ-10 — Momento da decisão no perfil:** na hora, pela camada de dados do web (AD-21). O "pronto" do E03 precisa ser ajustado pela Sofia no refinamento.
