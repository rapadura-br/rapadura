---
title: 'A repetição e a falha preservam a última publicação'
type: feature
ticket: 2
created: '2026-12-22'
status: built
baseline_revision: '535a6d8b3f673b49ce94996df6e76d6716fe86ee'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
followup_review_recommended: true
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/collections_ceap/v1/expense.proto, contracts/proto/rapadura/collections_ceap/v1/source_file.proto]
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Traces:** E02-REQ-02, E02-REQ-03, E02-REQ-14, E02-REQ-20, E02-REQ-21, E02-REQ-22, E02-REQ-23, E02-REQ-24, E02-REQ-25. INV-1, INV-10, INV-11, INV-13. OKR-1, OKR-2 e OKR-3 indiretos.

**Problem:** A repetição cria outra publicação e uma Coleta incompleta pode gerar Indício sem origem verificável.

**Approach:** Validar a Coleta fixada antes da comparação com a publicação anterior e validar as evidências antes de publicar. Rota completa pelo risco de perda e pelos testes de integração em dois armazenamentos, acima de cem linhas.

## Boundaries & Constraints

**Always:** INV-1 fonte e versão, INV-10 independência, INV-11 contratos versionados, INV-13 código em inglês. Regra v1 fixa, file:// e S3 local.

**Never:** Não mudar proto, ingestão, TS, identidade, Regra ou raw. Decisões e mudança isolada de versão ficam em 2.3. Entrada real do E01 fica em 2.4.

## I/O & Edge-Case Matrix

| ID | Cenário | Entrada | Resultado | Falha |
|---|---|---|---|---|
| E02-REQ-02, E02-REQ-03 | Inclusive repetição | Falta no manifesto ou no armazenamento de cada Parquet obrigatório | Se faltar, o job deve sair com 1 antes do dbt | Sem escrita |
| E02-REQ-03 | Mutação isolada | Manifesto ausente, produtor, dataset, versão, run, mensagem, schema físico ou hash divergente | Se a entrada for inválida, o job deve recusar antes da comparação | 1 sem publicação |
| E02-REQ-14, INV-1 | Origem | Evidência órfã, ambígua ou de outro Político | Se não resolver uma despesa do mesmo cadastro e seu arquivo único, a rodada deve falhar | 1 sem troca |
| E02-REQ-20 | Troca A para B após resolução | JSON de A com espaços | Quando o ponteiro mudar, inputs deve citar apenas produtor, dataset, run e hash dos bytes originais de A | B só na próxima execução |
| E02-REQ-21, E02-REQ-25 | Estreia e atualização | Erro no dbt, após Parquets ou antes de trocar o ponteiro | Se falhar, o job deve sair com 1 | Ponteiro ausente ou intacto |
| E02-REQ-22 | Sem entrada | Sem publicação | Se faltar a Coleta, o job deve sair com 1 | Nenhuma saída |
| E02-REQ-23 | A repetida | Mesmo run íntegro | Quando A se repetir, o job deve sair com 0 sem escrita | Hash de manifesto alterado no mesmo run deve resultar em 1 |
| E02-REQ-24 | B substitui A | Nova Coleta | Quando B chegar, deve haver novo run com B | Preservar A |

</intent-contract>

## Code Map

- `contracts/python/rapadura_contracts/package.py` — read_latest verifica identidade e hashes listados. Package.manifest_sha256 preserva os bytes. PackageWriter.commit já ordena manifesto e ponteiro. Manter leitura genérica de amostras parciais por tipo no E01.
- `contracts/python/rapadura_contracts/storage.py` — injetar falhas em put_if_absent e write. FileStorage usa troca atômica.
- `services/intelligence/tests/integration/test_publication.py` — reutilizar inspect_publication e cópia privada dbt. Ajustar expectativa de leitura do destino.

## Tasks & Acceptance

