---
title: 'A Coleta do E01 chega à publicação'
type: feature
ticket: 4
created: '2026-12-23'
status: built
baseline_revision: '837a2deb3b80b3dd3cb4704afee1a36709568a59'
route: full
route_source: pinned
risk: high
review: thorough
review_source: pinned
lenses_ran: []
review_loop_iteration: 0
followup_review_recommended: false
context: [_bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, fixtures/ceap/README.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/collections_ceap/v1/expense.proto, contracts/proto/rapadura/collections_ceap/v1/source_file.proto]
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Traces:** E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10, E02-REQ-11, E02-REQ-12, E02-REQ-14, E02-REQ-15, E02-REQ-16, E02-REQ-19, E02-REQ-20, E02-REQ-32. INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13. OKR-1, OKR-2 e OKR-3 indiretos.

**Problem:** A Coleta artesanal da S1 não detecta divergências com o produtor após o PR #15. Uma troca de cadastro atribuiria uma despesa à pessoa errada.

**Approach:** Gerar Coletas pelo ponto de entrada do E01 em subprocesso e auditar a saída do job da S3. Rota completa solicitada pelo risco de atribuição e pela integração entre ambientes.

## Boundaries & Constraints

**Always:** INV-1 fonte e versão, INV-4 somente cadastro direto, INV-6 minimização, INV-9 ferramentas abertas, INV-10 isolamento, INV-11 contratos versionados, INV-13 código em inglês.

**Never:** Sem mudar ingestão, contratos, versões, dependências, regras ou arquivos CSV originais. Sem CPF real, rede, leitura de raw pelo E02, web, push ou PR. Respeitar AGENTS.md, ignorados e áreas vendorizadas.

## I/O & Edge-Case Matrix

| ID | Cenário | Entrada | Saída observável | Falha |
|---|---|---|---|---|
| E02-REQ-01, E02-REQ-20 | Linhagem | Coleta íntegra | Quando o E01 publicar, inputs deve identificar o run fixado e o SHA-256 dos bytes originais | Recusar divergência |
| E02-REQ-02, E02-REQ-03 | Integridade | Cada Parquet ausente ou alterado | Se faltar ou divergir um arquivo, o job deve sair com 1 na leitura | Sem publicação |
| E02-REQ-06, E02-REQ-09 | Mesmo fornecedor | Duas despesas, líquido com ambos os sinais e legislatura presente ou nula | Em cada variante, devem sair exatamente dois Indícios diretos | Sem duplicação |
| E02-REQ-07, E02-REQ-08 | Controles | Válido com pontuação irregular e mascarado com cadastro | Se o documento for válido ou inconclusivo, a publicação deve omitir a linha | Sem exposição |
| E02-REQ-10, E02-REQ-11, INV-4 | Autoria | Dois cadastros e liderança com documento inválido | Cada achado deve citar camara:<cadastro> da própria linha | Excluir liderança |
| E02-REQ-12, E02-REQ-14, INV-1 | Evidência | Cada referência | Cada par de chaves opacas deve resolver exatamente uma Expense do mesmo cadastro e um SourceFile com a URL do ZIP correto | Sem consultar raw |
| E02-REQ-15, E02-REQ-16 | P0-005 | Repetições com mesmo document_id e novo run | Quando as chaves persistirem, os ids distintos devem repetir os vetores AD-19 | Sem colapsar ocorrências |
| E02-REQ-19, INV-6, INV-11 | P0-003 | Dois Parquets de publicação | Ambos devem corresponder ao descriptor v1 | Nenhum documento nas saídas ou logs |
| E02-REQ-32, INV-9, INV-10 | CI | ZIPs locais | O job deve passar pelo dbt build sem serviço externo | Sem importar outro serviço |

</intent-contract>

## Code Map

- `services/ingestion/src/rapadura_ingestion/__main__.py` fornece main(clock, hex_source, fetch) por argumentos nomeados. Em job.py, só mudar a ordem não produz novo run. Alterar líquido ou legislatura muda o conteúdo sem mudar a chave. Settings lê RAPADURA_CEAP_YEARS e RAPADURA_CEAP_BASE_URL.
- `services/intelligence/tests/integration/conftest.py` fornece run_job. O plugin rapadura fornece ceap_fixture_dir, storage_uri, fixed_clock, hex_source e rng. Usar FileStorage na raiz temporária. Em `test_publication.py`, inspect_publication já verifica linhagem, hashes, schemas e junção DuckDB. Complementar com URL, unicidade e autoria independentes.
- `services/intelligence/src/rapadura_intelligence/job.py` fixa, valida e publica. build.py executa dbt isolado. Manter testes S1 a S3 e a macro única. O workflow reutilizável instala só o projeto selecionado.

## Tasks & Acceptance

