---
title: 'A inteligência pode ler o lote de decisões'
type: feature
ticket: '2'
created: '2026-12-24'
status: built
baseline_revision: 'a54521fa3f075b8159ecadf57c62fe59eb30878a'
route: full
risk: high
---

# Plano: a inteligência pode ler o lote de decisões

**Requisitos:** E03-REQ-13 a E03-REQ-18. **Desenho:** AD-34, AD-38, AD-39 e AD-40 do E03; AD-15, AD-18 e AD-30 da fundação.

## Tarefas

- [x] `contracts/ts/` -- gravador de pacotes, gravação em `file://` e leitura e gravação em `s3://` -- E03-REQ-16
- [x] `services/web/drizzle/`, `app/server/db/exports.ts` -- `review_exports` e leitura do histórico num só instante -- E03-REQ-13, 14, 17
- [x] `app/server/jobs/`, `scripts/export-decisions.ts` -- validação, Parquet e comando -- E03-REQ-15, 18
- [x] `contracts/testdata/web_review_decisions/` -- pacotes do web lidos pela biblioteca Python -- P0-003

## Decisões de implementação

- O web valida as mesmas regras do consumidor antes de gravar. Uma decisão de versão maior que a publicada para a mesma Regra recusa o lote. Regra que saiu da publicação não tem com o que comparar e passa.
- `review_exports` é gravada depois do `_LATEST`. Se essa gravação falhar, o próximo comando repete o mesmo conteúdo em outro run.
- A janela de 15 minutos conta do início do último export.
- Zero decisões não gera pacote. O caso de zero linhas existe só como amostra de contrato.
- O passo `gen` cria `contracts/gen/ts/node_modules`, um atalho para as dependências de `contracts/ts`. Sem ele, o Node não carregava o pacote de contratos fora do Vitest.
- Dependências novas: `@aws-sdk/client-s3` (Apache-2.0) e `@duckdb/node-api` (MIT).

## Verificação

- `just contracts::ci`, `just web::ci`, `just web::test-api`, `just web::test-e2e`