**Execution:**
- [x] `contracts/python/rapadura_contracts/package.py` e `contracts/python/tests/integration/test_package_reader.py` — validar arquivos obrigatórios por consumidor, pares caminho/mensagem únicos e schemas derivados do descriptor. Testar manifesto e arquivos inválidos.
- [x] `services/intelligence/src/rapadura_intelligence/job.py` — validar Coleta e última saída, distinguir ausência de ponteiro do destino de corrupção, comparar inputs antes do build, preservar logs sem dados pessoais.
- [x] `services/intelligence/src/rapadura_intelligence/build.py`, `services/intelligence/dbt/models/sources.yml` e `services/intelligence/dbt/tests/` — carregar source_files da mesma entrada e conferir cada referência com as duas tabelas fixadas.
- [x] `services/intelligence/tests/integration/conftest.py` e `services/intelligence/tests/integration/` — cobrir matriz e casos P0-001 e P1-002 com fixed_clock, hex_source e s3_bucket. Conferir objetos, ponteiros, chamadas e recuperação em outro processo.
- [x] `.github/workflows/intelligence.yml` — habilitar emulador no CI.

**Acceptance Criteria:**
- E02-REQ-22 — Quando chegar A válida sem saída anterior, o leitor deve ver a primeira publicação.
- E02-REQ-21 — Quando sobrarem runs parciais, o leitor deve resolver apenas o run confirmado por _LATEST.
- E02-REQ-25 — Quando outro processo repetir a rodada após erro de escrita, deve publicar a entrada pendente.
- INV-10, INV-11, INV-13 — Em execução isolada, o job deve consumir apenas pacotes versionados e manter todo o código em inglês.

## Implementation Notes

- Ambiente local sem rede. Antes de cada comando usar `source /private/tmp/e02s2.6ffVLmLM/setup` para usar os metadados Git temporários da mesma branch e o cache uv offline, conforme o precedente de S1. O sandbox impede gravar no Git compartilhado. O agente principal fará o commit após a revisão. Não fazer push nem abrir PR. Seguir AGENTS.md. Nunca ler arquivos ignorados ou .env*, nem editar o ticket ou arquivos vendorizados. Consultar código via git ls-files. Usar just para as verificações. S3 local sem resposta na porta 7070, deixar o plugin pular esses testes.

- O job exige os dois tipos de entrada e os dois de saída. Somente ausência do ponteiro de saída permite estreia. Um run repetido com bytes de manifesto diferentes é recusado porque o run é imutável.
- A prova de recuperação abre outro interpretador com relógio e sufixo das fixtures. O limite local de 90 segundos interrompeu um dbt válido sob carga. Retirado o limite do teste, o job de CI continua com limite próprio.
- Os caches locais do uv e do pnpm permitiram instalar as dependências com os locks originais. O Git temporário usa a mesma base, branch e diretório de trabalho. O sandbox recusou a criação de index.lock no Git compartilhado. O commit fica disponível em bundle local e os arquivos modificados permanecem no worktree.

## Plan Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- verdicts: 2 findings — high 1, medium 1, low 0, false 0, maybe-false 0
- findings:
  - `[high]` `[patch]` A validação universal de schema impedia migrar pacotes sem content_sha256. A ingestão lê a versão anterior em _previous_source_files antes de regravá-la. Restringimos o schema atual às mensagens exigidas pelo consumidor e comprovamos a migração com first_seen_run_id preservado.
  - `[medium]` `[patch]` Um run malformado mas coerente entre ponteiro, pasta e manifesto passava na estreia e bloqueava as rodadas seguintes. Agora o mesmo padrão de run vale antes da comparação e na linhagem anterior. A regressão comprova saída 1 sem consultar o destino ou escrever.


Pass by Claude (Amelia), 2026-12-22, after Codex built the story:

