---
title: "E03 — O revisor decide e o perfil mostra: desenho técnico"
template: arch-epic
label: "Epic Technical Design"
version: 1.1.0
status: final
created: "2026-12-24"
updated: "2026-12-24"
sources:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
---

# E03 — O revisor decide e o perfil mostra: desenho técnico

## Table of Contents

- [Context and inherited spine](#context-and-inherited-spine) — o que já vem decidido
- [Codebase grounding](#codebase-grounding) — o que o código e a CEAP mostram hoje
- [Story seam contracts](#story-seam-contracts) — rotas, campos novos e comandos
- [Data schema and migrations](#data-schema-and-migrations) — tabelas do Postgres
- [Component and state flows](#component-and-state-flows) — estados, falhas, ameaças e defesas
- [Invariants and decisions](#invariants-and-decisions) — AD-32 a AD-41
- [Stack](#stack) — versões
- [Spine impact and deferred](#spine-impact-and-deferred) — o que muda nos outros documentos
- [Open questions](#open-questions)

## Context and inherited spine
Desenha o épico [E03](../epic-review-and-minimal-profile.md) sob a [arquitetura da fundação](../../../arch-spine-data-platform/arch-spine-data-platform.md) e a [arquitetura do programa](../../../../../arch-enterprise-rapadura/arch-enterprise-rapadura.md). Cobre E03-REQ-01 a E03-REQ-29. O épico move OKR-1 a OKR-3 só indiretamente.

Decisões herdadas que mandam aqui: protocolo de pacote (AD-15), contrato de Indício (AD-17), jobs idempotentes (AD-18), id do Indício (AD-19), leitura das decisões (AD-20), internos do web (AD-21) e login de revisor (AD-22). As decisões D1 a D4 do épico já estão tomadas.

## Codebase grounding
Conferido no código da `main` em 2026-12-24 (`e27cda1`).

| O que existe | Onde | Efeito no E03 |
|---|---|---|
| Só o andaime de testes do web, sem aplicação | `services/web/` | S1 cria o app React Router, o banco e o login |
| Leitor TypeScript de pacotes, só para `file://` e só leitura | `contracts/ts/src/` | S2 acrescenta a escrita e o S3 |
| `publication.v1` mínimo: `Politician` só com `politician_id` | `contracts/proto/rapadura/publication/v1/` | S3 acrescenta os campos `optional` de D1 |
| `review_decisions.v1` pronto, com o consumidor no E02 | `contracts/proto/rapadura/review_decisions/v1/` | S2 só produz |
| A inteligência recusa snapshot com `inputs`, duplicata ou versão futura | `services/intelligence/src/rapadura_intelligence/job.py` e `dbt/tests/review_decisions.sql` | O exportador valida o mesmo antes de gravar |
| Postgres 19 de teste | `infra/compose.test.yaml` | Base do banco por worker |

O DuckDB 2.0.1 grava colunas `NOT NULL` como não anuláveis no Parquet (testado em Python em 2026-12-24). O exportador pode escrever o Parquet com ele.

**Partido e legislatura na CEAP.** Conferido nos arquivos de 2019 e de 2021 a 2026, baixados em 2026-12-24. Dos 1.158 cadastros, 840 aparecem em mais de um ano. Nenhum tem mais de um nome, partido, UF ou legislatura. Despesas de 2019 aparecem com a legislatura 57, que começou em 2023. A fonte repete um só valor por deputado em todos os anos, e não o da época da despesa.

**Leitor de pacotes e campos novos.** `_schema_fits` em `contracts/python/rapadura_contracts/package.py` recusa um campo novo dentro de `Evidence`, mesmo `optional`, nos dois sentidos (testado em 2026-12-24). O job da inteligência lê a própria publicação anterior antes de gravar. Sem correção, a primeira rodada após S3 falharia, e todas as seguintes também (AD-36).

**Better Auth 1.7.32** (lido no código do pacote):

- A biblioteca expõe 38 caminhos, inclusive cadastro, troca de e-mail, recuperação de senha e desligamento do TOTP. `disableSignUp` responde 400, e E03-REQ-01 pede 404. Por isso só passam os caminhos que usamos (AD-37).
- Quem ainda não inscreveu o TOTP recebe sessão completa só com a senha. O bloqueio precisa ser nosso (AD-37).
- A biblioteca já cifra o segredo TOTP no banco, bloqueia a conta após 10 códigos errados e usa cookie `HttpOnly` e `SameSite=Lax`.
- A sessão dura 7 dias por padrão, e o cliente pode pedir para o aparelho dispensar o TOTP nas próximas entradas.
- O limitador guarda a contagem em memória por padrão. Com `storage: "database"`, a contagem sobrevive a reinício.

## Story seam contracts
### Rotas do web

| Rota | Acesso | Resultado | História |
|---|---|---|---|
| `GET /politicos/:politicianId` | Público | Perfil em HTML do servidor, com ou sem Indício. 404 para quem não está na publicação | S1, S3 |
| `GET /review` | Revisor | Todos os deputados da publicação, com a contagem de Indícios por estado | S1 (sintético), S3 (real) |
| `GET /review/politicos/:politicianId` | Revisor | Indícios, evidências e histórico de decisões. Sem Indício, a página diz isso | S1 |
| `POST /review/decisions` | Revisor | Grava uma decisão | S1 |
| `/api/auth/*` | Público, com limite por IP | Só entrada, códigos, recuperação de senha, sessão e saída (AD-37). O resto responde 404 | S1 |

`POST /review/decisions` recebe `indicioId`, `ruleVersion`, `decision` (`confirm` ou `discard`) e `reason`.

| Resposta | Quando |
|---|---|
| 201 | Decisão gravada |
| 400 | Motivo em branco ou corpo inválido |
| 401 | Sem sessão de revisor com TOTP verificado |
| 403 | `Origin` diferente do endereço do site |
| 404 | Indício fora da publicação atual |
| 409 | `ruleVersion` diferente da versão publicada |

### Campos novos de `rapadura.publication.v1` (S3)

Todos são `optional`, com números novos.

| Mensagem | Campos | Observação |
|---|---|---|
| `Politician` | `deputy_name`, `party`, `state` | Partido e UF são os informados pela Câmara, não os da época da despesa |
| `Evidence` | `issue_date`, `document_value_cents`, `document_url` | Conforme D1 do épico |
| `Evidence` | `supplier_is_individual` (bool), `supplier_name` | CPF: `true` e sem nome. CNPJ: `false` e com nome |

`politicians.parquet` passa a trazer todo deputado com cadastro na Coleta, e não só quem tem Indício.

### Comandos do web

| Comando | O que faz | Sai com 0 sem gravar quando |
|---|---|---|
| `create-reviewer` | Cria a conta, conclui a inscrição do TOTP e mostra uma vez os códigos de reserva, no terminal do servidor | — |
| `reset-reviewer` | Troca senha e TOTP e encerra todas as sessões | — |
| `load-publication` | Carrega o `_LATEST` da publicação | O run já está ativo |
| `export-decisions` | Grava o snapshot de decisões | Nada mudou, ou o último export tem menos de 15 minutos |
| `migrate` | Aplica as migrações pendentes | Não há migração pendente |

`export-decisions --now` ignora a janela de 15 minutos. `create-reviewer --json` confirma o código sozinho e imprime o segredo TOTP, para o setup dos testes. O comando recusa `--json` em produção.

## Data schema and migrations
O banco tem três partes. Só a publicação pode ser reconstruída a partir dos pacotes.

```mermaid
erDiagram
  publication_runs ||--o{ politicians : contem
  politicians ||--o{ indicios : recebe
  indicios ||--|{ evidence : cita
  publication_runs ||--o| current_publication_run : ativo
  user ||--o{ review_decisions : registra
  indicios }o..o{ review_decisions : "mesmo id, sem FK"
```

| Tabela | Colunas | Chaves |
|---|---|---|
| `publication_runs` | `run_id`, `manifest_sha256`, `loaded_at` | PK `run_id` |
| `current_publication_run` | `singleton`, `run_id` | PK `singleton`, sempre `true`: uma única linha. FK para `publication_runs` |
| `politicians` | `run_id`, `politician_id`, `deputy_name`, `party`, `state` | PK (`run_id`, `politician_id`) |
| `indicios` | `run_id`, `id`, `politician_id`, `rule_id`, `rule_version`, `severity`, `match_basis`, `needs_rereview` | PK (`run_id`, `id`). FK (`run_id`, `politician_id`), com índice |
| `evidence` | `run_id`, `indicio_id`, `position`, `dataset`, `raw_key`, `record_key` e os campos de D1 | PK (`run_id`, `indicio_id`, `position`). FK para `indicios` |
| `review_decisions` | `seq`, `indicio_id`, `rule_version`, `decision`, `decided_at`, `reason`, `reviewer_id`, `politician_id`, `rule_id`, `publication_run_id` | PK `seq` (identity). FK `reviewer_id`. Índice (`indicio_id`, `seq` desc) |
| `review_exports` | `run_id`, `last_seq`, `exported_at` | PK `run_id` |
| Tabelas do Better Auth | `user`, `session`, `account`, `verification`, `twoFactor`, `rateLimit` | Geradas pela biblioteca |

- As tabelas da publicação apagam em cascata a partir de `publication_runs`.
- `review_decisions` tem `CHECK` de motivo não vazio, versão ≥1 e decisão válida. Um gatilho recusa `UPDATE` e `DELETE`.
- `review_decisions` não tem FK para a publicação. `politician_id`, `rule_id` e `publication_run_id` mantêm a decisão legível depois que o Indício sai da publicação.
- Dinheiro é `bigint` em centavos. Instantes são `timestamptz`.

| Ordem | Migração | Volta atrás |
|---|---|---|
| S1 | Login, publicação mínima e `review_decisions` | Primeira versão, sem dados reais |
| S2 | `review_exports` | A versão anterior ignora a tabela |
| S3 | Colunas anuláveis de D1 em `politicians` e `evidence` | A versão anterior ignora as colunas |

As migrações só acrescentam. O comando `migrate` roda antes de subir a versão nova do web.

## Component and state flows
### Estado mostrado no perfil

O estado sai da última decisão do Indício, comparada com a versão publicada da Regra.

```mermaid
stateDiagram-v2
  state "não verificado" as N
  state "confirmado" as C
  state "descartado" as D
  [*] --> N
  N --> C : confirma
  N --> D : descarta
  C --> D : nova decisão
  D --> C : nova decisão
  C --> N : Regra muda de versão
  D --> N : Regra muda de versão
```

### Decisão, exportação e carga

```mermaid
sequenceDiagram
  actor R as Revisor
  participant W as Web
  participant P as Postgres
  participant S as Pacotes
  participant I as Inteligência
  R->>W: POST decisão com a versão lida
  W->>P: trava, confere a versão e grava
  W-->>R: 201
  Note over W,P: a próxima leitura do perfil já mostra
  W->>P: export-decisions lê a última de cada Indício
  W->>S: Parquet, manifesto e _LATEST
  W->>P: registra review_exports
  I->>S: lê as decisões e publica
  W->>S: load-publication fixa um run e valida tudo
  W->>P: numa transação, insere, ativa e apaga os antigos
```

| Falha | Resultado |
|---|---|
| A versão da Regra muda entre a leitura e o envio | 409, sem gravar |
| A carga para no meio | A transação é desfeita e o perfil continua no run anterior |
| A exportação para antes do `_LATEST` | O snapshot anterior continua valendo e o próximo leva tudo |
| A exportação para depois do `_LATEST`, sem registrar | O próximo export repete o mesmo conteúdo em outro run |
| Uma decisão é salva durante a exportação | Entra no próximo snapshot |
| Chega uma publicação feita com decisões antigas | Vale a decisão local mais recente |

### Ameaças e defesas

| Ameaça | Defesa | Prova |
|---|---|---|
| Alguém entra como revisor | Senha e TOTP, conta criada só no servidor, limite por IP, bloqueio após códigos errados (AD-37) | P0-006, P1-009 |
| Sessão roubada ou esquecida aberta | 12 horas de validade, `reset-reviewer` encerra todas (AD-37) | Teste de sessão expirada e encerrada (S1) |
| Alguém invade o e-mail do revisor e troca a senha | A troca não cria sessão e não dispensa o segundo fator (AD-37) | Teste de API: senha trocada sem código não entra (S1) |
| Outro site envia uma decisão em nome do revisor | `Origin` conferido e cookie `SameSite` (AD-41) | Teste de API com `Origin` alheio (S1) |
| Falha no site altera ou apaga decisões | Papel do banco sem `UPDATE` e `DELETE`, mais o gatilho (AD-34, AD-39) | Teste no Postgres com o papel do site (S1) |
| Falha no site alcança pacotes ou CPF do raw | Site sem credencial de armazenamento (AD-40) | Checagem do compose (E04) |
| Texto ou link hostil na fonte | Texto escapado, link só da Câmara, CSP (AD-41) | P0-010, P1-006 |
| Motivo ou revisor vaza no HTML ou no log | Lista permitida de colunas (AD-41) | P0-010 |
| Pacote corrompido ou incompleto | Hash, tamanho, linhas e schema conferidos antes de gravar (AD-15, AD-33) | P0-001, P1-003 |
| IP forjado para fugir do limite | Caddy sobrescreve o cabeçalho de IP (E04) | Teste no ensaio de deploy (E04) |

O hash do manifesto acusa corrupção, mas não prova autoria. Quem puder gravar no bucket pode publicar um pacote válido. A defesa é a permissão de escrita de cada serviço (AD-40).

**Risco que sobra:** quem executar código dentro do site ainda pode inserir decisões falsas e ler os dados de login. Não consegue apagar o histórico, então a fraude fica visível e uma decisão nova a corrige. As defesas são atualizar as dependências em até 7 dias (AD-12) e a revisão de segurança antes do lançamento público.

## Invariants and decisions
### AD-32 — Um valor por deputado
- **Binds:** S3, INIT-02
- **Prevents:** o perfil afirmar o partido da época da despesa, que a CEAP não informa.
- **Rule:** The publication carries one `Politician` row per deputy with a direct registration id, for every deputy in the collection.
- **Rule:** IF the collection has more than one value of a field for a deputy, THEN the intelligence service omits that field.
- **Rule:** The web service labels party and state as reported by the Câmara. The web service never presents them as values at the expense date.
- **Why:** decisão do autor em 2026-12-24. O histórico virá de outra fonte, depois.

### AD-33 — Publicação substituível
- **Binds:** S1, S3, S4
- **Prevents:** página com dados de duas rodadas; banco que cresce a cada carga.
- **Rule:** The loader inserts one run, switches `current_publication_run`, and deletes all runs except the current run and the previous run, in one transaction.
- **Rule:** A page request reads `current_publication_run` once and uses that run id in every query.
- **Rule:** IF the run is current and its manifest hash is equal, THEN the loader exits with code 0. IF the hash differs, THEN the loader exits with code 1.
- **Rule:** IF the run is the previous run and its manifest hash is equal, THEN the loader only switches `current_publication_run`.
- **Why:** decisão do autor em 2026-12-24. Os pacotes guardam todos os runs.

### AD-34 — Histórico de decisões que só cresce
- **Binds:** S1, S2, S4
- **Prevents:** decisão perdida quando o Indício sai da publicação; exportação que pula uma decisão ainda não confirmada no banco.
- **Rule:** The web service only inserts rows in `review_decisions`. A correction is a new decision.
- **Rule:** Each save takes one shared advisory lock, checks the published rule version, and inserts, in one transaction. The loader takes the same lock before it switches runs.
- **Rule:** The row with the highest `seq` is the current decision of an Indício.
- **Why:** a trava faz a ordem de `seq` ser a ordem de gravação. O custo é uma gravação por vez, irrelevante com poucos revisores.

### AD-35 — O estado vem da decisão local
- **Binds:** S1, S3, S4
- **Prevents:** o sinal atrasado da inteligência apagar uma decisão nova.
- **Rule:** IF the current decision has the published rule version, THEN the web service shows that decision. Otherwise the web service shows "não verificado".
- **Rule:** One function in `app/server/db` computes the state. The public profile and the review screens use that function.
- **Rule:** The web service never uses `needs_rereview` to compute the state.

### AD-36 — Campo novo dentro de `Evidence`
- **Binds:** S3, E02
- **Prevents:** a inteligência parar de publicar por não aceitar a própria publicação anterior.
- **Rule:** The Python and TypeScript package readers compare nested structs with the same additive rule as top-level columns.
- **Rule:** S3 merges and releases the reader change before the new `Evidence` fields.

### AD-37 — Acesso de revisor
- **Binds:** S1, E04
- **Prevents:** acesso à revisão só com a senha; caminho da biblioteca exposto sem querer.
- **Rule:** The web service forwards only these Better Auth paths: `/sign-in/email`, `/two-factor/verify-totp`, `/two-factor/verify-backup-code`, `/request-password-reset`, `/reset-password`, `/get-session`, and `/sign-out`. Every other `/api/auth` path answers 404.
- **Rule:** The `create-reviewer` command completes TOTP enrollment on the server. The web service has no enrollment page.
- **Rule:** Each backup code replaces the TOTP code once.
- **Rule:** The password reset link arrives by email, works once, and expires after 30 minutes. A reset ends all sessions of the reviewer and never creates a session. The next login still requires the TOTP code or a backup code.
- **Rule:** The reset request gives the same answer for a known and an unknown email.
- **Rule:** The web service reads the SMTP settings from `RAPADURA_*` variables. IF no SMTP server is set, THEN both reset paths answer 404.
- **Rule:** One server guard protects every `/review` route and action. The guard requires a valid session and `twoFactorEnabled = true`, read from Postgres on each request.
- **Rule:** A reviewer session expires 12 hours after login, without renewal. The web service rejects a request that sets `trustDevice`.
- **Rule:** The rate limiter is on in every environment, stores its counts in Postgres, and reads its limits from `RAPADURA_*` variables.
- **Why:** nenhuma conta sem segundo fator chega a existir na internet. O autor pediu a recuperação pelo site em 2026-12-24. Quem perder a senha, o celular e os códigos de reserva usa `reset-reviewer` no servidor.

### AD-38 — Exportação por job
- **Binds:** S2, E04
- **Prevents:** decisão gravada depender do armazenamento; dois exports ao mesmo tempo.
- **Rule:** The `export-decisions` command writes the snapshot. The web server process writes no package.
- **Rule:** The command takes an advisory lock and compares the highest `seq` with `last_seq` of the last export.
- **Rule:** A timer starts the command every 15 minutes (AD-18).
- **Why:** falha no armazenamento não atrapalha o revisor. A decisão já aparece no perfil antes da exportação (AD-21).

### AD-39 — Permissão mínima no banco
- **Binds:** S1, S2, S3, E04
- **Prevents:** uma falha no site alterar o histórico ou a publicação.
- **Rule:** The database has three login roles: `rapadura_owner` for `migrate`, `rapadura_web` for the site and the reviewer commands, and `rapadura_jobs` for `load-publication` and `export-decisions`.
- **Rule:** `rapadura_web` reads the publication, reads and inserts `review_decisions`, and writes the Better Auth tables.
- **Rule:** `rapadura_jobs` writes the publication tables and `review_exports`. In `review_decisions` it reads all columns except `reason` and `reviewer_id`. It has no access to the Better Auth tables.
- **Rule:** Neither `rapadura_web` nor `rapadura_jobs` has `UPDATE` or `DELETE` on `review_decisions`, or any DDL permission.
- **Rule:** The migrations hold the grants. Each environment creates the three roles and their passwords outside the repository (INV-7).

### AD-40 — Permissão mínima no armazenamento
- **Binds:** S2, S3, E04
- **Prevents:** quem invadir o site trocar pacotes ou ler o raw, que contém CPF.
- **Rule:** The web server process receives no storage credential.
- **Rule:** The web jobs receive a credential that reads `intelligence/publication/` and reads and writes `web/review_decisions/`. The credential gives no access to `rapadura-raw`.

### AD-41 — Saída pública por lista permitida
- **Binds:** S1, S3
- **Prevents:** motivo, revisor ou dado de terceiro no HTML; link ou texto hostil vindo da fonte.
- **Rule:** One module in `app/server/db` serves the public pages. It selects named columns and never reads `reason`, `reviewer_id`, or the Better Auth tables.
- **Rule:** The web service renders source text only as escaped text.
- **Rule:** The producer and the web service each accept `document_url` only with `https` and the host `www.camara.leg.br`. Otherwise they omit the link.
- **Rule:** `POST /review/decisions` requires an `Origin` header equal to the site origin.
- **Rule:** Every response carries the CSP with a nonce, `frame-ancestors 'none'`, `nosniff`, and `Referrer-Policy: same-origin` (story 1 changed it from `no-referrer`, which makes browsers send `Origin: null` in our own forms). Every `/review` response carries `Cache-Control: no-store`.
- **Rule:** IF a deputy has no Indício, THEN the profile shows "nenhum Indício nas Regras atuais". The profile never presents the deputy as cleared.

## Stack
Conferido no npm em 2026-12-24. O patch exato fica no lockfile. O restante segue a tabela da fundação.

| Name | Version |
|---|---|
| React Router | 8.5 |
| React | 19.3 |
| Vite | 8.4 |
| Drizzle ORM | 0.45 |
| Drizzle Kit | 0.31 |
| Better Auth | 1.7 |
| pg | 8.23 |
| @duckdb/node-api | 2.0 |
| @aws-sdk/client-s3 | 3 |
| pino | 10 |

## Spine impact and deferred
| Onde | Mudança |
|---|---|
| Fundação, Contract index | Já atualizado: contratos existentes e tabelas do Postgres definidas aqui |
| Fundação, AD-18 | Já atualizada: `export-decisions` roda no mesmo timer da carga, a cada 15 minutos |
| Fundação, AD-14 | Já atualizada: a regra aditiva vale também dentro de structs (AD-36) |
| Épico, E03-REQ-25 e E03-REQ-26 | Já ajustados: nome, partido e UF vêm do cadastro do deputado na Coleta |
| Épico, D1 estacionada | `dim_politician` por legislatura fica descartada com a CEAP (AD-32) |
| Programa, INV-6 | Passa a admitir nome parlamentar, partido e UF (decisão do autor em 2026-12-24, já aplicada) |
| E04 | Já anotado no épico: papéis do banco e credenciais separadas por serviço, cabeçalho de IP no Caddy, servidor SMTP, `pg_dump` cifrado e o timer de exportação |
| INIT-02 | Buscar o histórico de partido e mandato em outra fonte da Câmara |

Fica para `bmad-build`: componentes de tela, texto dos cartões, organização das rotas e limites exatos de login em produção (com o E04). Busca e índice público de deputados ficam para o INIT-06.

Antes do lançamento público, Winston conduz uma revisão de segurança completa, com o site do ensaio no ar (E04).

## Open questions
Nenhuma bloqueia o E03. A publicação com nomes reais continua fechada até a consulta jurídica (OQ-2, dono: autor). A nova redação da INV-6 entra na pauta dessa consulta.
