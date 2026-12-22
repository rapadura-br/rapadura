---
title: 'O TypeScript lê o mesmo pacote e o CI barra contrato quebrado'
type: feature
ticket: '3'
created: '2026-12-22'
status: built
baseline_revision: '6165b9740c8ba524dd34cc3927b4d949f0f002f0'
route: full
route_source: pinned
risk: medium
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
followup_review_recommended: false
context:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - contracts/testdata/packages/README.md
  - docs/ci.md
warnings: [oversized]
deferred:
  - summary: >-
      When the web imports @rapadura/contracts (E03), it has no codegen step and no tsconfig paths for gen/ts.
    evidence: |-
      contracts/ts imports ../../gen/ts (gitignored, outside the package) and its tsconfig maps @bufbuild/protobuf to
      dist/esm internals; web.yml and services/web/justfile do not run `just contracts::gen`. Nothing proves that a
      separate workspace package can type-check and run the import. Settle with a consumer smoke test in E03.
    location: >-
      contracts/ts/src/package.ts:6, contracts/ts/tsconfig.json, .github/workflows/web.yml
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Traces:** E01-REQ-17, E01-REQ-18; INV-7, INV-10, INV-11, INV-13

**Problem:** `contracts/ts` exporta um módulo vazio: o web não tem como ler um pacote, e nada prova que Python e TypeScript resolvem o mesmo run dos pacotes de exemplo.

**Approach:** `readLatest` em `contracts/ts` com a mesma regra de `read_latest` (AD-15), lendo o manifesto pelo tipo gerado pelo protobuf-es (AD-14) e calculando `manifestSha256` sobre os bytes gravados (AD-30). Um teste Vitest lê `contracts/testdata/packages/expected.json`, o mesmo oráculo do pytest. Os filtros de caminho do CI já levam `contracts/**` aos três consumidores; a história só confere, corrige a doc e deixa as instruções do PR de prova.

## Boundaries & Constraints

**Always:** INV-7 (nenhuma credencial; nada de `.env*`), INV-10 (o web só depende do pacote `@rapadura/contracts`), INV-11 (pacote só pela biblioteca de protocolo), INV-13 (código e commits em inglês). O TypeScript só lê pacote. Mesmas recusas do Python, com as mesmas mensagens-chave.

**Never:** mudar os pacotes de exemplo, `expected.json` ou a biblioteca Python das histórias 1.1 e 1.2. Escrever pacote em TypeScript. Cliente S3 em TypeScript ou dependência nova (fica para o E03, que é quem lê em produção). Abrir o PR de prova (é do autor, `hitl`). Mexer em versões, CHANGELOG, `.agents/`, `.claude/`, `_bmad/`.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E01-REQ-17 | Pacote válido | `valid/` | run `…-c3d4`, `manifestSha256` de `expected.json` | — |
| E01-REQ-17 | Run sem manifesto / falha antes do `_LATEST` | `run-without-manifest/`, `failed-before-latest/` | run `…-a1b2` e o hash de `expected.json` | — |
| E01-REQ-17 | Hash divergente / `_LATEST` sem manifesto | `bad-hash/`, `latest-without-manifest/` | recusa, sem voltar ao run antigo | `PackageIntegrityError` |
| E01-REQ-17 | Manifesto de outro pacote | `producer`, `dataset`, `schemaVersion` ou `runId` diferentes do pedido | recusa | `PackageIntegrityError` "has producer …" / "names another run" |
| E01-REQ-17 | Manifesto ilegível | JSON cortado, byte não UTF-8, campo desconhecido, sem `files` | recusa | `PackageIntegrityError` |
| E01-REQ-17 | Bytes, não reserialização | manifesto gravado compacto (outra formatação, mesmo conteúdo) | `manifestSha256` = SHA-256 dos bytes gravados | — |
| E01-REQ-17 | Sem `_LATEST` | raiz vazia | recusa | `PackageNotFoundError` |
| E01-REQ-17 | Arquivo listado some ou muda depois | Parquet apagado; trocado após resolver | recusa em `readLatest` / em `package.read` | `PackageIntegrityError` "is missing" / "differs" |
| E01-REQ-18 | PR muda `contracts/` | filtros de `.github/workflows/*.yml` | ingestion, intelligence, web e contracts disparam | — |

