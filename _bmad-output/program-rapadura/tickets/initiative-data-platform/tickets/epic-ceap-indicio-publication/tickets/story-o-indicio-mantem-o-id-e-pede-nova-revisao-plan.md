---
title: 'O Indício mantém o id e pede nova revisão'
type: feature
ticket: 3
created: '2026-12-23'
status: built
baseline_revision: 'ad0defb86e8f5b224caa5dc5b7cba2f092a70314'
route: full
route_source: pinned
risk: high
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
followup_review_recommended: true
context: [_bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/publication/v1/publication.proto, _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md]
warnings: [oversized]
deferred:
  - summary: >-
      Publicadores simultâneos podem mover o ponteiro para um snapshot anterior.
    evidence: |-
      PackageWriter.commit usa Storage.write sem comparar o ponteiro anterior. A última gravação vence, independentemente da ordem de leitura. O risco antecede a história.
    location: >-
      contracts/python/rapadura_contracts/package.py
    severity: medium
  - summary: >-
      A recusa de versão futura compara com a versão da única Regra existente.
    evidence: |-
      dbt/tests/review_decisions.sql lê a versão de rule_ceap_invalid_supplier_document. Com uma segunda Regra, a decisão precisa ser comparada com a versão da Regra do próprio Indício (achado da revisão do Claude, 2026-12-23).
    location: >-
      services/intelligence/dbt/tests/review_decisions.sql
    severity: low
---

<intent-contract>

## Intent

**Traces:** E02-REQ-16, E02-REQ-17, E02-REQ-20, E02-REQ-23, E02-REQ-24, E02-REQ-25, E02-REQ-26, E02-REQ-27, E02-REQ-28, E02-REQ-29, E02-REQ-30. INV-1, INV-6, INV-10, INV-11, INV-13. OKR-1, OKR-2 e OKR-3 indiretos.

**Problem:** A fonte vazia impede distinguir decisões antigas das vigentes.

**Approach:** Implementar a D2 do E03, fixar o snapshot completo como segunda entrada e confrontar as versões no dbt. Rota completa solicitada, com risco alto de reutilizar uma decisão obsoleta.

## Boundaries & Constraints

**Always:** INV-1 versão e fontes, INV-6 minimização, INV-10 isolamento, INV-11 contratos versionados, INV-13 código em inglês.

**Never:** Sem web, exportador E03, ingestão, dados reais, alteração de versões, dependências, Manifest ou fórmula do id. A integração com a Coleta real do E01 cabe a 2.4.

## I/O & Edge-Case Matrix

| ID | Cenário | Entrada | Resultado observável | Falha |
|---|---|---|---|---|
| E02-REQ-26 | Estreia | Sem ponteiro web nem consumo anterior | Se faltar o snapshot, a publicação deve citar só a Coleta | Acesso negado falha |
| E02-REQ-20, E02-REQ-24 | Só snapshot muda | Primeiro snapshot, inclusive vazio, ou run novo | Quando mudar, o job deve publicar outro run com ambas as entradas e hashes dos manifestos originais | Sem sobrescrever |
| E02-REQ-23 | Repetição | Entradas íntegras e mesmo produtor | Quando se repetirem, o job deve sair com 0 sem escrita | Mesmo run com hash alterado falha |
| E02-REQ-16, INV-1 | Reconstrução | Mesmo vetor de evidência e Político | Quando mudar o snapshot ou a versão, o id deve continuar igual ao vetor fixo | Preservar origem |
| E02-REQ-17, E02-REQ-29 | Mesmo id | Confirmação ou descarte | Se a versão decidida for inferior, o Parquet deve indicar needs_rereview verdadeiro | Versão futura falha |
| E02-REQ-27, E02-REQ-30 | Substituição integral | Versão igual, outro id, omissão ou snapshot vazio | Se faltar decisão anterior aplicável, o sinal deve ser falso | Duplicata falha |
| E02-REQ-25, E02-REQ-28 | Perda ou corrupção | Ponteiro perdido após consumo, erro de acesso, manifesto, schema, hash, arquivo ou linha inválida | Se falhar, o job deve sair com 1 | Manter saída intacta mesmo com código novo |