| Finding | Route | Evidence |
|---|---|---|
| The strict schema check refuses any package written before an optional field is added (AD-14), so the job would fail on every run after E03 S3 extends `publication.v1`, and would never write a new publication to recover | patch | `_schema_fits`: same types where both sides have a field, nullable where only one has it. Tests for six schema pairs and for a replay over a publication with an extra optional field |
| A new intelligence version skips publishing when the collection did not change, so new Rule code never reaches the profile | patch | The replay check compares `producerVersion` with `__version__`. Test: version 0.2.0 publishes a new run from the same collection |
| Codex could not commit (sandbox) and ran without the S3 server | — | Claude committed the worktree and ran every check with the local S3: intelligence 85 passed (93.86%), contracts 108, ingestion 201, proto-breaking clean |

## Design Notes

Concentrar verificação física no protocolo Python para evitar duplicação no job. Contar correspondências antes de verificar o cadastro. A decisão do ticket sobre origem inválida prevalece sobre a linha em aberto da tabela. A versão da Regra após saída vazia e o formato de decisões continuam em aberto para 2.3.

## Verification

- `just intelligence::ci` — lint, tipos, dbt, matriz e cobertura mínima de 80%.
- `just contracts::ci` — geração, lint e testes Python e TS, cobertura Python mínima de 80%.
- `just contracts::proto-breaking` — compatibilidade com origin/main. Sem resposta do S3 local, registrar os testes pulados.

## Auto Run Result

Status: built

O job fixa e valida a Coleta, encerra a repetição íntegra sem escrita e publica uma troca de entrada somente após conferir as origens. Uma rodada interrompida deixa o último ponteiro intacto.

### Arquivos alterados

- `contracts/python/rapadura_contracts/package.py` — confere identidade dos arquivos, metadados e schemas exigidos.
- `contracts/python/tests/integration/test_package_reader.py` — cobre mutações e leitura de schema legado.
- `services/intelligence/src/rapadura_intelligence/job.py` — valida a entrada e compara a última publicação.
- `services/intelligence/src/rapadura_intelligence/build.py` — carrega as chaves dos arquivos da Coleta fixada.
- `services/intelligence/dbt/models/sources.yml` — declara source_files.
- `services/intelligence/dbt/tests/evidence_origin.sql` — confere cada evidência, arquivo e Político.
- `services/intelligence/tests/integration/conftest.py` — isola o projeto dbt e parametriza o armazenamento.
- `services/intelligence/tests/integration/test_publication.py` — inspeciona os pacotes nos dois armazenamentos.
- `services/intelligence/tests/integration/test_replay.py` — cobre repetição, corrupção, troca de entrada, falhas e recuperação.
- `.github/workflows/intelligence.yml` — habilita S3 no CI.
- Este plano registra decisões, revisão e resultados.

### Verificação e riscos

- Revisão rápida com duas correções, uma alta e uma média. Nenhum achado rejeitado ou adiado. Recomenda-se revisão de acompanhamento para confirmar no S3 a recuperação e a compatibilidade da leitura dos pacotes anteriores.
- `just intelligence::ci` passou com 47 testes e 93,64% de cobertura. As oito linhas da matriz passaram em file://. test_damaged_replay cobre integridade e completude, test_pin_replay_and_replace cobre estreia, linhagem, repetição e troca, test_failed_run_is_invisible cobre falhas e recuperação e test_unverifiable_evidence_aborts_publication cobre origem.
- `just contracts::ci` passou com 98 testes Python, cobertura de 89,50% e um teste TypeScript. `just contracts::proto-breaking` passou contra origin/main.
- O servidor local não respondeu na porta 7070. O plugin pulou 34 testes de inteligência e quatro de contratos. A equivalência no S3 aguarda execução em ambiente com o emulador.
- Verificação adicional `just ingestion::ci` bloqueada na criação do servidor HTTP local. O sandbox negou socket.bind em 99 preparações de teste. Passaram 101 testes e um foi pulado. Em execução complementar, os 37 casos de resiliência em file:// passaram com transporte HTTP simulado fora do repositório, inclusive a migração anterior à AD-30.
