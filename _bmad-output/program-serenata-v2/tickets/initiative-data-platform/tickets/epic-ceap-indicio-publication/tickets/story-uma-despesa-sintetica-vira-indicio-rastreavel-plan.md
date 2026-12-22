---
title: "Uma despesa sintética vira Indício rastreável"
type: feature
ticket: 1
created: '2026-12-22'
status: in-review
baseline_revision: 'fd0943a368be38e2ea4e8624f8fd2da168c8d584'
route: full
route_source: pinned
risk: high
review: thorough
review_source: pinned
lenses_ran: []
review_loop_iteration: 0
followup_review_recommended: false
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/collections_ceap/v1/expense.proto, contracts/proto/rapadura/collections_ceap/v1/source_file.proto]
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Traces:** [E02-REQ-01, E02-REQ-04, E02-REQ-05, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-10, E02-REQ-11, E02-REQ-12, E02-REQ-13, E02-REQ-15, E02-REQ-16, E02-REQ-17, E02-REQ-18, E02-REQ-19, E02-REQ-20, E02-REQ-21, E02-REQ-22, E02-REQ-26, E02-REQ-30, E02-REQ-31, E02-REQ-32] [INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13] (OKR-1, OKR-2 e OKR-3 indiretos, sem medição nesta entrega).

**Problem:** O autor ainda não consegue rastrear um Indício até a despesa da Coleta sintética.

**Approach:** Fixar a entrada v1, reconstruir quatro camadas dbt em DuckDB descartável e publicar dois Parquets mínimos. Rota completa pelo risco de atribuição indevida e pela mudança entre projetos.

## Boundaries & Constraints

**Always:** INV-1 fonte e versão, INV-4 excluir sobrenome, INV-6 minimizar dados, INV-9 ferramentas abertas, INV-10 independência, INV-11 contratos versionados, INV-13 código em inglês.

**Never:** Sem CPF real, rede externa, alterações de ingestão, raw, web ou dependências novas. Reservar integridade completa e repetição para 2.2, decisões reais para 2.3 e integração E01 para 2.4.

## I/O & Edge-Case Matrix

| ID | Cenário | Entrada | Saída | Falha |
|---|---|---|---|---|
| E02-REQ-06, E02-REQ-07, E02-REQ-08 | CPF/CNPJ | ASCII com zeros iniciais, espaços, pontos, barras ou hífens | Quando divergir um dos verificadores, deve sair um candidato por despesa elegível | Se válido, mascarado, ausente, vazio, só zeros, tamanho errado ou caracteres estranhos, deve sair zero |
| E02-REQ-11, E02-REQ-13, INV-4 | Atribuição | Direto com evidência e injeções | Quando coexistirem, só o direto fundamentado deve sair em indicios.parquet | Excluir liderança sem cadastro, SURNAME_ONLY e lista vazia |
| E02-REQ-15, E02-REQ-16 | Vetores | Uma, várias e repetidas record_key | Ao permutar ou reconstruir, o id deve permanecer igual ao vetor fixo | Se mudar chave, regra ou político, o id deve mudar |
| E02-REQ-19, INV-11 | Contrato | Com ou sem achados | Ambos os arquivos devem manter tipos, enum textual, lista de structs e nulabilidade do descriptor | Reprovar divergência no CI |

</intent-contract>

## Code Map

- `contracts/python/rapadura_contracts/package.py` — read_latest valida bytes e expõe Package.read_table e manifest_sha256. PackageWriter.commit já controla a ordem de publicação. Manter o Manifest v1 e o padrão vazio.
- `contracts/python/rapadura_contracts/schema.py` — reutilizar arrow_schema. `storage.py` resolve storage_from_uri.
- `services/intelligence/dbt/profiles.yml` — RAPADURA_DBT_DUCKDB_PATH. Preservar parse sem fixture em tests/unit/test_dbt_project.py. Usar apenas bibliotecas instaladas.
- `services/intelligence/pyproject.toml` — pytest com plugin rapadura, mypy estrito, cobertura mínima 80%.