**Execution:**
- [ ] `fixtures/ceap/build_collection.py` — adaptar os CSVs em memória, compactar e chamar main no Python do E01, isolando configurações e dados em armazenamento temporário. Usar cadastros e nomes sintéticos, máscara da fábrica e controles da fixture.
- [ ] `services/intelligence/tests/integration/test_e01_collection.py` — invocar o adaptador via uv offline no diretório de ingestão, executar run_job e cobrir a matriz. Provar a reconstrução inclusive com duas ocorrências idênticas em cenário separado. Conferir vetor independente, logs e acessos ao storage.
- [ ] `services/intelligence/justfile` e `.github/workflows/intelligence.yml` — preparar ambiente bloqueado do produtor antes da suíte de CI e incluir mudanças do produtor nos gatilhos. Em `fixtures/ceap/README.md`, documentar execução e cenários.

**Acceptance Criteria:**
- INV-13 — O diff deve manter código, identificadores e comentários de código em inglês.
- INV-10, INV-11 — A análise estática P2-001 deve encontrar zero imports entre serviços.
- OKR-1, OKR-2, OKR-3 — A entrega deve habilitar a leitura do pacote pelo E03 sem medir conversão nesta onda.

## Implementation Notes

- Seguir AGENTS.md e docs/testing.md. Não ler arquivos ignorados, .env*, credenciais nem data/. Não editar .agents/, .claude/, _bmad/, versões, changelogs ou ticket. Nenhuma mudança em services/ingestion. Não fazer commit. Usar just, redirecionar logs ao diretório temporário e registrar resultados aqui. O sandbox impede socket.bind no CI de ingestion e o S3 local já falhou na sondagem, o autor rodará S3. O agente principal repetirá as quatro verificações e a auditoria.

## Plan Change Log

## Review Triage Log

### 2026-12-23 — Revisão do Codex (interrompida) e fechamento pelo Claude

O Codex atingiu o limite de uso no meio da revisão completa; os achados abaixo vêm da última mensagem dele, e o Claude aplicou as correções.

- `[medium]` `[patch]` A liderança de controle não tinha `nuDeputadoId`, então a exclusão podia vir desse campo e não da falta de cadastro. Agora a linha traz `9099` e continua fora dos achados.
- `[medium]` `[patch]` O teste de repetição aceitava qualquer conjunto de um só `document_id`, inclusive vazio. Agora exige `{"700"}` em toda linha elegível.
- `[medium]` `[patch]` Faltavam dois cadastros com o mesmo fornecedor no mesmo ZIP (risco de troca de autoria, Notes da história). O cenário sem repetição agora tem `002` e `001` em 2024, e a auditoria confere cadastro, linha e URL de cada um dos três achados.
- `[low]` `[reject]` Ampliar a busca por documentos reformatados nos logs: a checagem já cobre o formato publicado e só dígitos; a máscara não tem forma só de dígitos. Sem mudança.

## Design Notes

Subprocesso de teste com o Python 3.15 da ingestão e chamada direta à função pública do CLI para injetar fetch e tempo. O Python 3.14 da inteligência recebe apenas o pacote. A execução reproduz mudanças no produtor sem manter binários. Reaproveitar o leitor da S1 em vez de repetir validações. A linha 3 de 2023 já tem CNPJ inválido, mas não tem cadastro. A duplicata de 2024 também precisa de cadastro para exercitar a Regra. Substituir dados identificadores sem modificar a fixture original.

## Verification

- `just intelligence::test -k e01` para a nova matriz. Conferir manualmente com segundo leitor os cadastros e URLs de dois achados e revisar imports.
- `just contracts::ci`, `just intelligence::ci`, `just ingestion::ci` para lint, tipos, testes, regressões e cobertura ≥ 80%. `just contracts::proto-breaking` para compatibilidade com origin/main.
- Ambiente sem rede. Usar UV_OFFLINE=1, UV_CACHE_DIR=/private/tmp/rapadura-s4.AkBMTfZz/uv e PYTEST_XDIST_AUTO_NUM_WORKERS=4. localhost:7070 inacessível, registrar limitação de S3. Git bloqueia index.lock, deixar mudanças no worktree.


## Auto Run Result

Status: built

- **Resumo:** a inteligência roda sobre um pacote `collections_ceap/v1` produzido pelo código real da ingestão do E01, chamado em subprocesso com o Python e o ambiente da ingestão (`fixtures/ceap/build_collection.py`). Nenhum import entre serviços (P2-001). A auditoria resolve cada evidência em exatamente uma Expense, o SourceFile e a URL do ZIP sem ler o raw, compara ids entre reconstruções e confere schemas, linhagem e integridade do pacote.
- **Arquivos:** `fixtures/ceap/build_collection.py` (novo), `fixtures/ceap/README.md`, `services/intelligence/tests/integration/test_e01_collection.py` (novo), `services/intelligence/justfile` (`prepare-collection`), `.github/workflows/intelligence.yml` (gatilho também em `services/ingestion/**`).
- **Verificação (Claude, S3 local):** `just contracts::ci` 109 Python (97,47%) e 53 TS; `just intelligence::ci` 188 passaram (94,74%); `just ingestion::ci` 220 passaram (98,91%); `just contracts::proto-breaking` limpo.
- **Riscos residuais:** o CI do GitHub precisa preparar o Python 3.15 da ingestão dentro do job da inteligência (`prepare-collection`); confirmar no primeiro run do PR.
