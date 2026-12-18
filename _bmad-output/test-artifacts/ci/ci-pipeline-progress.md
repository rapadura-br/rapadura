---
run_id: '20261218T142953Z-34d1'
setup_scope: 'both'
setup_operation: 'create'
workflowStatus: 'completed'
stepsCompleted: ['step-01-preflight', 'step-02-generate-pipeline', 'step-03-configure-quality-gates', 'step-04-validate-and-summary']
lastStep: 'step-04-validate-and-summary'
lastSaved: '2026-12-18T15:03:05Z'
hooks_started: []
hooks_completed: []
---

# CI Pipeline Progress — INIT-01 Rapadura

## Step 1 — Preflight

- Git: worktree ok, remote `origin = git@github.com:rapadura-br/rapadura.git`.
- Stack: `fullstack`, contrato congelado (framework gerado nesta run).
- Framework: presente, com os testes locais verdes (ver framework-setup-progress.md).
- Plataforma: `github-actions` (detectada pelo remote; `ci_platform = auto`).
- Ambiente: `.nvmrc` 26, `.python-version` por projeto, `pnpm-lock.yaml` e um `uv.lock` por projeto Python.
- Flags TEA: playwright-utils ligada (burn-in via `runBurnIn`); Pact não relevante, então sem stage de contrato Pact; `pact_mcp_reachable` não testado, porque o gate de relevância está fechado.
- Alvo: criar workflows por pasta (AD-24 e layout do arch-spine) em vez do `test.yml` único do template, mais segurança, commits e release.

## Step 2 — Pipelines (GitHub Actions)

- Reutilizáveis: `_python-service.yml` (uv, `just ci`, S3 via `infra/compose.test.yaml`, build da imagem quando existir Dockerfile) e `_node-package.yml` (pnpm, Biome, tsc, Vitest).
- Por pasta (AD-24): `contracts.yml` (buf lint, buf breaking contra `origin/main`, codegen), `ingestion.yml`, `intelligence.yml` e `web.yml` (unit, Playwright `api` 1 shard e `e2e` 2 shards, burn-in em PR, imagem). `contracts/**` está no filtro de todos os consumidores (B-4).
- `security.yml`: gitleaks em contêiner (a action exige licença para org), OSV em contêiner com gate de severidade, testes dos gates, noturno.
- `commits.yml`: título do PR em Conventional Commits (trigger `pull_request`, sem `pull_request_target`).
- `release.yml`: release-please (um PR por componente) e push no GHCR de `:<versão>` e `:<sha>`.
- Segurança: actions fixadas por SHA, `persist-credentials: false`, permissões mínimas por job, inputs só via `env:`.

## Step 3 — Quality gates

- Burn-in: `runBurnIn` (playwright-utils) nos specs alterados, 5× sem retry, só em PR.
- Pass rate: qualquer falha bloqueia, mais rígido que P0 100% / P1 ≥ 95%.
- Cobertura ≥ 80% (pytest `fail_under` e Vitest `thresholds`).
- Reconciliação de contagem no Playwright (`junit_reconcile.py`).
- OSV com CVSS ≥ 7.0 ou sem score bloqueia (`osv_gate.py`); gitleaks bloqueia.
- Notificações: e-mail padrão do GitHub; Slack fica para quando houver canal.
- Planos de avaliação (`ci/evaluation-ci-plan.json`): nenhum, então o step 03b não se aplica.

## Step 4 — Validação

- `actionlint` 1.7.12: 0 erros. `zizmor` 1.33.1: 0 achados altos ou médios; os 5 baixos são sugestões de sintaxe para `uses: ./...`.
- Comandos dos jobs rodados localmente com `CI=true` e o S3 real: contracts/python 23, ingestion 3 (+2 skip E01), intelligence 6, contracts/ts 1, web 10, gates 9. Todos exit 0.
- Playwright por shard (`api 1/1`, `e2e 1/2`, `e2e 2/2`): exit 0 e reconciliação ok.
- Provas semeadas: `buf breaking` acusa campo removido (exit 100); o gate do OSV bloqueia 7.0, 9.8 e sem score; `commit-msg` rejeita "Added stuff".
- Config e manifest do release-please válidos contra o schema oficial; updaters `generic` e `json` testados nos arquivos reais.
- pre-commit: todos os hooks passam nos arquivos novos.

Correções feitas na validação:

- O plugin pytest saiu de `rapadura_contracts.testing` para o pacote de topo `rapadura_testing`. Carregar o plugin importava o produto antes do coverage, o que zerava a medição.
- `buf` passou a ser chamado pelo caminho a partir de `contracts/`, e não por `pnpm --dir ts exec` (cwd errado). `mkdir -p gen` antes do build.
- Fixers do pre-commit excluídos de `.agents/`, `.claude/skills/`, `_bmad/` e `_bmad-output/`. Uma primeira execução alterou espaço em branco em 6 arquivos vendorizados; a reversão está pendente de aprovação do autor.
