# Testes no Rapadura

Guia da suíte de testes do monorepo. A estratégia vem do [test design do INIT-01](../_bmad-output/test-artifacts/test-design/test-design-architecture.md): 22 riscos, P0 a P3 e os bloqueios B-1 a B-5. Esta página explica como rodar e onde cada coisa mora.

## Setup

Toolchain (versões estáveis mais novas, conferidas em 2026-12-18):

| Ferramenta | Versão | Onde está fixada |
| --- | --- | --- |
| Node.js | 26 LTS | `.nvmrc`, `engines` em `package.json` |
| pnpm | 12.30.1 | `packageManager` em `package.json` |
| Python | 3.15 (contracts, ingestion) e 3.14 (intelligence) | `.python-version` de cada projeto |
| uv | 0.13 | um `uv.lock` por projeto Python (AD-13) |
| just | 1.59 | `justfile` na raiz e em cada serviço |
| Docker | Compose v2 | `infra/compose.test.yaml` |

O intelligence fica no 3.14 porque o dbt-core 1.12.8 ainda não instala no 3.15. Quando o dbt publicar wheels para o 3.15, suba o `.python-version` dele.

```bash
nvm use                 # Node 26
npm i -g pnpm@12.30.1
brew install just       # ou: cargo install just
just setup              # pnpm install, uv sync de cada projeto, hooks de pre-commit e commit-msg
cp .env.example .env    # nunca versione o .env (INV-7)
```

## Rodando

| Comando | O que faz |
| --- | --- |
| `just test` | Sobe o S3 local e roda tudo: contracts (py e ts), ingestion, intelligence, web (unit) e os testes das ferramentas de CI |
| `just <serviço>::test` | Um serviço só, por exemplo `just ingestion::test` |
| `just <serviço>::test -m p0` | Só os P0 (pytest); no web, `just web::test-api --grep @p0` |
| `just services-up` / `just services-down` | Sobe ou derruba as dependências de teste (VersityGW; os testes do web e de `contracts/ts` sobem sozinhos o que usam) |
| `just web::test-api` | Playwright, projeto `api`, sem browser |
| `just web::test-e2e` | Playwright, projeto `e2e`, Chromium. Na primeira vez, rode `pnpm --dir services/web exec playwright install chromium` |
| `just web::burn-in` | Repete os specs alterados em relação a `main` (5×, sem retry) |
| `just lint` | Ruff, mypy, Biome, tsc e `buf lint` |