</intent-contract>

## Code Map

- `contracts/python/rapadura_contracts/package.py` -- `read_latest`, `Package`, `dataset_prefix`: a regra a espelhar (somente leitura).
- `contracts/python/rapadura_contracts/storage.py` -- `_check_key`, `FileStorage.read`: chave validada, ausente → `FileNotFoundError`.
- `contracts/python/tests/integration/test_package_reader.py` -- casos e mensagens que o Vitest espelha.
- `contracts/testdata/packages/expected.json` -- oráculo comum (5 casos).
- `contracts/ts/src/index.ts` -- hoje `export {}`; vira a biblioteca.
- `contracts/ts/tests/support/testdata.ts` -- `samplePackagesDir`, reaproveitar.
- `contracts/gen/ts/rapadura/package/v1/manifest_pb.ts` -- `ManifestSchema` gerado por `just contracts::gen` (gitignored).
- `contracts/ts/justfile` -- `lint`/`test`/`ci` precisam gerar `gen/` antes, como o Python faz.
- `.github/workflows/{ingestion,intelligence,web}.yml` -- já têm `contracts/**`; `_node-package.yml` roda `just ci` no projeto.
- `docs/ci.md` -- linha 19 diz que o PR de prova é "a primeira história do E01"; é a 1.3.

## Tasks & Acceptance

**Execution:**
- [x] `contracts/ts/src/storage.ts` -- interface `Storage` só com `read`, `FileStorage` (node:fs), `StorageKeyNotFoundError`, checagem de chave igual à `_check_key` -- porta de leitura sem S3.
- [x] `contracts/ts/src/package.ts` -- `readLatest`, `Package` (`verify`, `read(message)`), erros, `datasetPrefix` -- espelho de `read_latest`.
- [x] `contracts/ts/src/index.ts` -- reexporta a API pública.
- [x] `contracts/ts/justfile` -- `gen` antes de `lint`, `test` e `ci` -- o tsc e o Vitest importam `gen/ts`.
- [x] `contracts/ts/tests/support/memory-storage.ts` -- `Storage` em memória carregada de um caso de exemplo -- testes de recusa sem tocar nos exemplos.
- [x] `contracts/ts/tests/unit/read-latest.test.ts` -- paridade com `expected.json` e toda a matriz -- P0-001.
- [x] `contracts/ts/tests/unit/storage.test.ts` -- chaves inválidas e ausentes.
- [x] `docs/ci.md` -- corrigir a referência ao PR de prova (história 1.3) e citar o leitor TS.

**Acceptance Criteria:**
- E01-REQ-17: WHEN `readLatest` lê cada caso de `contracts/testdata/packages/`, the library shall devolver o `runId` e o `manifestSha256` de `expected.json`, ou recusar com `PackageIntegrityError` quando `expected.json` diz `integrity`.
- E01-REQ-17: WHEN o mesmo manifesto é gravado com outra formatação, `manifestSha256` shall ser o SHA-256 dos bytes gravados.
- E01-REQ-18: WHEN um PR muda só `contracts/`, the CI shall disparar os workflows contracts, ingestion, intelligence e web.
- E01-REQ-18: IF um PR remove um campo de `contracts/proto`, THEN `just contracts::proto-breaking` shall sair com código diferente de 0.

## Implementation Notes

