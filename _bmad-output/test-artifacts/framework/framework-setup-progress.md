---
run_id: '20261218T142953Z-34d1'
setup_scope: 'both'
setup_operation: 'create'
workflowStatus: 'completed'
stepsCompleted: ['step-01-preflight', 'step-02-select-framework', 'step-03-scaffold-framework', 'step-04-docs-and-scripts', 'step-05-validate-and-summary']
lastStep: 'step-05-validate-and-summary'
lastSaved: '2026-12-18T14:51:00Z'
hooks_started: []
hooks_completed: []
---

# Framework Setup Progress — INIT-01 Rapadura

## Step 1 — Preflight

- **Stack detectada:** nenhuma; o repositório só tem `_bmad/`, `_bmad-output/` e `docs/`. O preflight falhou na verificação de manifesto e foi interrompido.
- **Decisão do autor (2026-12-18):** Murat cria o esqueleto mínimo do layout da AD-13. São manifestos, configs de teste, fixtures, testes-sentinela e workflows, sem código de produto. A 1ª história do E01 preenche.
- **Stack alvo (arch-spine):** `fullstack`. São três serviços Python (ingestion, intelligence + dbt) e TypeScript (web, React Router 8) mais `contracts/` (proto + protocolo de pacote py/ts).
- **Contexto:** arch-spine AD-13 a AD-24 e test design do sistema (22 riscos, bloqueios B-1 a B-5).
- **Toolchain local:** Node 26.15.1 LTS instalado via nvm (default), pnpm 12.30.1, just 1.59, buf 1.76, gitleaks 8.30.1, osv-scanner 2.8.0, pre-commit 4.7.0, uv 0.13 e Python 3.14 e 3.15.

## Step 2 — Seleção

| Superfície | Framework | Motivo |
| --- | --- | --- |
| Python (contracts, ingestion, intelligence) | pytest 9 + hypothesis + pytest-cov + pytest-xdist | Padrão do test design; propriedades para R-009 |
| dbt (intelligence) | dbt unit tests + data tests (dbt-core 1.12.8, dbt-duckdb 1.12) | AD-20; Regras e macro do id |
| TS unit (contracts/ts, web) | Vitest 5 | Núcleo e `app/server` sem browser |
| Web API + E2E | Playwright 1.66 + playwright-utils 4.7 | Flag ligada; AD-24 pede um E2E Playwright |
| Pact | não se aplica | Gate de relevância fechado: contratos são arquivos Parquet, não HTTP |

### Desvios do arch-spine (para o Winston)

O autor pediu as versões estáveis mais novas e pesquisa na dúvida. O que mudou:

- **Python 3.15** em contracts e ingestion (AD-23 diz 3.14). **intelligence continua em 3.14**, porque dbt-core 1.12.8 não instala em 3.15 (dependência nativa sem wheel, testado em 2026-12-18).
- **dbt-duckdb 1.12** (o arch diz 1.9). **PostgreSQL 19** no contêiner de teste (o arch diz 18).
- **S3 local:** VersityGW v1.12.0, porque honra `If-None-Match: *` com `PreconditionFailed` (testado). A imagem do MinIO community não está mais disponível.

## Step 3 — Scaffold

Modo de execução: `sequential` (config `auto`; subagentes não foram lançados sem pedido explícito).