O `just run-pipeline` roda os jobs dos três serviços em sequência. Para vê-lo com dados de teste no seu navegador, siga [Rodar o fluxo local](../README.md#rodar-o-fluxo-local).

Os testes de S3 rodam quando `RAPADURA_TEST_S3_ENDPOINT` está exportada (veja `.env.example`). Sem ela, eles **pulam localmente** e **falham no CI** (`CI=true`): o P0-004 nunca some em silêncio.

Debug do Playwright: `pnpm --dir services/web exec playwright test --project=e2e --headed`, `--debug` ou `--ui`. Para abrir um trace, use `pnpm --dir services/web exec playwright show-trace test-results/<pasta>/trace.zip`.

## Arquitetura da suíte

### Python: o plugin `rapadura` (`contracts/python/rapadura_testing/`)

Todo projeto Python instala `rapadura-contracts[testing]` no grupo `dev`. O pytest carrega o plugin sozinho, pelo entry point `pytest11`. Ninguém importa fixture à mão.

| Fixture | Para quê |
| --- | --- |
| `fixed_clock` | Relógio congelado em `2026-12-18T03:00:00Z`, injetável no protocolo de pacote (B-1) |
| `hex_source` | Gerador de hex determinístico para o sufixo do `run_id` (B-1) |
| `rng`, `fake` | `random.Random` e Faker pt-BR com semente derivada do id do teste |
| `storage_uri` | **autouse**: cada teste ganha a própria raiz `file://` em `RAPADURA_STORAGE_URI`. Nenhum teste toca o `.data/` |
| `s3_client`, `s3_bucket`, `s3_storage_uri` | Um bucket novo por teste no VersityGW (B-2) |
| `ceap_fixture_dir` | `fixtures/ceap/`, a única entrada da CEAP nos testes de PR (sem rede, R-021) |
| `sample_packages_dir` | `contracts/testdata/packages/`, compartilhado com a biblioteca TS (R-003) |

Markers (o `--strict-markers` está ligado): `unit`, `integration`, `contract`, `s3`, `p0`, `p1`, `p2`, `p3`.

Factories: `rapadura_testing.documents` gera CPF e CNPJ válidos e inválidos e expõe `supplier_document_cases(rng)`, a tabela de casos do R-019. Os casos "só zeros" e "tamanho errado" estão como `UNDECIDED` até o refinamento do E02 decidir.

### TypeScript (`services/web/tests/`)

- `support/merged-fixtures.ts` é o **único** lugar de onde os specs importam `test`. Os specs de `api/` importam `apiTest`, sem as fixtures que abrem navegador; os de `e2e/` importam `test`, que soma `interceptNetworkCall` e `networkErrorMonitor` da `@seontechnologies/playwright-utils`.
- `support/site-fixture.ts` sobe, por worker, um banco clonado do template migrado, um servidor SMTP local e o web compilado, com o papel `rapadura_web`. O revisor vem do comando real `create-reviewer --json` (B-3), e `reviewerRequest` já chega com a sessão completa.
- `support/services.ts` faz o mesmo para os testes de integração do Vitest, sem HTTP. O tempo passa alterando `session.expires_at` e `rate_limit.last_request` no banco, nunca com espera.
- `app/server/auth/totp.ts` calcula o código TOTP a partir do segredo (RFC 6238, testado com os vetores oficiais).
- `support/factories/` guarda as factories com override (`reviewerFactory({ email })`, `indicioFactory({ ruleVersion })`) e `publish()`, que grava uma publicação sintética com o papel `rapadura_jobs`.
- `api/` tem specs Playwright sem browser, e `e2e/` o caminho de ponta a ponta da AD-24. O `profile.spec.ts` roda o `just run-pipeline` de verdade, da coleta ao perfil, com a amostra da CEAP (`site.runPipeline`). Ele precisa de `uv`, `just` e `python3`, além do Node.

## Boas práticas

- **Seletores:** use `data-testid` do contrato do handoff (`indicio-card`, `indicio-review-label`, `indicio-evidence-list`, `review-confirm`, `review-discard`, `totp-code`), depois `getByRole`. Nunca CSS de layout.
- **Rede primeiro:** declare `interceptNetworkCall` **antes** do `page.goto` e aguarde depois.
- **Sem espera fixa:** nada de `waitForTimeout` ou `time.sleep` em teste. Para algo eventualmente consistente, use `recurse`.
- **Isolamento:** cada teste cria o próprio dado e a própria raiz de storage; no web, um banco por worker clonado do template migrado.
- **Determinismo:** relógio, aleatoriedade e rede vêm de fixtures. Um teste que falha 1 vez em 100 é dívida crítica.
- **Asserções com significado:** compare o resultado com um valor esperado que poderia ser diferente. O hook bloqueia asserções tautológicas.

## Enforcement na escrita (Claude Code)

`.claude/settings.json` registra `.claude/hooks/tea-enforce.cjs` em três pontos: `--pre` bloqueia um Write ou Edit com violação, `--post` relê o arquivo inteiro (pega escrita via Bash) e `--stop` varre os testes alterados no turno. As regras e severidades vêm do `criteria-registry.md` da skill `bmad-tea-test-review`, não do hook. Exemplos: `.only` (C2), espera fixa (H1) e asserção tautológica (C3).

- O escopo fica em `.tea/enforce-config.json` (`testGlobs` só das stacks que existem aqui).
- Para desligar uma regra, coloque o id em `disabledRules` e explique o motivo no commit.
- Não edite o `.cjs`. `hookSha256` avisa no `--stop` se a cópia divergir da original.

## CI

Cada pasta tem seu workflow (`contracts`, `ingestion`, `intelligence`, `web`). Uma mudança em `contracts/**` dispara **todos** eles (B-4, R-013). O CI chama os mesmos `just <serviço>::ci` que você roda localmente. Detalhes, gates e release em [ci.md](ci.md).

## Troubleshooting

| Sintoma | Causa provável | Saída |
| --- | --- | --- |
| `S3 emulator ... not ready` | Contêiner do VersityGW fora do ar | `just services-up` e confira `docker compose -f infra/compose.test.yaml ps` |
| Testes de S3 `SKIPPED` localmente | `RAPADURA_TEST_S3_ENDPOINT` não exportada | `export RAPADURA_TEST_S3_ENDPOINT=http://localhost:7070` (no CI eles falham, não pulam) |
| `uv sync --locked` falha depois de um release | `uv.lock` sem a versão nova do projeto | O release-please atualiza os dois. Se a edição foi manual, rode `uv lock` |
| `Required test coverage of 80.0% not reached` | Código novo sem teste no núcleo | Escreva o teste; o gate não baixa |
| `ERR_PNPM_IGNORED_BUILDS` | Dependência nova com script de instalação | Revise o script e registre em `allowBuilds` (`pnpm-workspace.yaml`) com o motivo |
| `engine "node" is incompatible` | Node antigo no shell | `nvm use` (lê o `.nvmrc`) |
| Playwright: `Executable doesn't exist` | Browser não instalado | `pnpm --dir services/web exec playwright install chromium` |
| Hook do Claude bloqueou a escrita | Regra do registry, por exemplo C2, C3 ou H1 | Corrija o teste; se a regra não se aplica ao projeto, use `disabledRules` com justificativa |
| `buf: Module ... had no .proto files` | Ainda não existe `.proto` | Esperado até o E01: o `just contracts::*` pula o buf enquanto isso |

## Referências de knowledge (TEA)

`playwright-utils-mandate`, `fixtures-composition`, `auth-session`, `api-request`, `intercept-network-call`, `recurse`, `log`, `network-error-monitor`, `burn-in`, `data-factories`, `test-quality`, `ci-burn-in`.