</intent-contract>

## Code Map

- `contracts/python/rapadura_contracts/package.py` — read_latest com required_messages distingue PackageNotFoundError de corrupção. PackageWriter nomeia por file_name_for e registra manifest_sha256 em inputs. Sem mudar protocolo.
- `services/intelligence/src/rapadura_intelligence/job.py` — _already_published antecipa a troca de producerVersion e supõe entrada única. Validar linhagem antes desse atalho. Em build.py, substituir tabela vazia pela projeção validada.
- `services/intelligence/dbt/models/sources.yml` já declara decisions. Em rules/rule_ceap_invalid_supplier_document.sql a versão vem de meta. Preservar a macro indicio_id.
- `services/intelligence/tests/integration/test_replay.py` — reutilizar injeções e observadores. A versão simulada coincide com a atual e a fixture previous usa versão antiga, corrigir sem editar releases.

## Tasks & Acceptance

**Execution:**
- [x] `contracts/proto/rapadura/review_decisions/v1/review_decision.proto` — criar D2 com enum textual e instante UTC ISO 8601 com Z. Remover exceção transitória AD-29 em `contracts/buf.yaml`, gerar via just contracts::gen e testar descriptor e nome em `contracts/python/tests/unit/test_schema.py`.
- [x] `services/intelligence/tests/integration/conftest.py` — produzir snapshot sintético com PackageWriter, fixed_clock e hex_source. Em `test_publication.py` ajustar a leitura esperada e em `test_replay.py` e `test_review_decisions.py` provar a matriz, inclusive falhas, repetição, três versões e saída vazia.
- [x] `services/intelligence/src/rapadura_intelligence/job.py` — fixar decisões uma vez, validar runs e linhagem, comparar ambas as entradas e publicar com elas.
- [x] `services/intelligence/src/rapadura_intelligence/build.py` — carregar a fonte completa ou vazia. Em `services/intelligence/dbt/models/refined/indicios.sql` eliminar a agregação que oculta duplicatas. Em `services/intelligence/dbt/tests/` validar D2 e substituir as expectativas fixas em publication.sql pela versão da Regra e sinal correto.

**Acceptance Criteria:**
- E02-REQ-24, INV-1 — Quando mudar apenas a versão da Regra com novo produtor, o job deve republicar mesmo sem achados.
- INV-6, INV-11 — O contrato e a saída devem excluir dados do revisor.
- INV-10, INV-13 — O job deve passar isoladamente com código em inglês.

## Implementation Notes

- O ticket aponta para indicio.proto. O arquivo existente é publication.proto e consta no contexto corrigido. Seguir AGENTS.md e docs/testing.md, sem ler arquivos ignorados fora de _bmad/render, sem alterar versões, changelogs ou conteúdo vendorizado. Sem commit, push ou PR. Somente dados fictícios. Usar just com export UV_CACHE_DIR=/private/tmp/rapadura-s3.0QtteUoU/uv UV_OFFLINE=1 PYTEST_XDIST_AUTO_NUM_WORKERS=4. A conexão com localhost:7070 falhou no sandbox, usar unset RAPADURA_TEST_S3_ENDPOINT nos testes locais. O Git compartilhado bloqueou index.lock. Manter os arquivos no worktree conforme solicitado.

- O snapshot completo é a segunda entrada apenas quando há ponteiro. O replay confere cada hash conhecido antes de considerar a versão do produtor. O id continua a ser calculado pela macro original.
- O proto preserva os nomes literais dos valores D2 com exceções locais de prefixo, como no contrato de publicação. A exceção temporária da AD-29 saiu porque origin/main já contém os campos opcionais.
- A resolução do ticket usou o Python instalado em intelligence pelo uv offline. O diff incluiu arquivos novos por meio de índice e objetos temporários, sem gravar no Git compartilhado.

## Plan Change Log

## Review Triage Log

### 2026-12-23 — Review pass

