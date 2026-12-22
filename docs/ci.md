# CI, quality gates e releases

Pipelines no GitHub Actions. Cada workflow chama os mesmos `just … ci` que rodam localmente, então o que passa na sua máquina passa no CI.

## Workflows

| Workflow | Dispara quando muda | O que roda |
| --- | --- | --- |
| `contracts.yml` | `contracts/**`, `pnpm-lock.yaml`, infra de teste | `buf lint` (STANDARD), `buf breaking` contra `main` (P0-003), codegen (AD-14), Python e TS |
| `ingestion.yml` | `services/ingestion/**`, **`contracts/**`**, `fixtures/ceap/**` | Ruff, mypy, pytest com o S3 local (P0-004), cobertura ≥ 80%, build da imagem |
| `intelligence.yml` | `services/intelligence/**`, **`contracts/**`**, `fixtures/ceap/**` | Ruff, mypy, `dbt parse`, pytest, cobertura ≥ 80%, build da imagem |
| `web.yml` | `services/web/**`, **`contracts/**`**, lockfile e config pnpm | Biome, tsc, Vitest (≥ 80% em `app/server`), Playwright `api` e `e2e` (2 shards), burn-in dos specs alterados, build da imagem |
| `security.yml` | todo push e PR, mais noturno às 04:17 UTC | gitleaks no histórico inteiro, OSV-Scanner em todos os lockfiles com gate de CVSS ≥ 7.0, testes dos scripts de gate |
| `commits.yml` | PR aberto ou título editado | Título do PR em Conventional Commits |
| `release.yml` | push em `main` | release-please e publicação das imagens no GHCR |

`_python-service.yml` e `_node-package.yml` são workflows reutilizáveis (`workflow_call`). Os inputs são dados, nunca comandos.

**B-4 / R-013:** `contracts/**` está no filtro de caminho de **todos** os consumidores. Mudou um contrato, todos os serviços rodam. O PR de prova do P1-007 (quebrar um campo e ver o CI vermelho) é da história 1.3 do E01, aberto pelo autor.

**P0-001:** o job `ts` do `contracts.yml` roda o leitor TypeScript (`readLatest`, em `contracts/ts`) contra os mesmos pacotes-exemplo e o mesmo `contracts/testdata/packages/expected.json` do pytest. Se Python e TypeScript resolverem runs diferentes num desses cinco casos, ou um deles aceitar um caso que o outro recusa, o CI fica vermelho. As demais recusas (manifesto de outro pacote, arquivo ausente, JSON inválido) têm testes espelhados nas duas linguagens, não um oráculo comum. O `just ci` de `contracts/ts` gera `contracts/gen/ts` antes do tsc e do Vitest, porque esse job não tem passo de codegen próprio.

Roteiro do PR de prova:

1. Numa branch a partir de `main`, apague um campo do `Expense` em `contracts/proto/rapadura/collections_ceap/v1/expense.proto` (por exemplo a linha `string document_url = 33;`) e rode `just contracts::proto-breaking`: tem que sair com código diferente de 0.
2. Abra o PR só com essa mudança e confira que `contracts`, `ingestion`, `intelligence` e `web` disparam. Vermelho esperado: `contracts / proto` (`buf breaking`) e os testes que comparam o Parquet com o `Expense` (`contracts / python` e `ingestion`). `intelligence` e `web` ainda não leem o contrato: basta que rodem.
3. Para o P0-008, acrescente noutro commit um token falso com formato de segredo real (gere na hora, nunca um verdadeiro): o hook do pre-commit tem que recusar; faça o commit com `--no-verify` e confira `security / gitleaks` vermelho.
4. Feche o PR sem merge, apague a branch e registre os links das execuções na história.

## Gates

| Gate | Regra | Onde |
| --- | --- | --- |
| Testes | Qualquer falha bloqueia. Isso é mais rígido que "P0 100% / P1 ≥ 95%": no PR não existe falha tolerada | todos os workflows |
| Cobertura | ≥ 80% de linha nos núcleos Python e em `services/web/app/server` | `pytest --cov` (`fail_under`) e Vitest (`thresholds`) |
| Contratos | `buf lint` STANDARD; `buf breaking` FILE contra `origin/main` | `contracts.yml` |
| Segredos | gitleaks bloqueia (pre-commit e CI) | `.pre-commit-config.yaml`, `security.yml` |
| Dependências | CVSS ≥ 7.0 ou sem score bloqueia; médio e baixo viram aviso | `scripts/ci/osv_gate.py` |
| Contagem | Testes no JUnit ≥ testes descobertos (`playwright --list`) | `scripts/ci/junit_reconcile.py` |
| Flakiness | Spec Playwright alterado roda 5× sem retry antes do merge | job `burn-in` (`runBurnIn`) |
| S3 obrigatório | No CI, faltar `RAPADURA_TEST_S3_ENDPOINT` **falha**; não pula | plugin pytest `rapadura` |

