---
title: "Uma Coleta da CEAP vira pacote — desenho técnico (E01)"
template: arch-epic
label: "Epic Technical Design"
version: 1.4.0
status: final
created: "2026-12-18"
updated: "2026-12-22"
sources:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
  - https://www.camara.leg.br/cotas/Ano-2023.csv.zip (a 2026, baixados e medidos em 2026-12-18)
---

# Uma Coleta da CEAP vira pacote — desenho técnico (E01)

> **Revisão de 2026-12-22.** A Câmara mudou o arquivo da CEAP. O autor aprovou a nova redação das AD-25, AD-26, AD-28, AD-29 e AD-30.

## Table of Contents

- [Context and inherited spine](#context-and-inherited-spine) — épico, requisitos e ADs herdadas
- [Codebase grounding](#codebase-grounding) — o que o repositório e o arquivo real já fixam
- [Story seam contracts](#story-seam-contracts) — campos do `Manifest` e do `collections_ceap`
- [Component and state flows](#component-and-state-flows) — rodada da ingestão, caminhos de falha
- [Invariants and decisions](#invariants-and-decisions) — AD-25 a AD-31
- [Spine impact and deferred](#spine-impact-and-deferred) — o que muda no arch-spine e no ticket
- [Open questions](#open-questions)

## Context and inherited spine
Desenho do [épico E01](../epic-ceap-collection-package.md) sob o [arch-spine do INIT-01](../../../arch-spine-data-platform/arch-spine-data-platform.md). Requisitos E01-REQ-01 a E01-REQ-20 valem como estão, salvo o ajuste da conversão de dinheiro (Spine impact). OKR-1 a OKR-3 só indiretos (habilitador). Invariantes que mais pesam: raw imutável (INV-8), sem credenciais (INV-7), serviços independentes (INV-10), contratos entre serviços (INV-11), dado pessoal só como evidência (INV-6), código em inglês (INV-13).

| AD herdada | Handle | Efeito aqui |
|---|---|---|
| AD-13 | Layout e `just` | Código novo em `contracts/python`, `contracts/ts`, `services/ingestion` |
| AD-14 | Proto, descriptor set, mapa de tipos | Duas mensagens de linha e o `Manifest`; Arrow vem do descriptor set |
| AD-15 | Protocolo de pacote | Ordem Parquet → `_manifest.json` → `_LATEST`; run id |
| AD-16 | Raw por conteúdo | `rapadura-raw/ceap/<sha256>.csv` com put condicional |
| AD-18 | Jobs idempotentes | Sem arquivo novo, sai 0 e não grava pacote |
| AD-19 | Id do Indício | Usa a chave de registro definida aqui (AD-26) |
| AD-23 | Imagem por serviço | `ghcr.io/rapadura-br/ingestion:<git-sha>` |
| AD-24 | CI por pasta | Teste de contrato e build da imagem |

## Codebase grounding
**Repositório (branch `main` + PR #1):** `contracts/` tem `buf.yaml` (STANDARD, breaking FILE), `buf.gen.yaml` (protobuf-es local) e nenhum `.proto` ainda. `contracts/python/rapadura_contracts/` é só o pacote vazio; `rapadura_testing` já entrega as fixtures `rng`, `fixed_clock`, `hex_source`, `s3_bucket`. `services/ingestion` é esqueleto, com o teste P0-004 de `raw_store` marcado `skip` à espera do E01. `contracts/testdata/packages/README.md` já lista os quatro casos de pacote-exemplo. `infra/compose.test.yaml` sobe VersityGW 1.12 (S3) e Postgres 19. Python 3.15 em `contracts/python` e `services/ingestion`; 3.14 no `intelligence`, com `dbt-duckdb>=1.12`.

**Fonte real, medida em 2026-12-18** (`https://www.camara.leg.br/cotas/Ano-<ano>.csv.zip`):

| Fato | Medida | Consequência no desenho |
|---|---|---|
| Um zip por ano, um CSV dentro | 2023: 7,5 MB zip, 2026: 53 MB CSV | Quatro arquivos por rodada |
| Linhas | 2023: 232.762; 2024: 232.926; 2025: 209.097; 2026: 139.312 (≈ 814 mil) | Um Parquet só; cabe folgado na VM |
| Codificação e cabeçalho | UTF-8 com BOM, `;`, aspas em todo campo, 32 colunas, cabeçalho idêntico nos 4 anos | Cabeçalho exato vira a checagem de `schema_mismatch` |
| Regeração | `Last-Modified` de 2023 é 2026-12-18 06:37 GMT; o zip traz a data da geração | O hash do zip muda todo dia (AD-25) |
| Ordem das linhas (22/12) | 2023 e 2024 saíram com as mesmas linhas em outra ordem, entre 21/12 19:58 e 22/12 06:37 GMT | O hash do CSV muda sem mudança de conteúdo (AD-25, AD-30) |
| Formato do dinheiro (22/12) | `49` virou `49.0` em três colunas | A chave usa o valor convertido, não o texto (AD-26) |
| Sinal de `vlrLiquido` (22/12) | Invertido em todas as categorias, menos passagem aérea SIGEPA e RPA; a API da Câmara mostra o mesmo | Sentido do valor vira checagem (AD-28) |
| Legislatura (22/12) | `nuLegislatura` e `codLegislatura` vazios em 39 linhas de 2023 | Campos anuláveis (AD-29) |
| Dinheiro | Ponto decimal, 0 a 2 casas (`49.9`), negativo (`-3393.53`), vazio; nenhuma vírgula nem milhar nos 4 anos | Conversão estrita (AD-28) |
| `ideDocumento` | `0` em 3.034 linhas e vazio em 16 só em 2026; 301 repetições de (documento, parcela, deputado) | Não serve como chave de registro (AD-26) |
| `txtCNPJCPF` | Máscara torta: `085.324.290/0013-1` (CNPJ) e `123.456.789/09  -`, exemplo fictício (CPF) | Texto guardado como veio; validar é regra do E02 |
| Dado pessoal | `cpf` do deputado em quase toda linha; `txtPassageiro` com nome de terceiros | Fora do pacote (AD-27) |
| Lideranças | Linhas de liderança sem `cpf` nem `ideCadastro` (698 em 2026) | `ideCadastro` vazio é válido |

## Story seam contracts
O canônico é o `.proto` em `contracts/proto/rapadura/`; as tabelas abaixo são o que a história 1 escreve. Todo campo segue o mapa de tipos da AD-14. Campos `optional` viram colunas anuláveis (AD-29).

**`rapadura.package.v1.Manifest`** — `contracts/proto/rapadura/package/v1/manifest.proto`

| # | Campo | Tipo | Conteúdo |
|---|---|---|---|
| 1 | `run_id` | string | `20261218T030000Z-a1b2` (AD-15) |
| 2 | `producer` | string | Nome do serviço: `ingestion`, `intelligence`, `web` |
| 3 | `producer_version` | string | Versão do release-please do serviço |
| 4 | `dataset` | string | `collections_ceap` |
| 5 | `schema_version` | int32 | Major do pacote proto: `1` |
| 6 | `started_at` | string | UTC ISO 8601 com `Z` |
| 7 | `finished_at` | string | UTC ISO 8601 com `Z`, gravado antes do manifesto |
| 8 | `files` | repeated `File` | Um por Parquet do run |
| 9 | `inputs` | repeated `Input` | Pacotes lidos; vazio na ingestão |

`File`: `path` (string, relativo à pasta do run, ex. `expenses.parquet`), `message` (string, nome completo da mensagem de linha, ex. `rapadura.collections_ceap.v1.Expense`), `row_count` (int64), `size_bytes` (int64), `sha256` (string, hex minúsculo).
`Input`: `dataset` (string), `producer` (string), `run_id` (string), `manifest_sha256` (string, hex do arquivo `_manifest.json` como gravado).

**`rapadura.collections_ceap.v1`** — `contracts/proto/rapadura/collections_ceap/v1/`

`SourceFile` → `source_files.parquet`, uma linha por arquivo da fonte na rodada (REQ-08, P1-012):

| # | Campo | Tipo | Origem |
|---|---|---|---|
| 1 | `year` | int32 | Ano do arquivo |
| 2 | `source_url` | string | URL do zip baixado |
| 3 | `raw_key` | string | `rapadura-raw/ceap/<sha256>.csv` |
| 4 | `sha256` | string | Hex do CSV guardado em `raw_key` |
| 5 | `size_bytes` | int64 | Tamanho do CSV guardado em `raw_key` |
| 6 | `row_count` | int64 | Linhas de dados (sem cabeçalho) |
| 7 | `fetched_at` | string | UTC ISO 8601 do download desta rodada, mesmo quando `raw_key` é de uma rodada anterior |
| 8 | `first_seen_run_id` | string | Primeiro run da sequência atual, sem interrupção, em que a chave raw aparece |
| 9 | `content_sha256` | string | Hash do conteúdo, sem depender da ordem das linhas (AD-30) |

`Expense` → `expenses.parquet`, uma linha por linha do CSV, colunas da fonte na ordem dela:

| # | Campo | Tipo | Coluna da fonte |
|---|---|---|---|
| 1 | `record_key` | string | Derivado (AD-26) |
| 2 | `raw_key` | string | Derivado: arquivo de onde veio |
| 3 | `source_line` | int64 | Derivado: linha no CSV, 1 = primeira linha de dados |
| 4 | `deputy_name` | string | `txNomeParlamentar` |
| 5 | `deputy_registration_id` | string | `ideCadastro` (vazio em liderança) |
| 6 | `parliamentary_card_number` | string | `nuCarteiraParlamentar` |
| 7 | `legislature_year` | optional int32 | `nuLegislatura` |
| 8 | `state` | string | `sgUF` |
| 9 | `party` | string | `sgPartido` |
| 10 | `legislature_code` | optional int32 | `codLegislatura` |
| 11 | `subquota_number` | int32 | `numSubCota` |
| 12 | `subquota_description` | string | `txtDescricao` |
| 13 | `subquota_specification_number` | int32 | `numEspecificacaoSubCota` |
| 14 | `subquota_specification_description` | string | `txtDescricaoEspecificacao` |
| 15 | `supplier_name` | string | `txtFornecedor` |
| 16 | `supplier_document` | string | `txtCNPJCPF`, texto exato |
| 17 | `document_number` | string | `txtNumero` |
| 18 | `document_type` | int32 | `indTipoDocumento` (código, sem interpretar) |
| 19 | `issue_date` | optional string | `datEmissao` como `YYYY-MM-DD` |
| 20 | `document_value_cents` | int64 | `vlrDocumento` |
| 21 | `disallowed_value_cents` | optional int64 | `vlrGlosa` |
| 22 | `net_value_cents` | int64 | `vlrLiquido`, com o sinal da fonte; o sentido depende da categoria (AD-28) |
| 23 | `month` | int32 | `numMes` |
| 24 | `year` | int32 | `numAno` |
| 25 | `installment` | int32 | `numParcela` |
| 26 | `route` | string | `txtTrecho` |
| 27 | `batch_number` | string | `numLote` |
| 28 | `refund_request_number` | string | `numRessarcimento` |
| 29 | `refund_payment_date` | optional string | `datPagamentoRestituicao` como `YYYY-MM-DD` |
| 30 | `refund_value_cents` | optional int64 | `vlrRestituicao` |
| 31 | `deputy_id` | string | `nuDeputadoId` |
| 32 | `document_id` | string | `ideDocumento` |
| 33 | `document_url` | string | `urlDocumento` |

Fora do pacote, só no raw: `cpf` e `txtPassageiro` (AD-27). Números que a fonte usa como identificador (lote, ressarcimento, carteira, ids) ficam string para não perder zero à esquerda; contagens e códigos ficam int32.

**Pastas:** `ingestion/collections_ceap/v1/<run_id>/{expenses.parquet, source_files.parquet, _manifest.json}` e `ingestion/collections_ceap/v1/_LATEST`, sob `RAPADURA_STORAGE_URI`. Raw em `rapadura-raw/ceap/<sha256>.csv`.

**Bibliotecas de protocolo (`contracts/python`, `contracts/ts`)** — a única porta para pacote, usada pelos três serviços:

| Operação | Python | TypeScript | Quem usa no E01 |
|---|---|---|---|
| Novo run id | `new_run_id(clock, hex_source)` | — | ingestion |
| Schema Arrow de uma mensagem | `arrow_schema(message_name)` | — | ingestion |
| Gravar pacote | `PackageWriter(storage, producer, dataset)` → `write_table`, `commit` | — | ingestion |
| Resolver o último run | `read_latest(storage, producer, dataset)` → `Package` | `readLatest(...)` | testes de contrato, E02, E03 |
| Gravar raw | `put_raw_if_absent(storage, source, sha256, ext, bytes)` | — | ingestion |

`commit` grava o manifesto e depois o `_LATEST`; não existe outro caminho de escrita. A pasta de um run é criada uma vez: run id repetido é recusado, sem trocar arquivo (REQ-15). `read_latest` lê o `_LATEST`, confere se `runId`, `producer`, `dataset` e `schemaVersion` do manifesto são os pedidos, verifica o SHA-256 de cada arquivo listado e recusa o pacote em divergência (REQ-11 a REQ-13). Quais arquivos o dataset exige é checagem de quem consome: o job da ingestão recusa um pacote anterior sem `expenses.parquet` ou `source_files.parquet`.

## Component and state flows
```mermaid
sequenceDiagram
  participant J as ingestion job
  participant C as Câmara
  participant R as rapadura-raw
  participant P as collections_ceap/v1
  J->>P: read_latest (source_files do último run)
  loop cada ano dos últimos 4
    J->>C: GET Ano-<ano>.csv.zip
    J->>J: extrai CSV, sha256 e content_sha256
    alt conteúdo igual ao do mesmo ano no último run
      J->>R: confere o CSV já guardado e o reutiliza
    else conteúdo novo
      J->>R: put_raw_if_absent (If-None-Match: *)
    end
  end
  alt nenhum ano com conteúdo novo e os mesmos anos
    J-->>J: log nothing_changed, exit 0
  else algum ano novo ou com conteúdo novo
    J->>R: lê um CSV por vez, confere cabeçalho e BOM, converte
    J->>P: expenses.parquet, source_files.parquet
    J->>P: _manifest.json
    J->>P: _LATEST
    J-->>J: log package_written, exit 0
  end
```

| Falha | Onde | Comportamento |
|---|---|---|
| Rede ou HTTP ≠ 200 | Download | Log `download_failed`, exit 1, nada gravado no pacote |
| HTTP 404 no ano corrente, ainda não publicado | Download | Log `year_not_published`, coleta os 4 anos anteriores e segue (AD-31) |
| `_LATEST` aponta para run sem manifesto, ou hash divergente | Leitura | Erro de integridade, exit 1, sem voltar a um run anterior |
| Cabeçalho, BOM ou formato de valor diferente | Parse | Log `schema_mismatch` com ano e coluna, exit 1, `_LATEST` intacto (REQ-16) |
| Sentido de `vlrLiquido` mudou numa categoria | Parse | Log `schema_mismatch` com ano, coluna e subcota, exit 1, `_LATEST` intacto (AD-28) |
| Chave raw já existe | `put_raw_if_absent` | Mantém os bytes, confere o hash deles e segue (REQ-03) |
| Bytes do raw não batem com a chave | Download ou parse | Log `run_failed` (`RawIntegrityError`), exit 1, `_LATEST` intacto, mesmo sem mudança na fonte |
| Raw ausente com conteúdo igual | Download | Se a fonte ainda serve os mesmos bytes, grava de novo e segue (`raw_restored`); se não, `run_failed` (`RawIntegrityError`) pedindo o backup |
| Duas rodadas ao mesmo tempo | Gravação | Não tratado no protocolo: a última a gravar o `_LATEST` vence. Em produção o timer do systemd não inicia a mesma unidade duas vezes (E04) |
| Run id já usado | Gravação | Log `run_failed` (`RunExistsError`), exit 1, run anterior intacto (REQ-15) |
| Queda entre Parquet e `_LATEST` | Gravação | Pasta de run fica órfã; leitor continua no run anterior (REQ-12) |

Todo log é JSON por linha com `run_id` desde a partida (REQ-19); o run id nasce antes do primeiro download.

## Invariants and decisions
### AD-25 — Raw guarda o CSV extraído
- **Binds:** E01
- **Prevents:** rodada nova todo dia só porque a Câmara regerou o zip ou trocou a ordem das linhas (AD-18 quebrada).
- **Rule:** The ingestion service extracts the CSV from each downloaded zip. The ingestion service stores the CSV bytes at `rapadura-raw/ceap/<sha256 of the CSV>.csv`. The `source_files` row keeps the zip URL.
- **Rule:** IF the `content_sha256` of a downloaded CSV (AD-30) equals the one of the same year in the current `_LATEST` package, THEN the job reuses that year's stored `raw_key`, checks its bytes, and stores no new object.
- **Rule:** IF the job cannot compute `content_sha256` because the file does not follow the expected format, THEN the job stores the CSV before it raises `schema_mismatch`.
- **Why:** a suposição de que o CSV regerado repete os bytes caiu em 2026-12-22: 2023 e 2024 vieram com as mesmas linhas em outra ordem. Nessa geração, a segunda regra evita guardar de novo cerca de 166 MB. Se só a ordem mudar nos quatro anos, evita cerca de 320 MB.
- **Trade-off:** a versão reordenada que não foi guardada não pode ser recuperada depois. O conteúdo dela está todo no arquivo guardado.

### AD-26 — Chave de registro da despesa
- **Binds:** E01, E02, E03
- **Prevents:** id de Indício (AD-19) mudar quando a Câmara muda o formato, a ordem, os rótulos ou o sinal do líquido; duas linhas com a mesma chave.
- **Rule:** `record_key` is `ceap:<digest>:<n>`. `digest` is the lowercase hex SHA-256 of these 11 published values, in this order, joined with `\x1f`: `subquota_number`, `supplier_document`, `document_number`, `issue_date`, `document_value_cents`, `year`, `installment`, `route`, `refund_payment_date`, `deputy_id`, `document_id`.
- **Rule:** The hash input is the UTF-8 text of the value as published in `Expense`: integers in decimal without leading zeros, dates as `YYYY-MM-DD`, strings unchanged, and null as the empty string.
- **Rule:** `n` is the position, from 0, of the row among the rows of the same file with the same `digest`. Those rows are sorted by their other source fields in contract order, with `net_value_cents` moved to the end. Nulls come first, numbers compare as numbers, and strings compare by UTF-8 bytes. Rows equal in every published field get consecutive numbers in `source_line` order.
- **Rule:** `numAno` must equal the year of the source file. Any other value raises `schema_mismatch`. The package holds one file per year and no repeated `record_key`.
- **Rule:** A source field that contains `U+001F` raises `schema_mismatch`, before any digest is computed.
- **Why:** a chave antiga usava o texto de 30 colunas e perdeu 814.604 de 814.604 registros quando `49` virou `49.0`. As 11 colunas dizem qual é a despesa: quem gastou, com quem, em que documento, quando e quanto. Nomes, partido, descrições, URL, lote, mês, legislatura, glosa e líquido só acompanham.

| Chave, medida em três downloads | Perdidas de 21/12 06:33 a 22/12 06:37 (de 814.604) | Perdidas entre as duas últimas gerações | Linhas com hash repetido (de 886.661) |
|---|---:|---:|---:|
| 30 colunas como texto (v1.3.1) | 814.604 | 2 | não medido |
| 25 colunas, documento em centavos | 1.670 | 2 | 72 |
| **11 colunas, documento em centavos** | **1.668** | **0** | **106** |

- Das 1.668 perdidas, 1.667 têm uma única correspondente pelas outras dez colunas: em 568, dos Correios em 2023, o valor do documento trocou de sinal, e em 1.099 mudou de outra forma. Uma tem duas correspondentes possíveis. Com o desempate da terceira regra, nenhum contador passou a apontar para uma linha com outros valores, sem contar o líquido.
- **Trade-off:** uma correção só de nome, categoria descritiva ou glosa mantém a chave e a decisão do revisor. Uma mudança de valor (inclusive de sinal), CNPJ ou CPF do fornecedor, data ou número do documento cria chave nova e Indício novo. Antes, qualquer correção criava.
- **Limit:** entre as 106 linhas com hash repetido, 44 diferem em alguma outra coluna. Se uma delas sumir ou mudar, o `n` das vizinhas pode mudar. As outras 62 são iguais em tudo o que publicamos: o conjunto de chaves delas é estável, mas não dá para dizer qual é qual entre dois arquivos.
- `cpf` e `txtPassageiro` seguem fora do cálculo (AD-27), porque um hash com o CPF permitiria descobri-lo por tentativa.

### AD-27 — Dado pessoal fora do pacote
- **Binds:** E01, E02
- **Prevents:** CPF de deputado e nome de passageiro chegarem a pacote ou banco do web sem ser evidência (INV-6).
- **Rule:** The `collections_ceap` package omits the source columns `cpf` and `txtPassageiro`. The raw CSV keeps them unchanged.
- **Why:** nenhuma regra da Onda 0 (OQ-9) usa as duas colunas; quem precisar depois muda o contrato com `buf breaking` verde. Decisão do autor em 2026-12-18.

### AD-28 — Conversão estrita de dinheiro
- **Binds:** E01, E02
- **Prevents:** valor convertido errado, ou publicado com outro sentido, em silêncio quando a fonte muda.
- **Rule:** The ingestion service accepts a money value only when the whole value matches `-?[0-9]+(\.[0-9]{1,2})?` or is empty. The ingestion service converts it to cents with integer arithmetic. A value in another format, or outside the `int64` range in cents, raises `schema_mismatch`.
- **Rule:** An empty value becomes null in an `optional` field. An empty value in a non-optional field raises `schema_mismatch`.
- **Rule:** The ingestion service publishes every money value with the sign of the source. The ingestion service never corrects a sign.
- **Rule:** For rows where `document_value_cents` minus `disallowed_value_cents` (null counts as 0) is positive, the expected `net_value_cents` is that difference in subquotas 40, 996, 998 and 999, and its negative in every other subquota. IF a year and subquota has at least 100 such rows, AND more than 10% of them differ from the expected value, THEN the job raises `schema_mismatch` for `vlrLiquido`.
- **Rule:** The list of subquotas lives in the ingestion code. A change in it needs a pull request.
- **Rule:** No Rule of the intelligence service reads `net_value_cents` until an AD defines its meaning.
- **Why:** em 21/12 a Câmara inverteu o sinal do líquido e a conversão estrita não percebeu, porque o formato continuou válido. A lista acima descreve a convenção nova: ela reprova 56 dos 63 grupos do arquivo de 21/12 06:33 e nenhum dos dois seguintes, onde o pior grupo tem 1,6% fora do esperado. Uma lista com a convenção antiga teria parado a Coleta na inversão. Não sabemos por que a Câmara inverteu nem se vai desfazer.
- **Trade-off:** se a Câmara desfizer a inversão, a Coleta para até alguém ajustar a lista. É a escolha do autor de 2026-12-18: parar, olhar o dado e voltar à prancheta.

### AD-29 — Campos anuláveis
- **Binds:** E01, E02, E03
- **Prevents:** cada produtor representar "vazio" de um jeito (zero, string vazia, null).
- **Rule:** A proto3 `optional` scalar maps to a nullable Arrow column. Every other field maps to a non-nullable Arrow column. An empty source value becomes null in an `optional` field, dates included. It stays the empty string in a non-optional string field.
- **Rule:** `legislature_year` and `legislature_code` are `optional`. An empty source value becomes null.
- **Rule:** The pull request that makes the two fields `optional` adds one `ignore_only` entry to `contracts/buf.yaml`, for `FIELD_SAME_CARDINALITY` in `expense.proto`. The next pull request that changes `contracts/` removes the entry.
- **Why:** 39 linhas de 2023 passaram a vir sem legislatura, e hoje isso para a Coleta. O `buf breaking` recusa a mudança de campo comum para `optional` (testado em 2026-12-22). A exceção vale uma vez, porque nenhum pacote v1 foi publicado em produção. A alternativa, um `v2` do contrato, custaria pasta e leitor novos sem ninguém usando o `v1`.

### AD-30 — Bytes do manifesto
- **Binds:** E01, E02, E03
- **Prevents:** Python e TypeScript calcularem hashes diferentes do mesmo manifesto.
- **Rule:** The producer writes `_manifest.json` once, as proto3 JSON with default field names (lowerCamelCase) and UTF-8. `manifest_sha256` is the SHA-256 of the stored bytes. A reader never hashes a re-serialized manifest.
- **Rule:** `content_sha256` is the lowercase hex SHA-256 of the header digest followed by the sorted row digests of the CSV. A digest is the 32-byte SHA-256 of all 32 source fields after CSV unquoting, joined with `\x1f`. Repeated rows count each time.
- **Rule:** Before it computes `content_sha256`, the job checks the UTF-8 BOM, strict UTF-8 decoding, CSV syntax with every field quoted, the absence of `U+001F`, the exact header, and 32 fields per row. A failure stores the CSV (AD-25) and raises `schema_mismatch`. The job makes no comparison.
- **Rule:** IF the previous package has no `content_sha256` column, THEN the job writes a full new package, also when the CSV bytes are equal. `first_seen_run_id` still follows `raw_key`.
- **Rule:** The ingestion job decides "nothing changed" by comparing the pairs (`year`, `content_sha256`) with `source_files.parquet` of the current `_LATEST` run. `sha256` still checks the integrity of the stored bytes.
- **Why:** o hash dos bytes acusa mudança quando só a ordem mudou. O de conteúdo repetiu em 2023 e 2024 entre as duas últimas gerações e mudou em 2025 e 2026, que ganharam linhas. Calcular os quatro anos leva cerca de 6 s. Ele usa o texto da fonte, inclusive as colunas que não publicamos: se o formato mudar, queremos guardar o arquivo novo como prova.

### AD-31 — Virada do ano
- **Binds:** E01
- **Prevents:** a Coleta parar todo dia em janeiro porque a Câmara ainda não publicou o arquivo do ano novo.
- **Rule:** IF the file of the clock year answers HTTP 404, AND the clock month is January to March, AND the current `_LATEST` package has no file of that year, THEN the job logs `year_not_published` and collects the 4 years before the clock year.
- **Rule:** Any other download failure, in any year, raises `download_failed`.
- **Why:** o site responde 404 para ano não publicado (medido em 2026-12-21 com 2027 e 2030). O limite de março e a checagem do pacote anterior impedem que uma URL trocada ou um arquivo retirado passe em silêncio. O autor pediu o tratamento automático em 2026-12-21 e confirmou o limite de março em 2026-12-22: Brasília fica em recesso em janeiro e o governo costuma demorar a publicar.

## Spine impact and deferred
**arch-spine (aplicado nesta branch):**
- Stack: Python 3.15 (o `intelligence` fica no 3.14 até o dbt suportar o 3.15), dbt-duckdb 1.12, PostgreSQL 19. Node 26 e pnpm 12 já estavam certos.
- AD-23: imagens Python em `python:3.15-slim`, e `python:3.14-slim` no `intelligence`.
- AD-14: acrescenta a regra de `optional` → coluna anulável (AD-29).
- Contract index: `Manifest` e `collections_ceap.v1` passam a apontar para este desenho; Explicitly deferred decisions: a linha dos campos do E01 sai.

**Ticket do E01 (Sofia):** REQ-09 passa a citar o formato real (ponto decimal, até duas casas, negativo, vazio) e a recusa de outro formato (AD-28). **Test design (Murat):** P1-011 troca vírgula e milhar por esses casos.

**Aprovado em 2026-12-22:** atualizados no ticket os REQ-02, REQ-09, REQ-10, REQ-14, REQ-16 e REQ-21, as histórias 1.1 e 1.2. O test design não cita a chave de 30 colunas nem o conjunto de SHA-256.

**Fica para o `bmad-build`:** nomes de módulos internos da ingestão, cliente HTTP, biblioteca de S3, tamanho de row group do Parquet e o recorte exato da fixture.

## Open questions
- **Não bloqueia:** o que significa o sinal novo de `vlrLiquido`? Perguntar à Câmara antes de uma Regra que use o valor.