## Tasks & Acceptance

**Execution:**
- [ ] `contracts/proto/rapadura/publication/v1/publication.proto` — criar Politician, Evidence e Indicio conforme Notes e validar com buf.
- [ ] `contracts/python/rapadura_contracts/package.py` e `contracts/python/tests/integration/test_package_writer.py` — aceitar pacotes de entrada, conferir hash original e padrão da ingestão.
- [ ] `services/intelligence/dbt/models/` e `services/intelligence/dbt/macros/indicio_id.sql` — criar testes unitários de documentos, staging, intermediate, regra com meta, refined, fonte vazia de decisões, macro única e testes de dados e vetores em `services/intelligence/dbt/tests/`.
- [ ] `services/intelligence/src/rapadura_intelligence/` — implementar job executável com entrada fixada, build isolado, publicação por descriptor e eventos JSON.
- [ ] `services/intelligence/tests/` — cobrir a matriz com fixtures determinísticas, leitor independente, injeções e reconstrução da origem por despesa e arquivo.
- [ ] `services/intelligence/justfile` e `.github/workflows/intelligence.yml` — gerar descriptor e executar dbt build com testes unitários e de dados na Coleta local.

**Acceptance Criteria:**
- **E02-REQ-01 — Coleta fixada:** QUANDO inicia a primeira rodada, o leitor deve fixar uma única Coleta sintética.
- **E02-REQ-04 — Reconstrução:** O job deve produzir todas as camadas da AD-20 em um banco inicialmente vazio.
- **E02-REQ-05 — Regra versionada:** O modelo deve expor a versão 1 com gravidade LOW nos metadados.
- **E02-REQ-06 — Dígitos incorretos:** QUANDO qualquer verificador diverge, a Regra deve sinalizar cada despesa elegível uma vez.
- **E02-REQ-07 — Documento válido:** SE a pontuação variar sem mudar os dígitos válidos, ENTÃO a Regra deve retornar zero candidatos.
- **E02-REQ-08 — Documento inconclusivo:** SE a entrada for inconclusiva, ENTÃO a Regra deve retornar zero candidatos.
- **E02-REQ-10 — Político:** O produtor deve identificar o cadastro direto com o prefixo `camara:`.
- **E02-REQ-11 — Atribuição:** SE houver apenas sobrenome ou faltar cadastro, ENTÃO o pacote deve omitir o candidato.
- **E02-REQ-12 — Evidência:** O Indício deve apontar para as duas chaves originais da despesa.
- **E02-REQ-13 — Lista vazia:** SE a lista de evidências estiver vazia, ENTÃO o pacote deve omitir o candidato.
- **E02-REQ-15 — Identidade:** A macro deve reproduzir os vetores independentes da AD-19.
- **E02-REQ-16 — Estabilidade:** QUANDO as mesmas chaves chegam em outra ordem, o job deve conservar o identificador.
- **E02-REQ-17 — Conteúdo:** O leitor deve associar o achado ao Político correspondente.
- **E02-REQ-18 — Minimização:** O job deve excluir nomes, documentos pessoais e texto bruto dos Parquets e logs.
- **E02-REQ-19 — Contrato:** O leitor deve reconhecer os mesmos tipos nas saídas com e sem achados.
- **E02-REQ-20 — Linhagem:** O manifesto deve identificar somente a Coleta recebida na primeira rodada.
- **E02-REQ-21 — Publicação:** O escritor deve tornar o run visível apenas após concluir os arquivos.
- **E02-REQ-22 — Primeira publicação:** QUANDO o destino estiver vazio, o job deve publicar a primeira Coleta válida.
- **E02-REQ-26 — Antes da revisão:** SE nunca houve decisões, ENTÃO a inteligência deve processar a Coleta sem inventar uma entrada web.
- **E02-REQ-30 — Sem pendência de nova revisão:** SE faltar decisão, ENTÃO o Indício deve permanecer sem pedido de nova revisão.
- **E02-REQ-31 — Observabilidade:** O job deve identificar a rodada em cada evento.
- **E02-REQ-32 — Verificação:** O CI deve verificar os modelos sem rede externa.

