---
id: 1
type: story
title: "A Coleta da CEAP vira pacote"
parent: epic-ceap-collection-package
covers: [E01-REQ-01, E01-REQ-02, E01-REQ-03, E01-REQ-04, E01-REQ-05, E01-REQ-06, E01-REQ-07, E01-REQ-08, E01-REQ-09, E01-REQ-10, E01-REQ-19, E01-REQ-20, E01-REQ-22]
invariants: [INV-6, INV-7, INV-8, INV-9, INV-11, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, fixtures/ceap/README.md, docs/testing.md]
after: []
refined: true
hitl: false
risk: high
---

# A Coleta da CEAP vira pacote

## Description

O job de ingestão baixa os últimos 4 anos da CEAP, guarda cada CSV no raw por conteúdo e grava o pacote `collections_ceap` com manifesto e `_LATEST`. Esta história cria os contratos proto do `Manifest` e do `collections_ceap`, a biblioteca de protocolo em Python e a imagem da ingestão.

## Requirements

- **E01-REQ-01 — Coleta dos últimos 4 anos:** QUANDO o job de ingestão roda, o job deve baixar `Ano-<ano>.csv.zip` de cada um dos últimos 4 anos, contando o ano corrente.
- **E01-REQ-02 — Raw por conteúdo:** O job deve gravar o CSV extraído de cada zip em `rapadura-raw/ceap/<sha256 do CSV>.csv` (AD-25).
- **E01-REQ-03 — Raw imutável:** SE a chave raw já existe, ENTÃO `put_raw_if_absent` deve manter os bytes originais em `file://` e no S3 local (P0-004).
- **E01-REQ-04 — Pacote da Coleta:** QUANDO a Coleta termina, o job deve gravar `ingestion/collections_ceap/v1/<run_id>/` sob `RAPADURA_STORAGE_URI`.
- **E01-REQ-05 — Ordem de escrita:** `PackageWriter.commit` deve gravar `_manifest.json` depois dos Parquet e `_LATEST` depois do manifesto.
- **E01-REQ-05 — Conteúdo do `_LATEST`:** O `_LATEST` deve conter só o run id.
- **E01-REQ-06 — Run id:** `new_run_id` deve formar o run id com o início em UTC e 4 hex, a partir do relógio e do gerador injetados (B-1).
- **E01-REQ-07 — Manifesto:** O produtor deve gravar `_manifest.json` como `rapadura.package.v1.Manifest` em proto3 JSON com os campos do arch-epic (AD-30).
- **E01-REQ-07 — Arquivos no manifesto:** Cada `File` do manifesto deve trazer `row_count`, `size_bytes` e o SHA-256 do arquivo gravado.
- **E01-REQ-08 — Origem:** O pacote deve trazer `source_files.parquet` com uma linha por ano, com `source_url` e `raw_key` (P1-012).
- **E01-REQ-09 — Dinheiro em centavos:** O job deve converter `49.9` em 4990, `-3393.53` em -339353 e `0` em 0 centavos, com aritmética inteira (AD-28).
- **E01-REQ-09 — Valor vazio:** QUANDO um valor de dinheiro está vazio, o job deve gravar null no campo `optional` correspondente (AD-28, AD-29).
- **E01-REQ-10 — Schema do contrato:** O job deve gravar cada Parquet com o schema que `arrow_schema` deriva do descriptor set (AD-14, AD-29).
- **E01-REQ-10 — Chave de registro:** O job deve gravar em `record_key` o valor que a AD-26 define para cada linha.
- **E01-REQ-19 — Logs com run id:** O job deve registrar cada evento como uma linha JSON com o campo `run_id`.
- **E01-REQ-20 — Imagem da ingestão:** QUANDO um PR muda `services/ingestion`, o CI deve construir a imagem `ghcr.io/rapadura-br/ingestion:<git-sha>` (AD-23).
- **E01-REQ-22 — Dado pessoal fora do pacote:** O `expenses.parquet` não deve conter as colunas `cpf` e `txtPassageiro` (AD-27).

## Invariants & Boundaries

- Binding invariants: `INV-6` (dado pessoal só como evidência), `INV-7` (sem credenciais), `INV-8` (raw imutável), `INV-9` (só open source), `INV-11` (contratos entre serviços), `INV-13` (código em inglês)
- Must not change: o comportamento de falha (manifesto ausente, hash divergente, nada mudou, `schema_mismatch`) fica para a história 2; nenhum teste de PR acessa o site da Câmara.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| REQ-01, 04, 05, 08 | Fixture dos 4 anos servida por HTTP local, S3 local | Run novo com `expenses.parquet`, `source_files.parquet` (4 linhas), `_manifest.json`, `_LATEST` = run id | Teste de integração em `services/ingestion` |
| REQ-02, 03 | Mesma chave raw gravada duas vezes com bytes diferentes | Bytes da primeira gravação, em `file://` e em S3 | P0-004, nos dois backends |
| REQ-06 | `fixed_clock` 2026-12-18T03:00:00Z, `hex_source` fixo | `20261218T030000Z-<4 hex>` | Teste unitário |
| REQ-07 | Pacote gravado | Manifesto lido como `Manifest`; hash e linhas de cada `File` batem | Teste de integração |
| REQ-09 | `49.9`, `-3393.53`, `0`, `""` em `vlrGlosa` | 4990, -339353, 0, null | P1-011, teste unitário |
| REQ-10 | Parquet gravado | Schema igual a `arrow_schema` de `Expense` e de `SourceFile` | P0-003 |
| REQ-10 | Duas linhas idênticas na fixture | Chaves com sufixo `:0` e `:1` | Teste unitário |
| REQ-19 | Rodada do job | Toda linha de stdout é JSON com `run_id` | Teste de integração |
| REQ-20 | PR que muda `services/ingestion` | Job de build da imagem verde | CI |
| REQ-22 | Schema do `expenses.parquet` | Sem `cpf` nem `txtPassageiro` | P0-003 |

Verify: `just ingestion::ci` e `just contracts::ci` passam, e o pacote gravado pela fixture abre no DuckDB com as 33 colunas do `Expense`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md, section Requirements
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, sections Story seam contracts, Component and state flows, AD-25 a AD-30
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14, AD-15, AD-16, AD-23, AD-24
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-003, P0-004, P1-011, P1-012; B-1, B-2
- fixtures — fixtures/ceap/README.md

## Notes

- Decision (2026-12-18): `plan_checkpoint`, porque a história cria o contrato, a biblioteca e o job ao mesmo tempo (Sofia).
- Assumption: a fixture recorta poucas linhas reais de cada ano, com valor vazio, negativo, linha de liderança e duas linhas idênticas; o recorte exato fica com o `bmad-build` (arch-epic, Spine impact and deferred).
- Risco alto: além dos critérios, abrir o pacote gerado no DuckDB e conferir à mão a soma de `net_value_cents` de um ano contra a soma de `vlrLiquido` do CSV da fixture.