Exceções de segurança ficam versionadas e revisadas:

- `.gitleaksignore` aceita só fingerprint exato, nunca pasta.
- `overrides` no `pnpm-workspace.yaml` são temporários e explicam o motivo.

## Supply chain

- Toda action é fixada pelo **SHA do commit**, com a tag em comentário. O Renovate (E04) atualiza as duas.
- `persist-credentials: false` em todo checkout; `permissions: contents: read` por padrão, ampliadas só no job que precisa.
- O pnpm bloqueia scripts de instalação de dependências. `allowBuilds` lista só os revisados.
- `actionlint` e `zizmor` passam limpos (0 achados altos ou médios em 2026-12-18).

## Commits semânticos

Toda mudança que chega em `main` segue o [Conventional Commits 1.0](https://www.conventionalcommits.org/pt-br/v1.0.0/), em inglês (INV-13):

```
<type>(<scope>): <subject em minúsculo>

feat(ingestion): write the collections_ceap package
fix(web)!: drop the legacy profile route
```

- **Tipos:** `feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `build`, `ci`, `chore`, `revert`, `style`.
- **Escopos sugeridos:** `contracts`, `ingestion`, `intelligence`, `web`, `infra`, `ci`, `deps`, `docs`, `release`, `bmad`.
- **Quebra:** `!` depois do tipo ou rodapé `BREAKING CHANGE:`.

Onde é verificado:

1. Localmente, o hook `commit-msg` (`conventional-pre-commit`), instalado pelo `just setup`.
2. No PR, o `commits.yml` valida o título. Use **squash merge**: o título do PR vira o commit em `main`.

## Versionamento e releases

Cada componente tem **seu próprio semver** e seu próprio changelog, porque o deploy é por serviço (AD-8):

| Componente | Pasta | Tag | Arquivos atualizados no release |
| --- | --- | --- | --- |
| contracts | `contracts/` | `contracts-v0.1.0` | `version.txt`, `python/rapadura_contracts/__init__.py`, `ts/package.json` |
| ingestion | `services/ingestion/` | `ingestion-v0.1.0` | `version.txt`, `src/rapadura_ingestion/__init__.py` |
| intelligence | `services/intelligence/` | `intelligence-v0.1.0` | `version.txt`, `src/rapadura_intelligence/__init__.py` |
| web | `services/web/` | `web-v0.1.0` | `package.json` |

O release-please atribui cada commit a um componente pelo **caminho dos arquivos alterados**, não pelo escopo. Antes do 1.0, `feat` sobe o minor e uma quebra também sobe o minor (`bump-minor-pre-major`). `docs`, `test`, `ci` e `chore` não geram release.

Fluxo:

1. Os PRs entram em `main` com títulos semânticos.
2. O `release.yml` abre (ou atualiza) **um PR de release por componente**, por exemplo `chore(main): release web 0.2.0`, com o CHANGELOG.
3. Ao mergear esse PR, saem a tag `web-v0.2.0`, a GitHub Release e as imagens `ghcr.io/rapadura-br/web:0.2.0` e `:<git-sha>` (só para serviço com Dockerfile).

As versões Python são **dinâmicas** (`__version__` com o marcador `# x-release-please-version`). Assim nenhum `uv.lock` muda num release e o `uv sync --locked` continua passando nos serviços que dependem de contracts.

## Configuração do repositório no GitHub (fazer uma vez)

O repositório ainda precisa destes ajustes, que não estão versionados:

- **Merge:** permitir só squash merge, com "Default commit message" = título do PR.
- **Branch protection em `main`:** exigir PR, `security / gitleaks`, `security / osv`, `commits / pr-title` e os jobs dos workflows por pasta. Os workflows com filtro de caminho não rodam em todo PR, então use um ruleset que exija o check **só quando ele rodar**, ou um job agregador.
- **Actions:** "Allow GitHub Actions to create and approve pull requests", necessário para o release-please.
- **Opcional:** um GitHub App com o token em `RELEASE_TOKEN`, para o CI rodar nos PRs de release.

## Ainda falta (dono)

- O E2E de três serviços (AD-24) entra quando o web subir: Postgres e o serviço sob teste no job `playwright`, marcado com `TODO(E03)`.
- Canário noturno contra o site da Câmara (R-021) e Renovate: E04.
- Ensaio semanal de restauração do `pg_dump`: E04.
- Notificações: hoje são os e-mails padrão do GitHub em falha; Slack quando houver canal.