- `contracts/gen/ts` fica fora do pacote `contracts/ts` (AD-14), e isso quebrava o tsc de dois jeitos: o import `@bufbuild/protobuf` do código gerado não era encontrado, e o tsc tratava os arquivos como CommonJS. Correção: `paths` no `contracts/ts/tsconfig.json` aponta `@bufbuild/protobuf` para o `node_modules` do pacote, e a receita `gen` de `contracts/justfile` grava `gen/ts/package.json` com `"type": "module"` (gitignored, como o resto de `gen/`). O Vitest já resolvia sem isso. Mudança fora do Code Map: `contracts/justfile`.
- O comentário que explica o `paths` ficou no `contracts/ts/justfile`, porque o hook `check-json` do pre-commit recusa comentário no `tsconfig.json`.
- `Package.read(message)` devolve os bytes conferidos do Parquet: ler Parquet em TypeScript pediria dependência nova, que a história proíbe.
- Chave inválida e nome de produtor ou dataset inválido viram `RangeError` (o `ValueError` do Python). Mensagem pedida e ausente no run também é `RangeError` (o `KeyError` do Python).
- Os valores nas mensagens de recusa seguem o `repr` do Python (`has producer '', expected 'ingestion'`), para as duas bibliotecas recusarem com o mesmo texto.
- `web.yml` não roda codegen: quando o web importar `@rapadura/contracts` (E03), o `just ci` dele vai precisar gerar `contracts/gen/ts` antes, e o tsconfig dele, do mesmo `paths`.
- Verificado: `just contracts::ci` verde (pytest 89 passados, 4 pulados sem S3 local; Vitest 49 passados, 97% de linha); `just contracts::proto-breaking` sai 0 contra `origin/main`; com `producer_version` apagado do `Manifest`, `just contracts::proto-breaking HEAD` sai 100 (mudança desfeita); o grep acha `contracts/**` nos quatro workflows.

