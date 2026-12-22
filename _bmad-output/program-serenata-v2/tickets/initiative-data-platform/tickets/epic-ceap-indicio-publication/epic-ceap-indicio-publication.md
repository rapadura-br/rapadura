---
type: epic
title: "Um Indício da CEAP é publicado"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13]
sources:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
companions:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
after: [epic-ceap-collection-package]
refined: false
risk: high
---

# Um Indício da CEAP é publicado

## Description

O serviço de inteligência lê o pacote `collections_ceap`, modela com DuckDB e dbt, verifica os dígitos do documento do fornecedor (OQ-9) e publica Indícios com id estável no pacote `publication`.

## Outcome

O autor roda o job de inteligência e vê Indícios da CEAP publicados com fonte, versão da Regra e id estável.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | habilitador |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | habilitador |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | habilitador |

## Invariants

- **INV-1 — Fonte obrigatória:** O serviço de inteligência deve anexar a versão da Regra e os registros-fonte a todo Indício.
- **INV-4 — Sobrenome fora do público:** SE um Vínculo se apoia só em sobrenome igual, ENTÃO o serviço de inteligência deve manter o Indício fora do perfil público.
- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício, ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Requirements

Rascunho para aprovação. As escolhas pendentes estão identificadas na [proposta](refinement-proposal.md#decisões-do-autor).

- **E02-REQ-01 — Coleta fixada:** QUANDO começa a rodada, o job deve resolver uma vez o `_LATEST` de `ingestion/collections_ceap/v1` pela biblioteca de contratos.
- **E02-REQ-02 — Coleta completa:** SE faltar `expenses.parquet` ou `source_files.parquet` no manifesto ou no armazenamento, ENTÃO o consumidor deve recusar a Coleta.
- **E02-REQ-03 — Integridade:** SE faltar manifesto ou divergir produtor, dataset, versão, run, schema ou hash, ENTÃO o job deve recusar a entrada antes do processamento.
- **E02-REQ-04 — Reconstrução:** QUANDO processa entradas, o job deve reconstruir em DuckDB descartável as camadas dbt `trusted/staging`, `trusted/intermediate`, `rules` e `refined` (AD-20).
- **E02-REQ-05 — Regra versionada:** O modelo `rule_ceap_invalid_supplier_document` deve declarar `rule_id`, `version` e `severity` fixa em `meta`.
- **E02-REQ-06 — Dígitos incorretos:** QUANDO o CPF ou CNPJ numérico completo em `supplier_document` falha nos dígitos verificadores, a Regra deve gerar um candidato por registro elegível.
- **E02-REQ-07 — Documento válido:** SE os dígitos conferem, com ou sem pontuação, ENTÃO a Regra deve ignorar o registro.
- **E02-REQ-08 — Documento inconclusivo:** SE o documento está vazio, mascarado, truncado, fora dos formatos aceitos ou só contém zeros, ENTÃO a Regra deve ignorá-lo.
- **E02-REQ-09 — Independência:** A Regra deve produzir os mesmos candidatos para qualquer valor líquido ou legislatura, inclusive ausências permitidas pelo contrato.
- **E02-REQ-10 — Político:** QUANDO existe `deputy_registration_id`, o serviço deve identificar o Político por `camara:<deputy_registration_id>`.
- **E02-REQ-11 — Atribuição:** SE falta o identificador direto ou o vínculo é `SURNAME_ONLY`, ENTÃO o serviço deve excluir o candidato da publicação.
- **E02-REQ-12 — Evidência:** O serviço deve citar para cada despesa sinalizada o dataset `collections_ceap`, a `raw_key` e a `record_key` da própria despesa (AD-17).
- **E02-REQ-13 — Lista vazia:** SE o candidato não tem evidências, ENTÃO o serviço deve excluí-lo da publicação.
- **E02-REQ-14 — Origem verificável:** SE uma referência não resolve uma despesa única do mesmo Político e seu arquivo na Coleta fixada, ENTÃO o job deve falhar.
- **E02-REQ-15 — Identidade:** Uma única macro dbt deve calcular o SHA-256 hexadecimal minúsculo de `rule_id|politician_id|k1,k2,…` com as `record_key` ordenadas por bytes (AD-19).
- **E02-REQ-16 — Estabilidade:** QUANDO apenas a ordem das evidências, a versão da Regra ou o run muda, o serviço deve preservar o id do Indício.
- **E02-REQ-17 — Conteúdo:** O serviço deve publicar por Indício id, Político, id e versão da Regra, gravidade, evidências, `match_basis = DIRECT_ID` e `needs_rereview`.
- **E02-REQ-18 — Minimização:** O job deve manter nomes, documentos pessoais e texto bruto da despesa fora da publicação e dos logs.
- **E02-REQ-19 — Contrato:** O produtor deve gravar `politicians.parquet` e `indicios.parquet` com schemas Arrow derivados do descriptor de `rapadura.publication.v1`, mesmo sem achados (AD-14).
- **E02-REQ-20 — Linhagem:** O escritor deve registrar em `inputs` produtor, dataset, run e SHA-256 dos bytes originais do manifesto de cada entrada efetivamente lida.
- **E02-REQ-21 — Publicação:** O produtor deve gravar Parquets e depois `_manifest.json` em novo `intelligence/publication/v1/<run_id>/`, atualizando `_LATEST` por último (AD-15).
- **E02-REQ-22 — Primeira publicação:** SE não existe publicação anterior e as entradas são válidas, ENTÃO o job deve publicar o primeiro run.
- **E02-REQ-23 — Repetição:** SE os runs e a versão da Regra permanecem iguais e íntegros, ENTÃO o job deve sair com 0 sem gravar pacote.
- **E02-REQ-24 — Reavaliação:** QUANDO muda um run de entrada ou aumenta a versão da Regra, o job deve reprocessar mesmo sem mudança nas demais entradas.
- **E02-REQ-25 — Falha:** SE falha a leitura, validação, transformação ou escrita, ENTÃO o job deve sair com 1 preservando o último `_LATEST` de publicação.
- **E02-REQ-26 — Antes da revisão:** SE nunca consumiu decisões e inexiste ponteiro do web, ENTÃO o job deve usar uma fonte vazia sem inventar um run.
- **E02-REQ-27 — Decisões:** QUANDO existe `web/review_decisions/v1/_LATEST`, o job deve fixar o snapshot completo como fonte dbt pelo id do Indício (AD-20).
- **E02-REQ-28 — Snapshot perdido:** SE o ponteiro desaparece após consumo ou aponta para pacote incompleto ou corrompido, ENTÃO o job deve falhar.
- **E02-REQ-29 — Nova revisão:** SE a versão decidida é inferior à publicada, ENTÃO o serviço deve marcar `needs_rereview = true`.
- **E02-REQ-30 — Sem pendência de nova revisão:** SE falta decisão ou a versão coincide, ENTÃO o serviço deve publicar `needs_rereview = false`.
- **E02-REQ-31 — Observabilidade:** O job deve registrar eventos em linhas JSON com `ts`, `level`, `service`, `run_id`, `event` e duração ao terminar.
- **E02-REQ-32 — Verificação:** O CI de inteligência deve executar `dbt build` com testes unitários e de dados sobre a fixture local, sem acessar a Câmara.

## Story Coverage Matrix

Corte provisório. Os números abreviam `E02-REQ-nn`. Os OKRs são indiretos em todas as histórias.

| História | Resultado observável | Requisitos | Invariantes |
| --- | --- | --- | --- |
| S1 | Uma despesa sintética vira Indício rastreável | 01, 04–08, 10–13, 15–22, 26, 30–32 | INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13 |
| S2 | Repetições e falhas preservam a publicação | 02–03, 14, 20–25 | INV-1, INV-10, INV-11, INV-13 |
| S3 | A publicação pede nova revisão na troca de versão | 16–17, 20, 23–30 | INV-1, INV-6, INV-10, INV-11, INV-13 |
| S4 | A Coleta produzida pelo E01 mantém a rastreabilidade | 01–03, 06–12, 14–16, 19–20, 32 | INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13 |

## Done when

- A fixture do E01 atravessa o job independente até o pacote v1. Cada Indício resolve a despesa e o arquivo de origem do run registrado.
- O pacote exclui atribuição por sobrenome, evidência vazia e documento inconclusivo. O contrato confere inclusive com zero Indícios.
- A repetição sai com 0 sem escrita. A falha sai com 1 sem trocar o ponteiro. Uma reconstrução com as mesmas chaves preserva os ids.
- A nova versão da Regra, sozinha, atualiza a versão publicada e marca decisões anteriores para nova revisão.
- Passam P0-002, P0-003 para `publication`, P0-005 e P0-009 (gate E02), além das parcelas de P0-001, P1-001 e P1-002 descritas na proposta.

## Boundaries

- Non-goal: outras Regras, CEAPS e bases externas (INIT-02), Splink (INIT-04), interface e agendamento (E03 e E04).
- Touch point: `collections_ceap`, `Manifest` e protocolo compartilhado — owner: epic-ceap-collection-package. O E02 estende o escritor para aceitar entradas sem alterar a ingestão.
- Touch point: `contracts/proto/rapadura/publication/v1/` e `services/intelligence/` — owner: epic-ceap-indicio-publication. Sem acesso ao raw, à Câmara ou ao Postgres.
- Touch point: `review_decisions`, carga, revisão e perfil — owner: epic-review-and-minimal-profile. O web aplica a decisão imediatamente, mostra “não verificado” sem decisão e nunca apresenta culpa (AD-21, INV-2, INV-3).

## Risks

- **R-019 e R-005** — Máscaras e lideranças podem gerar atribuição indevida. Testar a tabela de documentos e inspecionar a saída final, inclusive com candidatos injetados.
- **R-009 e R-004** — Uma chave instável perde a associação com a decisão. Comparar vetores fixos, reconstruções e versões antes de integrar o E01.
- **R-003, R-006 e R-008** — Um pacote parcial, incompatível ou repetido pode substituir a última saída válida. Injetar falhas no armazenamento e conferir ponteiro e manifesto.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/initiative-data-platform.md
- prd-program — _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md, INIT-01 e Onda 0
- arch-enterprise — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md, AD-2 a AD-4 e AD-11
- arch-spine — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-20, OQ-9 e OQ-10
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- proposal — [Comparação, histórias e decisões](refinement-proposal.md)

## Notes

- Decision (2026-12-18): o autor escolheu `ceap_invalid_supplier_document` (OQ-9) e excluiu documentos vazios ou mascarados (handoff, P0-009).
- Assumption: os requisitos refletem as recomendações ainda abertas na proposta, inclusive formatos, identidade do Político, contrato mínimo e início sem snapshot.
- Source conflict: AD-18 só compara runs. REQ-23 e REQ-24 propõem incluir a versão da Regra, inclusive quando a publicação anterior está vazia. Autor e Winston precisam conciliar AD-18 e AD-20.
- Open question: como acordar o formato mínimo de leitura com E03 antes de seu primeiro snapshot? Ver S3 e decisões do autor.
- Waits on E01 because: AD-26 determina as chaves reais da AD-19. AD-28 e AD-29 afetam os exemplos de integração. Nenhuma das três é fixada aqui.
- Parked: OKR-1, OKR-2 e OKR-3 mantêm as medidas do programa. A Onda 0 habilita os três sem medir conversão nesta entrega.
