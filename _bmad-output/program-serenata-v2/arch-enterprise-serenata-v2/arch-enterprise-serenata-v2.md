---
title: "Serenata v2 — Arquitetura do programa"
template: arch-enterprise
label: "Enterprise Architecture Spine"
version: 1.0.0
status: final
created: "2026-12-14"
updated: "2026-12-15"
sources:
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
  - docs/superpowers/specs/2026-12-14-serenata-v2-design.md
---

# Serenata v2 — Arquitetura do programa

## Table of Contents

- [Context and program bounds](#context-and-program-bounds)
- [Domain ownership and sovereignty](#domain-ownership-and-sovereignty)
- [Cross-domain contracts and topology](#cross-domain-contracts-and-topology)
- [Shared platform and telemetry](#shared-platform-and-telemetry)
- [Invariants and decisions](#invariants-and-decisions)
- [Stack](#stack)
- [Explicitly deferred decisions](#explicitly-deferred-decisions)
- [Open questions](#open-questions)

## Context and program bounds
Builds on the [Program PRD](../prd-program-serenata-v2/prd-program-serenata-v2.md) and the [design](../../../docs/superpowers/specs/2026-12-14-serenata-v2-design.md).

| Aspecto | Realidade |
|---|---|
| Tipo | Greenfield. Nenhum sistema legado. |
| Equipe | Uma pessoa, projeto pessoal. |
| Orçamento | Até US$ 20/mês no curto prazo, aproveitando free tiers (AWS, GCP, Magalu Cloud) quando couber. Só open source (INV-9). |
| Carga | Batch pesado (base CNPJ com dezenas de GB) e leitura pública leve, com pico em eleição (OKR-2). |
| Conformidade | Dentro da LGPD (INV-12), dado pessoal só como evidência (INV-6), sem credenciais no repositório público (INV-7). |
| Forma | Três serviços independentes (INV-10) que só trocam dados por contrato versionado (INV-11). |
| Código | Inglês (INV-13). |

## Domain ownership and sovereignty
Cada serviço é dono do seu armazenamento. Nenhum serviço lê o banco de outro (INV-10).

| Serviço | Sistema de registro de | Armazenamento próprio | Iniciativas que o estendem |
|---|---|---|---|
| **ingestion** | Coleta | Bucket `raw/` (arquivos originais, imutáveis) e `ingestion/` (pacotes publicados) | INIT-01, e cada INIT de fonte (02, 03, 04, 05, 08, 09) acrescenta um coletor |
| **intelligence** | Pessoa, Empresa, Político, Vínculo, Regra, Indício, rascunho de Denúncia | DuckDB + Parquet locais ao job; publica em `intelligence/` | INIT-01, e cada INIT acrescenta modelos dbt e Regras |
| **web** (visualização) | Decisão de revisão, Denúncia aprovada, contas de revisor | Postgres próprio; publica em `web/` | INIT-01, INIT-06, INIT-07 |

Soberania dos dados:
- Buckets privados. O público só vê o que o **web** renderiza (INV-6, INV-12).
- O repositório público não guarda dado nenhum, só código e contratos (INV-7).
- Residência fora do Brasil é aceita (decisão do autor). A região de São Paulo da AWS fica como opção. AD-5 mantém a porta aberta para um provedor brasileiro.

## Cross-domain contracts and topology
Os serviços conversam por **pacotes de arquivos versionados** num armazenamento compatível com S3 (decisão do autor). Em desenvolvimento, uma pasta local; em produção, qualquer S3.

```mermaid
flowchart LR
  F[Fontes públicas] --> ING[ingestion]
  ING -->|ingestion/collections v1| INT[intelligence]
  INT -->|intelligence/publication v1| WEB[web]
  WEB -->|web/review-decisions v1| INT
  WEB --> P[Público e revisor]
```

| Contrato | Produtor → consumidor | O que carrega | Cadência |
|---|---|---|---|
| **collections** | ingestion → intelligence | Uma Coleta por fonte: arquivo original + Parquet com o schema da fonte, sem regra de negócio | Por agenda de cada fonte |
| **publication** | intelligence → web | Políticos, Indícios com evidências, dados de perfil, rascunhos de Denúncia | A cada rodada da inteligência |
| **review-decisions** | web → intelligence | Decisões de revisão por id de Indício | A cada rodada da inteligência (snapshot completo) |

Formato de todo pacote:
- Caminho: `s3://<bucket>/<producer>/<dataset>/v<major>/<run_id>/`.
- Dentro: arquivos `*.parquet` e um `_manifest.json` com `run_id`, `produced_at`, `schema_version`, contagem de linhas e hashes das entradas.
- Um arquivo `_LATEST` por `v<major>` aponta para o último `run_id` completo. O produtor grava `_LATEST` por último.
- Em desenvolvimento, o mesmo caminho aponta para uma pasta local (`file://`), sem emulador S3. Em produção, para um bucket S3 ou compatível (R2). O código só troca a URI base.
- Schemas definidos uma vez em `contracts/` como arquivos proto3, versionados por semver. Cada linguagem gera seus tipos a partir deles (AD-11).

## Shared platform and telemetry
| Trilho | Decisão |
|---|---|
| **CI/CD** | GitHub Actions. Um workflow por serviço, disparado só pela pasta dele e por `contracts/`. Cada workflow testa, constrói a imagem e faz o deploy do próprio serviço. |
| **Segredos** | `.env` fora do git; segredos no cofre do CI. Scanner de segredos em todo push (INV-7). |
| **Identidade** | Perfil público só leitura, sem conta. Login apenas para revisores, dentro do **web**. |
| **Observabilidade** | Logs estruturados em JSON por serviço, com o `run_id` do pacote como id de correlação. O `_manifest.json` de cada rodada é o registro de execução. Sem stack de observabilidade dedicada no começo. |
| **Medição de acesso (OKR-2)** | Nenhuma no começo (decisão do autor). Revisitar antes do lançamento público (OQ-8). |
| **IA generativa** | Só modelos open-weight via Ollama, rodando no computador do autor no começo. Nenhum dado vai para provedor terceiro (INV-9, INV-12). Sem gasto com API. |

## Invariants and decisions
### AD-1 — Um repositório, serviços independentes
- **Binds:** all
- **Prevents:** contratos fora de sincronia entre repositórios; acoplamento escondido num código compartilhado.
- **Rule:** One repository holds `services/ingestion`, `services/intelligence`, `services/web`, `contracts/` and `infra/`. Each service has its own dependencies, image, CI path filter and deploy. Services import only `contracts/` from each other.
- **Why:** uma pessoa mantém; uma mudança de contrato vai num commit. Resolve OQ-7. [ADOPTED]

### AD-2 — Troca de dados por pacotes de arquivos
- **Binds:** all
- **Prevents:** banco compartilhado, chamadas síncronas entre serviços, tráfego de dezenas de GB por HTTP.
- **Rule:** Services exchange data only through versioned packages in S3-compatible storage. No service calls another service's API or database.
- **Why:** carga em lote, custo quase zero, cumpre INV-10 e INV-11. [ADOPTED]

### AD-3 — Versionamento de contrato
- **Binds:** all
- **Prevents:** um produtor quebrar um consumidor sem aviso.
- **Rule:** A breaking schema change creates a new `v<major>` path. The producer writes both majors until every consumer migrates. Consumers read only `_LATEST` of a pinned major.

### AD-4 — Identidade estável do Indício
- **Binds:** INIT-02 a INIT-09, INIT-06
- **Prevents:** decisões de revisão perdidas ao reprocessar.
- **Rule:** The intelligence service derives each Indício id from a hash of rule id, Político id and sorted evidence keys. Rule version is an attribute, not part of the id.
- **Why:** do design: mesma evidência mantém a decisão; nova versão da Regra marca "revisar de novo".

### AD-5 — Portável entre nuvens
- **Binds:** all
- **Prevents:** ficar preso a um provedor e perder a chance de usar free tiers.
- **Rule:** Production uses only OCI containers, the S3 API and PostgreSQL. No proprietary managed service sits in a required path.
- **Why:** o autor quer combinar free tiers de AWS, GCP e Magalu Cloud dentro de US$ 20/mês.

### AD-6 — Topologia de produção
- **Binds:** all
- **Prevents:** infraestrutura cara ou complexa para a carga real.
- **Rule:** Production starts on one small VM with Docker. ingestion and intelligence run as scheduled jobs. web runs as a long-lived container. Packages live in S3-compatible object storage.
- **Why:** escolha do autor (VPS com Docker). Provedor exato: OQ-4, decidido na Onda 0. [ADOPTED]

### AD-7 — IA generativa como job local substituível
- **Binds:** INIT-07, INIT-09
- **Prevents:** custo de GPU em produção; dado pessoal enviado a API de terceiro.
- **Rule:** LLM tasks run as a separate job that reads and publishes packages like any other producer. The job runs on the author's machine first.
- **Why:** decisão do autor: começar assim e evoluir depois. Mudar onde o job roda não muda nenhum contrato.

### AD-8 — Deploy por serviço
- **Binds:** all
- **Prevents:** um deploy derrubar ou exigir outro serviço (INV-10).
- **Rule:** Each service ships as its own container image with its own version tag. A deploy replaces one service only.

### AD-9 — Superfície pública só no web
- **Binds:** all
- **Prevents:** dado pessoal ou bruto exposto fora do perfil (INV-6, INV-12).
- **Rule:** Only the web service serves public traffic. Buckets and the intelligence service stay private.

### AD-10 — Web em TypeScript com React Router v8 sobre Vite
- **Binds:** INIT-01, INIT-06, INIT-07
- **Prevents:** perfil público invisível para buscadores e prévias de link; tipos do web divergindo dos contratos.
- **Rule:** The web service uses TypeScript on Node.js with React Router v8 in framework mode on Vite. Route loaders render each public page on the server.
- **Rule:** The web service generates its contract types from the `.proto` files in `contracts/`.
- **Why:** o autor prefere Node/React e já conhece o Vite. O React Router v8 foi escolhido sobre o TanStack Start pela maturidade. Ingestão e inteligência continuam em Python pelas bibliotecas de dados.

### AD-11 — Contratos em Protobuf
- **Binds:** all
- **Prevents:** tipos divergentes entre Python e TypeScript; quebra de contrato que passa despercebida (AD-3).
- **Rule:** Each contract lives in `contracts/` as a proto3 file. Each service generates its types from that file.
- **Rule:** CI runs `buf breaking` on `contracts/`. A breaking change fails CI unless the change opens a new `v<major>`.
- **Rule:** Each producer runs a contract test that checks each Parquet file against its proto message.
- **Rule:** Money fields are `int64` in centavos. Date fields are `string` in ISO 8601 (`YYYY-MM-DD`).
- **Why:** uma fonte para todas as linguagens e checagem de quebra automática. Custo aceito: o Parquet não usa Protobuf em tempo de execução, então o teste de contrato faz a ponte.

### AD-12 — Trilhos de segurança do web
- **Binds:** INIT-01, INIT-06, INIT-07
- **Prevents:** falha conhecida do framework ou de dependência exposta por semanas no site público (INV-6, INV-12).
- **Rule:** An automated tool (Renovate or Dependabot) opens dependency update pull requests. The author applies security fixes within 7 days.
- **Rule:** CI scans dependencies. CI fails on any high or critical vulnerability.
- **Rule:** The web service sends a restrictive Content Security Policy on every response.
- **Rule:** Reviewer login requires a second factor.
- **Rule:** The web service rate-limits search and login requests per IP.
- **Why:** React Router e TanStack Start tiveram falhas graves em 2026. A proteção vem do desenho e da atualização rápida, não da escolha do framework.

```mermaid
flowchart TB
  contracts[contracts/] 
  ING[services/ingestion] --> contracts
  INT[services/intelligence] --> contracts
  WEB[services/web] --> contracts
```

## Stack
Só o que é compartilhado entre serviços. Versões verificadas na web em 2026-12-14; o patch exato fica no lockfile.

| Name | Version |
|---|---|
| Python (ingestion, intelligence) | 3.14 |
| uv | lockfile por serviço Python |
| PostgreSQL (só web) | 18 |
| React Router (só web, modo framework) | 8 |
| Vite (só web) | 7 ou maior (base do React Router v8) |
| DuckDB (só intelligence) | 2.0 LTS |
| Splink (só intelligence) | 5.0 |
| dbt-duckdb (só intelligence) | 1.9 |
| Formato de pacote | Parquet + `_manifest.json` |
| Contratos | Protobuf (proto3) + buf; versão do buf fixada no INIT-01 |

## Explicitly deferred decisions
| Decisão | Dono | Quando revisitar |
|---|---|---|
| Layout interno de cada serviço, modelos dbt, tabelas do Postgres | INIT-01 (`arch-spine`) | Início da Onda 0 |
| Agendador dos jobs (cron, timers do systemd ou outro) | INIT-01 | Início da Onda 0 |
| Versão do Node.js LTS (22 ou maior), gerenciador de pacotes e biblioteca de estilo do web | INIT-01 (`arch-spine`) | Início da Onda 0 |
| Campos de cada contrato | Iniciativa que produz o dataset (`arch-epic`) | Quando o dataset nascer |
| Modelo de match do Splink e limiares | INIT-04 | Onda 3 |
| Formato e canal de envio da Denúncia | INIT-07 | Onda 4 |
| Extração de diários oficiais | INIT-09 | Onda 6 |

## Open questions
- **OQ-4 — Provedor de produção:** qual combinação de free tiers (AWS, GCP, Magalu Cloud) e VM cabe em US$ 20/mês, e qual armazenamento S3 (AWS S3 ou Cloudflare R2, que tem saída grátis). Até lá, tudo roda local. Dono: autor com o Winston. Precisa: antes do primeiro deploy.
- **OQ-8 — Medição de acesso:** qual ferramenta open source e sem rastreio usar para OKR-2. Dono: autor. Precisa: antes do lançamento público.