## Plan Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- verdicts: 29 findings — high 0, medium 1, low 21, false 6, maybe-false 1
- findings:
  - `[low]` `[patch]` (intent) Roteiro do PR de prova usava um campo do `Manifest`; a história pede um do `Expense` — `docs/ci.md` passa a apagar `document_url = 33` do `Expense` e diz quais jobs ficam vermelhos.
  - `[low]` `[patch]` (intent) P0-008 (gitleaks com segredo falso) fora do roteiro — passo 3 do roteiro em `docs/ci.md`.
  - `[false]` `[reject]` (intent) Paridade só por oráculo comum, sem rodar Python contra TS — o README de `contracts/testdata/packages` define exatamente esse desenho: as duas suítes leem o mesmo `expected.json`, e o pytest já confere o mesmo arquivo.
  - `[false]` `[reject]` (intent) `just contracts::ci` verde em `main` não comprovado — só existe depois do merge; é verificação do autor (`hitl`).
  - `[medium]` `[patch]` (verification-gap) Repasse de erro de storage que não é chave ausente só testado num dos três pontos — novos testes falham a leitura de `_LATEST`, do manifesto e de um Parquet e exigem o mesmo erro (`MemoryStorage.failures`).
  - `[low]` `[reject]` (blind) Critério de `buf breaking` sem teste automatizado no repo — o próprio passo `just proto-breaking` do `contracts.yml` é a checagem; o PR de prova (`hitl`) a exercita; um teste que quebra proto de propósito acrescentaria script novo.
  - `[low]` `[patch]` (blind) `docs/ci.md` prometia mais paridade do que o oráculo cobre — texto restrito aos cinco casos; demais recusas descritas como testes espelhados.
  - `[low]` `[patch]` (blind) Roteiro contradizia o parágrafo B-4 sobre quem fica vermelho — B-4 e passo 2 agora dizem: vermelho em `contracts / proto`, `contracts / python` e `ingestion`; `intelligence` e `web` só rodam.
  - `[false]` `[reject]` (blind) Metadados do plano desatualizados — achado sobre o arquivo do plano, sem defeito no código; o status e a revisão são escritos neste passo.
  - `[maybe-false]` `[defer]` (blind) Import de `gen/ts` fora do pacote, `paths` em internals do protobuf-es e resolução em runtime para outro pacote do workspace — o web ainda não importa; registrado em `deferred` (medium, não verificado) para o E03.
  - `[low]` `[patch]` (blind) `repr` não reproduz o `repr` do Python com aspas ou controles — comentário em `package.ts` restringe a promessa a valores simples.
  - `[low]` `[patch]` (blind) `trim()` mantém `\x1c`-`\x1f`, que `str.strip()` remove — `stripAscii` remove os mesmos bytes que o Python; teste novo com `\x1c`/`\x1f`.
  - `[low]` `[reject]` (blind) `schemaVersion` não inteiro aceito — o Python tem a mesma regra; guarda nova, entrada que nenhum chamador passa.
  - `[low]` `[reject]` (blind) `path` com `..` no manifesto vira `RangeError` — mesmo comportamento do Python (`ValueError` de `_check_key`); os dois recusam.
  - `[false]` `[reject]` (blind) `_LATEST` vazio sem teste — gera `prefix//_manifest.json`, que não existe e vira `PackageIntegrityError`, como no Python.
  - `[low]` `[reject]` (blind) Construtor público de `Package` — o `Package` do Python também é público; nenhum chamador o constrói hoje.
  - `[low]` `[patch]` (blind) Teste do `_LATEST` inválido com nome enganoso e só a classe do erro — renomeado e passa a exigir "invalid storage key".
  - `[low]` `[patch]` (blind) Hash do Parquet fixo em `storage.test.ts` — lido do manifesto do exemplo.
  - `[low]` `[reject]` (blind) `sizeBytes`/`rowCount` não conferidos — o Python também só confere o SHA-256, que já cobre o tamanho.
  - `[low]` `[reject]` (blind) `gen` roda duas vezes em `just contracts::test` — custo de segundos, sem efeito no resultado.
  - `[low]` `[reject]` (blind) Corrida entre `lint` e `test` paralelos e arquivos gerados velhos após apagar um `.proto` — só local; o CI parte de checkout limpo; corrigir pediria `clean` no buf.gen e mudança de fluxo.
  - `[false]` `[reject]` (blind) `echo` com aspas dentro da expressão do just é frágil — roda e gera o arquivo nos dois caminhos testados (`just contracts::ci` e `contracts/ts` do zero).
  - `[low]` `[reject]` (edge) `schemaVersion` 0, negativo ou NaN — mesmo do achado do blind; mesma regra do Python.
  - `[false]` `[reject]` (edge) `_LATEST` vazio, `.` ou com `/` — `checkStorageKey` recusa `..`; `.` e vazio levam a um manifesto ausente, `PackageIntegrityError`, como no Python.
  - `[low]` `[reject]` (edge) `path` inválido no manifesto vira `RangeError` — paridade com o Python.
  - `[low]` `[reject]` (edge) `sizeBytes` não conferido — paridade com o Python; o hash cobre.
  - `[low]` `[reject]` (edge) `ENOTDIR` escapa cru — o Python também deixa escapar `NotADirectoryError`; só com `_LATEST` adulterado.
  - `[low]` `[patch]` (edge) `trim()` difere de `str.strip()` — mesmo patch do `stripAscii`.
  - `[low]` `[patch]` (edge) Promessa de mesma mensagem que o `repr` do Python — mesmo patch do comentário.
- Patches aplicados pelo agente principal (o implementador já tinha encerrado). Depois deles: `just contracts::ci` exit 0 (pytest 89 passados, 4 pulados; Vitest 53 passados, 100% de linha), `just contracts::proto-breaking` exit 0.

## Design Notes

