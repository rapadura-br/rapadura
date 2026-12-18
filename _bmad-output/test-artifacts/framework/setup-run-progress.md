---
run_id: '20261218T142953Z-34d1'
recovery_decision: 'fresh'
workflowStatus: 'completed'
setup_scope: 'both'
setup_operation: 'create'
setup_entry: 'bmad-tea'
ci_scope_answered: true
ci_scope_defaulted: false
framework_first_accepted: true
framework_reused: false
ci_platform: 'github-actions'
pipeline_action: 'create'
pipeline_target:
  - '.github/workflows/_python-service.yml'
  - '.github/workflows/contracts.yml'
  - '.github/workflows/ingestion.yml'
  - '.github/workflows/intelligence.yml'
  - '.github/workflows/web.yml'
  - '.github/workflows/security.yml'
  - '.github/workflows/commits.yml'
  - '.github/workflows/release.yml'
active_phase: 'ci'
setup_parallel_started: false
parallel_workers: {}
phase_status:
  framework: 'completed'
  ci: 'completed'
phase_position:
  framework: 'canonical-completion'
  ci: 'canonical-completion'
phase_targets:
  framework: ['justfile', 'contracts/', 'services/', 'infra/compose.test.yaml', 'fixtures/', '.tea/', '.claude/']
  ci: ['.github/workflows/', 'release-please-config.json', '.release-please-manifest.json', '.pre-commit-config.yaml']
validation_reports: {}
edit_requests: {}
edit_applied: {}
phase_checkpoints:
  framework: '_bmad-output/test-artifacts/framework/framework-setup-progress.md'
  ci: '_bmad-output/test-artifacts/ci/ci-pipeline-progress.md'
contract:
  stack: 'fullstack'
  languages: ['python', 'typescript']
  layout: 'monorepo AD-13: contracts/{python,ts,proto}, services/{ingestion,intelligence,web}; greenfield walking skeleton (user choice 2026-12-18)'
  frameworks:
    python: ['pytest 9', 'hypothesis', 'pytest-cov', 'pytest-xdist', 'dbt unit tests (intelligence)']
    typescript: ['vitest 5', '@playwright/test 1.66', '@seontechnologies/playwright-utils 4.7']
  test_surfaces:
    contracts_python: ['unit', 'contract']
    contracts_ts: ['unit']
    ingestion: ['unit', 'integration(s3)']
    intelligence: ['unit', 'dbt-parse', 'dbt-unit (when models exist)']
    web: ['unit(vitest)', 'api(playwright, no browser)', 'e2e(playwright chromium)']
  toolchain:
    python: '3.15 (contracts, ingestion); 3.14 (intelligence: dbt-core 1.12.8 has no 3.15 build, verified 2026-12-18)'
    node: '26.15.1 LTS'
    pnpm: '12.30.1'
    uv: '0.13.x'
    just: '1.59.0'
    buf: '1.76.0 (npm @bufbuild/buf, pinned in contracts/ts lockfile)'
    postgres: '19 (test container)'
    s3_local: 'versity/versitygw:v1.12.0 (If-None-Match:* verified 2026-12-18; SeaweedFS also passes; MinIO image unavailable)'
  package_managers: ['uv (one uv.lock per Python project)', 'pnpm workspace (root pnpm-lock.yaml)']
  install_commands: ['just setup']
  config_paths:
    - 'contracts/python/pyproject.toml'
    - 'services/ingestion/pyproject.toml'
    - 'services/intelligence/pyproject.toml'
    - 'services/intelligence/dbt/dbt_project.yml'
    - 'contracts/ts/vitest.config.ts'
    - 'services/web/vitest.config.ts'
    - 'services/web/playwright.config.ts'
    - 'contracts/buf.yaml'
  test_dirs: ['contracts/python/tests', 'contracts/ts/tests', 'services/ingestion/tests', 'services/intelligence/tests', 'services/web/tests']
  test_commands: ['just test', 'just <service>::test']
  ci_test_commands: ['just <service>::ci']
  service_commands: ['docker compose -f infra/compose.test.yaml up -d --wait s3']
  artifact_paths: ['**/test-results/', 'services/web/playwright-report/', '**/coverage/']
  coverage_gate: '80% line coverage on Python cores and services/web/app/server'
  ci_platform: 'github-actions'
  pipeline_action: 'create'
  versioning:
    convention: 'Conventional Commits 1.0 (PR title lint + commit-msg hook)'
    tool: 'release-please (googleapis/release-please-action v5)'
    model: 'per component: contracts, ingestion, intelligence, web; tags <component>-v<semver>'
    uv_lock_sync: 'dynamic Python versions in __init__.py (x-release-please-version); no uv.lock changes on release (verified 2026-12-18)'
  dependency_decisions:
    playwright_utils: 'accepted (flag true; package added to services/web)'
    pactjs_utils: 'not-relevant (relevance gate closed: contracts are Parquet files, no HTTP consumer-provider boundary; test design accepted trade-off)'
  integration_flags:
    tea_use_playwright_utils: true
    tea_use_pactjs_utils: true
    tea_pact_mcp: 'mcp'
  pact_relevant: false
  execution_mode: 'sequential (auto; subagents not launched without explicit user request)'
activation_completed: ['framework', 'ci']
hooks_started: []
hooks_completed: []
hook_results:
  ci.on_complete: 'skipped (empty)'
  framework.on_complete: 'skipped (empty)'
hook_instructions: {}
lastSaved: '2026-12-18T15:03:05Z'
---

# Shared Setup Progress — INIT-01 Rapadura

Run `both`/`create` iniciado pelo Murat em 2026-12-18. Repositório greenfield: o autor escolheu um esqueleto mínimo (manifestos, configs de teste, fixtures e testes-sentinela, sem código de produto). Versionamento por componente com release-please e Conventional Commits.

Hooks de ativação: nenhum configurado (listas vazias em `customize.toml`; sem overrides em `_bmad/custom/`).