- verdicts: 16 findings — high 0, medium 9, low 6, false 1, maybe-false 0
- findings:
  - `[false]` `[reject]` Versão futura em id desconhecido — o pedido explícito recusa o snapshot inteiro por versão acima da atual. A ressalva da D2 sobre ids conhecidos não autoriza aceitar esse caso no escopo de Regra única. Outro id válido não altera os Indícios.
  - `[medium]` `[patch]` Manifesto novo aceitava metadados ausentes — exigir versão preenchida e instantes UTC válidos com Z.
  - `[medium]` `[patch]` O leitor comum permite nulabilidade divergente — conferir a projeção dos campos obrigatórios contra o descriptor, inclusive com zero linhas, preservando extensões opcionais.
  - `[medium]` `[patch]` Hash de run consumido mascarava falhas de contrato — injetar em snapshot ainda não consumido.
  - `[low]` `[patch]` Troca de ponteiro gerava o mesmo sinal — usar Regra v2 e segunda decisão v1 para distinguir o conteúdo carregado.
  - `[low]` `[patch]` Fixture dependia do literal v1 — substituir a versão numérica inteira e fixar a base dos cenários.
  - `[low]` `[patch]` Faltavam achados simultâneos — dois cadastros publicados com uma única pendência.
  - `[medium]` `[patch]` Faltava provar rejeição integral de lote misto — comparar toda a saída anterior após decisão válida acompanhada de duplicata.
  - `[medium]` `[patch]` Campos proto ausentes viravam strings vazias — cobrir omissão de producerVersion, startedAt e finishedAt na estreia do web.
  - `[medium]` `[defer]` Duas execuções concorrentes podem terminar em ordem inversa — o escritor compartilhado já substitui o ponteiro incondicionalmente. Coordenação entre escritores requer decisão no protocolo ou agendamento.
  - `[low]` `[patch]` Versão com dois dígitos podia ser substituída parcialmente — expressão regular com verificação de uma única substituição.
  - `[low]` `[patch]` Testes de versão futura dependiam da versão em produção — fixar v1 no projeto isolado.
  - `[medium]` `[patch]` Meta não positivo podia passar sem decisões — testar versão positiva inclusive com saída vazia.
  - `[medium]` `[patch]` Faltava isolar o primeiro consumo — testar int64, nulabilidade, campo ausente, inputs e arquivo extra com manifesto coerente.
  - `[medium]` `[patch]` Faltava duplicata em versões distintas — conferir id ausente v1 e v2 na mesma rodada com decisão válida.
  - `[low]` `[patch]` Faltava data impossível em run de formato válido — parametrizar 29/02/2026 na Coleta e no snapshot.

A revisão de alinhamento confrontou o pedido com os arquivos gerados, os manifestos e os Parquets. A D2 estabelece o instante como texto UTC e a AD-14 gera o descriptor Python. Os testes observam os arquivos e o retorno do job. A verificação em S3 ficou pendente. O roteiro renderizado indicava quick, substituído por thorough conforme o pedido. Três revisores independentes cobriram defeitos, casos extremos e lacunas de testes. O agente principal avaliou o alinhamento por limite de três vagas simultâneas.

## Design Notes

Usar D2 e AD-14 para o instante textual e o descriptor Python. Comparar cada entrada mesmo quando outra mudou. A única Regra permite validar a versão máxima pelo meta inclusive sem achados. Consolidar a comparação de runs e reaproveitar o leitor de pacotes, sem outro cálculo de id.

## Verification

- `just contracts::ci` — lint, geração, Python e TS verdes.
- `just intelligence::ci` — lint, tipos, dbt e testes verdes com cobertura mínima de 80%.
- `just contracts::proto-breaking` — compatível com origin/main.
- Conferir a lista sintética de pendências em três versões. Usar file:// se o sandbox impedir S3.

## Auto Run Result

Status: built

O job fixa a Coleta e o snapshot vigente, registra os hashes dos manifestos e preserva o id e as evidências. Decisões anteriores, inclusive descartes, sinalizam nova revisão. A ausência inicial equivale a fonte vazia. A perda após consumo ou a corrupção encerra a rodada com código 1 antes de publicar.

### Arquivos alterados

