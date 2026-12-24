# Rapadura — root task runner (AD-13).
# Every service exposes the same verbs; `just <service>::<verb>` runs one of them.

set dotenv-load := false

mod contracts 'contracts'
mod ingestion 'services/ingestion'
mod intelligence 'services/intelligence'
mod web 'services/web'

compose_test := "docker compose -f infra/compose.test.yaml"

default:
    @just --list --list-submodules

# Install every toolchain dependency (uv envs, pnpm workspace, git hooks).
setup:
    pnpm install --frozen-lockfile
    just contracts::setup
    just ingestion::setup
    just intelligence::setup
    pre-commit install --install-hooks --hook-type pre-commit --hook-type commit-msg

# Start the local test dependencies (S3 emulator; the web tests start `postgres` themselves).
services-up *names="s3":
    {{compose_test}} up -d --wait {{names}}

services-down:
    {{compose_test}} down -v

# Generate proto artifacts (descriptor set + TypeScript) into contracts/gen (AD-14).
gen:
    just contracts::gen

lint:
    just contracts::lint
    just ingestion::lint
    just intelligence::lint
    just web::lint

# Full local suite. Integration tests that need S3 start it first.
test: services-up
    just contracts::test
    just ingestion::test
    just intelligence::test
    just web::test
    just test-tooling

# Tests for the CI helper scripts themselves (e.g. the OSV severity gate).
test-tooling:
    uv run --no-project --python 3.15 --with pytest==9.2.0 pytest -q scripts/ci/tests

# Placeholders owned by E01/E04: kept so the verb exists from day one (AD-13).
dev:
    @echo "dev: not implemented yet (E01 creates the first runnable service)" && exit 1

run-pipeline:
    @echo "run-pipeline: not implemented yet (E01-E03 wire ingestion -> intelligence -> web loader)" && exit 1