- Manifesto pelo tipo gerado (`fromJsonString(ManifestSchema, text)`), não JSON à mão: mesma semântica do `json_format.Parse` do Python (campo desconhecido recusado, int64 como string, nomes camelCase ou snake_case). Decodificação UTF-8 com `fatal: true`, como o `UnicodeDecodeError` do Python.
- API assíncrona (`Promise`): o E03 vai ler de S3. `int64` fica `bigint`, como o protobuf-es gera.
- `_LATEST` com byte não ASCII: o Python deixa escapar `UnicodeDecodeError`; o TS recusa com `PackageIntegrityError`. Os dois recusam.

## Verification

**Commands:**
- `just contracts::ci` -- expected: buf lint, gen, Python e TS verdes; cobertura TS ≥ 80%.
- `just contracts::proto-breaking` -- expected: exit 0 contra `origin/main`.
- `grep -n 'contracts/\*\*' .github/workflows/{ingestion,intelligence,web,contracts}.yml` -- expected: uma linha por workflow.

## Auto Run Result

Status: built

- **Resumo:** `readLatest` em `contracts/ts` resolve o mesmo run e o mesmo `manifestSha256` que o `read_latest` do Python nos cinco pacotes de `contracts/testdata/packages/` e recusa os mesmos; o manifesto é lido pelo tipo gerado do protobuf-es e o hash sai dos bytes gravados (AD-30). Os filtros de caminho já levavam `contracts/**` a ingestion, intelligence e web; nenhum workflow mudou. `docs/ci.md` traz o roteiro do PR de prova.
- **Arquivos:** `contracts/ts/src/package.ts` (leitor), `contracts/ts/src/storage.ts` (porta de leitura e `FileStorage`), `contracts/ts/src/index.ts` (API), `contracts/ts/justfile` (gen antes de lint e testes), `contracts/ts/tsconfig.json` (`paths` do protobuf-es), `contracts/justfile` (`gen/ts/package.json` ESM), `contracts/ts/tests/support/memory-storage.ts`, `contracts/ts/tests/unit/read-latest.test.ts`, `contracts/ts/tests/unit/storage.test.ts`, `docs/ci.md`.
- **Revisão:** 29 achados; 11 linhas de patch (1 medium, 10 low), 1 deferido (web no E03), 17 rejeitados com motivo no log acima.
- **Revisão de acompanhamento:** `false` (um medium corrigido, nenhum high).
- **Verificação:** `just contracts::ci` exit 0 (buf lint, gen, ruff/mypy, pytest 89 passados e 4 pulados sem S3 local, biome, tsc, Vitest 53 passados, 100% de linha); `just contracts::proto-breaking` exit 0 contra `origin/main`; com um campo apagado do `Manifest`, `buf breaking` saiu 100 (desfeito); grep acha `contracts/**` em contracts, ingestion, intelligence e web.
- **PR de prova (hitl, do autor):** seguir `docs/ci.md` — apagar `string document_url = 33;` do `Expense`; esperado: os quatro workflows disparam, vermelho em `contracts / proto` (buf breaking), `contracts / python` (`test_schema` espera 33 colunas) e `ingestion`; intelligence e web só rodam. Num segundo commit, token falso com formato de segredo (`--no-verify` depois de ver o hook recusar) para ver `security / gitleaks` vermelho (P0-008). Fechar sem merge e registrar os links na história.
- **Riscos residuais:** o web ainda não importa `@rapadura/contracts`; quando importar (E03), precisa gerar `contracts/gen/ts` e do mesmo `paths` (deferido). Não há cliente S3 em TypeScript.

## Proof PR (2026-12-22)

PR #21 removed `Expense.document_url` from `main` and was closed unmerged. All four workflows ran: contracts, ingestion, intelligence and web. Red: `contracts / proto` (buf breaking) and `contracts / python` (run https://github.com/rapadura-br/rapadura/actions/runs/51099841313). Green, unlike the plan expected: `ingestion / test`, because the ingestion tests on `main` do not compare the field list with the contract. Contracts going red is enough to block the merge. The P0-008 part (a fake secret refused by the hook, then `security / gitleaks` red after `--no-verify`) stays with the author: it skips a hook on purpose.