- `contracts/proto/rapadura/review_decisions/v1/review_decision.proto` define os quatro campos da D2.
- `contracts/buf.yaml` encerra a exceção AD-29.
- `contracts/python/tests/unit/test_schema.py` verifica nome, colunas, nulabilidade e valores do enum.
- `services/intelligence/src/rapadura_intelligence/job.py` valida o snapshot e compara a linhagem antes de decidir pela repetição.
- `services/intelligence/src/rapadura_intelligence/build.py` materializa a fonte dbt no DuckDB descartável.
- `services/intelligence/dbt/models/refined/indicios.sql` associa decisões sem ocultar duplicatas.
- `services/intelligence/dbt/tests/review_decisions.sql` rejeita duplicatas, versões futuras e valores inválidos.
- `services/intelligence/dbt/tests/publication.sql` confere versão e sinal por id.
- `services/intelligence/tests/integration/conftest.py` cria snapshots e versões sintéticas isoladas.
- `services/intelligence/tests/integration/test_publication.py` lê a linhagem e verifica os hashes de ambas as entradas.
- `services/intelligence/tests/integration/test_replay.py` cobre falhas, compatibilidade e mudança isolada de versão.
- `services/intelligence/tests/integration/test_review_decisions.py` cobre histórico, substituição, repetição e rejeição integral.
- Este plano registra a execução e a revisão.

### Verificação final

- `just contracts::ci` passou. Geração, lint e tipos aprovados, 105 testes Python com 89,87% de cobertura e 53 TypeScript com 100% de linhas. Quatro casos S3 pulados.
- `just intelligence::ci` passou. Lint, tipos, dbt e 97 testes com 94,74% de cobertura. Foram pulados 84 casos S3.
- `just contracts::proto-breaking` passou contra origin/main, revisão `fe051b09a106499818c41f36c73e1949cbb64d4e`.
- A matriz passou em file://. test_pin_replay_and_replace e test_first_empty_snapshot_is_pinned_and_replayed cobrem ausência, estreia vazia, troca de ponteiro, hashes e repetição. test_review_history e test_only_the_stale_finding_needs_review cobrem estabilidade, decisões por id e substituição. test_new_rule_publishes_again_from_the_same_collection cobre a troca isolada com e sem achados. Os testes de falha em test_replay.py e test_review_decisions.py comprovam rejeição e preservação da saída.
- Inspeção independente dos oito Parquets de Indícios e das respectivas decisões confirmou o vetor fixo. Em v1, sem decisão e com confirmação v1 o sinal foi falso. Em v2 a confirmação v1 gerou pendência e o descarte v2 a encerrou. Em v3 o descarte v2 gerou pendência, o snapshot só com outro id a removeu, o descarte v1 junto de outro id a reabriu e o snapshot vazio a encerrou.

### Revisão e riscos

Dos 16 apontamentos, 14 foram corrigidos em nove grupos (zero altos, cinco médios e quatro baixos). A rejeição de versões futuras inclusive sem achados foi mantida pelo requisito explícito de validação do lote. Ficou adiado o risco preexistente de publicadores simultâneos substituírem o ponteiro em ordem inversa.

Recomenda-se acompanhamento no S3 para confirmar a distinção entre ausência e falha de acesso e a preservação da saída em caso de corrupção. O sandbox não alcançou localhost na porta 7070. O Git compartilhado recusou a criação de index.lock. A entrega ficou no worktree, sem commit, push ou PR.

### Revisão do Claude (2026-12-23)

- Lógica do job conferida: lote consumido que some → `PackageIntegrityError`, saída 1; lote novo muda `inputs` e republica; versão nova do código republica; repetição não grava.
- Recusa de duplicata, id inválido e versão futura fica no teste dbt da fonte; o `dbt build` falha antes de publicar, e o `publication.sql` barra Indício duplicado. Sem mudança.
- Adiado (baixo): a versão futura é comparada com a única Regra; ver `deferred`.
- A remoção da exceção `ignore_only` do `buf.yaml` estava prevista desde o PR #15 ("remover na próxima mudança de contracts/").
- Verificação com o S3 local: `just contracts::ci` 109 Python (97,47%) e 53 TS; `just intelligence::ci` 181 passaram (94,74%), incluindo os 84 casos S3 que o sandbox do Codex não alcançou; `just contracts::proto-breaking` limpo.