## Implementation Notes

- Ambiente local sem rede. Em cada shell, usar `source /private/tmp/rapadura-e02.Cj1MHk/setup` antes dos comandos para isolar o índice Git e o cache uv e usar as dependências instaladas. Não gravar nada em outro checkout. Não fazer commit, push ou PR durante a implementação. Seguir AGENTS.md, sem ler arquivos ignorados ou editar conteúdo vendorizado, versões ou changelogs. A única extensão em contracts/python é inputs com testes. Não editar o ticket. Registrar divergências de arquitetura aqui.

## Plan Change Log

- 22/12/2026 — O mapeamento da AD-14 grava o nome literal do enum no Parquet. Para manter `LOW`, `DIRECT_ID` e `SURNAME_ONLY` conforme a decisão do ticket e a AD-17, o proto dispensa `ENUM_VALUE_PREFIX` só nesses três valores. O restante do lint STANDARD permanece ativo.
- 22/12/2026 — O lock de inteligência não inclui `structlog` nem `pydantic-settings`. Como a história veda novas dependências, o job usa a biblioteca padrão para emitir JSON e obter `RAPADURA_STORAGE_URI`. A validação da URI usa `storage_from_uri` do contrato.

## Review Triage Log

Pass 1 (2026-12-22): the Codex thorough review stopped at its usage limit before any finding. Claude (Amelia) read the diff instead: publication proto, PackageWriter inputs, job, dbt rule, id macro and data tests. No blocking finding. Notes for later stories: the data test requires `needs_rereview = false`, which S4 must relax once decisions exist; documents with all digits equal pass the check digits and give no Indício (a false negative, accepted for LOW in v1).

Pass 2 (2026-12-22, Claude code-reviewer subagent): no high or medium finding; the check digits matched a Python reference on 20,000 documents.

| Finding | Route | Evidence |
|---|---|---|
| Alphanumeric CNPJ (issued since July 2026) never enters the Rule | defer | Treated as inconclusive, which REQ-08 allows. A later Rule version adds it |
| CPF with all digits equal passes the check digits | defer | False negative, accepted for LOW in v1 |
| `|` and `,` separators in the Indício id are not escaped | defer | Keys are `ceap:<hex>:<n>` and ids `camara:<n>`, so no collision today; changing the macro needs new AD-19 vectors |
| Two decisions for one Indício would duplicate it | patch | `max(rule_version)` per `indicio_id` before the join |
| No test for a failure in the dbt stage | patch | New test: a failing data test returns the document; exit 1, stage `build`, no `_LATEST`, no document in the logs |

## Design Notes

Usar somente os campos da decisão de 22/12 no [ticket](story-uma-despesa-sintetica-vira-indicio-rastreavel.md). A regra ceap_invalid_supplier_document declara os três metadados em meta. A macro ordena por bytes sem deduplicar e calcula SHA-256 minúsculo de rule_id|politician_id|chaves separadas por vírgula. Reutilizar o escritor para preservar a ordem Parquets, manifesto, ponteiro. O hash da entrada vem dos bytes lidos. Isolar logs e artefatos dbt por rodada.

## Verification

- `just contracts::ci` deve aprovar lint, geração e testes Python e TS.
- `just intelligence::ci` deve aprovar análise estática, dbt build offline e testes com cobertura de pelo menos 80%.
- `just contracts::proto-breaking` deve confirmar compatibilidade com origin/main.
- Conferir com DuckDB os dois Parquets, a despesa e seu arquivo, a ausência de dados pessoais e os eventos JSON com duração final.