| Área | Artefatos |
| --- | --- |
| Raiz | `justfile` (módulos `contracts`, `ingestion`, `intelligence`, `web`; verbos `setup`, `lint`, `test`, `gen`, `dev`, `run-pipeline`, `services-up`), `.nvmrc`, `package.json` + `pnpm-workspace.yaml` (com `allowBuilds` revisado), `biome.json`, `.env.example`, `.gitignore` |
| Dependências de teste | `infra/compose.test.yaml` (VersityGW v1.12.0 e Postgres 19, este sob demanda) |
| contracts/python | Plugin pytest `rapadura` (entry point `pytest11`): `rng`, `fake`, `fixed_clock`, `hex_source` (B-1), `storage_uri` autouse, `s3_client`/`s3_bucket`/`s3_storage_uri` (B-2), `ceap_fixture_dir`, `sample_packages_dir`, markers `unit/integration/contract/s3/p0-p3`. Factories CPF/CNPJ e a tabela de casos do R-019 |
| contracts/ts | Vitest 5, `samplePackagesDir` compartilhado com o Python (R-003), buf 1.76 via npm |
| contracts/ | `buf.yaml` (STANDARD + FILE), `buf.gen.yaml` (protobuf-es local), `version.txt` |
| services/ingestion | pytest (3.15), sentinelas de fixture/empacotamento, placeholder do P0-004 em skip (E01) |
| services/intelligence | pytest (3.14) + dbt 1.12 (`dbt parse` como teste), pastas da AD-20 |
| services/web | Playwright (`api` e `e2e`) com `merged-fixtures.ts`, AuthProvider do Better Auth + TOTP (B-3), `global-setup.ts`, factory de revisor, helper TOTP RFC 6238, burn-in (`runBurnIn`), Vitest com gate de 80% em `app/server` |

Execução local (Node 26.15.1, Python 3.15.0 e 3.14.11):

- contracts/python: 22 passed (S3 real), cobertura ok, ruff e mypy ok.
- contracts/ts: 1 passed; Biome e tsc ok.
- ingestion: 3 passed, 2 skipped (P0-004 aguardando E01).
- intelligence: 6 passed (`dbt parse` ok).
- web: Vitest 10 passed. Playwright lista 3 specs `fixme` (API P0-006, E2E P0-012) até o E03.

Desvio da playwright-utils: o cast de tipo em `auth-fixture.ts:86`. Na 4.7, `createAuthFixtures()` declara as fixtures de opção como array e não como tupla; o valor em runtime está correto.

## Step 4 — Docs e scripts

- `docs/testing.md`: guia da suíte, com setup, execução, arquitetura, boas práticas, enforcement, CI, troubleshooting e referências. O monorepo não tem um `test_dir` único, por isso o guia fica em `docs/`.
- Scripts: verbos `just` por projeto (`setup`, `lint`, `test`, `ci`; no web também `test-api`, `test-e2e`, `burn-in`) e scripts no `package.json` do web.
- Hook de escrita: `.claude/hooks/tea-enforce.cjs` (cópia byte a byte, `hookSha256` gravado), `.tea/enforce-config.json` com globs só de pytest, Vitest e Playwright, e `.claude/settings.json` com `--pre`, `--post` e `--stop`. Validado: bloqueia `.only` e espera fixa, e pegou 3 asserções tautológicas, já corrigidas.

## Step 5 — Validação

Checklist do framework atendido, com estas exceções justificadas:

- Os specs Playwright de referência estão como `fixme`, porque o app web ainda não existe (E03). Eles listam e pulam sem erro.
- `reviewerFactory` não tem `cleanup()`. O revisor é criado pelo CLI `create-reviewer` num banco por worker, descartado ao fim (E03).
- Os marcadores `TODO(E03, B-3)` em `auth-fixture.ts` e `global-setup.ts` são exigência do próprio passo: endpoint e cookie do Better Auth a confirmar.

Execução final por `just <projeto>::test` com o S3 real: contracts 22+1, ingestion 3 (+2 skip E01), intelligence 6, web 10 e ferramentas de CI 9. Todos verdes, todos os gates de cobertura ok, lint ok.

Mudanças de segurança feitas na validação:

- `overrides` com escopo `exceljs>unzipper@0.12.5` e `exceljs>uuid@14.0.3` (CVSS 8.1 e 7.5). Comportamento do exceljs igual com e sem override.
- `.gitleaksignore` por fingerprint para 1 exemplo de documentação numa skill BMAD vendorizada, no histórico.
- Senha literal num spec trocada pela `reviewerFactory`.
- Versão dinâmica nos projetos Python, para nenhum `uv.lock` mudar em release.

> Nota pós-validação do CI: o plugin pytest foi movido para `contracts/python/rapadura_testing/`, porque o pacote `rapadura_contracts.testing` era importado antes do coverage.
