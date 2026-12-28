---
type: epic
title: "Um Indício da CEAP é publicado"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13]
sources:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
companions:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
after: []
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
- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício nem identificação pública do mandato (nome parlamentar, partido e UF), ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Requirements

As decisões de 22/12/2026 estão em Notes. As propostas em aberto ficam fora do aceite até a decisão. S1 e S2 usam o Manifest atual.

- **E02-REQ-01 — Coleta fixada:** QUANDO começa a rodada, o job deve resolver uma vez o `_LATEST` de `ingestion/collections_ceap/v1` pela biblioteca de contratos.
- **E02-REQ-02 — Coleta completa:** SE faltar `expenses.parquet` ou `source_files.parquet` no manifesto ou no armazenamento, ENTÃO o consumidor deve recusar a Coleta.
- **E02-REQ-03 — Integridade:** SE faltar manifesto ou divergir produtor, dataset, versão, run, schema ou hash, ENTÃO o job deve recusar a entrada antes do processamento.
- **E02-REQ-04 — Reconstrução:** QUANDO processa entradas, o job deve reconstruir em DuckDB descartável as camadas dbt `trusted/staging`, `trusted/intermediate`, `rules` e `refined` (AD-20).
- **E02-REQ-05 — Regra versionada:** O modelo `rule_ceap_invalid_supplier_document` deve declarar `rule_id = ceap_invalid_supplier_document`, `version = 2` e `severity = LOW` fixa em `meta`.
- **E02-REQ-06 — Dígitos incorretos:** QUANDO o CPF ou CNPJ numérico completo em `supplier_document` falha nos dígitos verificadores, a Regra deve gerar um candidato por registro elegível.
- **E02-REQ-07 — Documento válido:** SE os dígitos conferem, com ou sem pontuação, ENTÃO a Regra deve ignorar o registro.
- **E02-REQ-08 — Documento inconclusivo:** SE o documento estiver ausente, vazio, mascarado, incompleto, não numérico, só com zeros, com 14 dígitos e os 12 primeiros zerados, ou com comprimento inválido, ENTÃO a Regra deve ignorá-lo.
- **E02-REQ-09 — Independência:** A Regra deve classificar a despesa independentemente da legislatura, sem ler `net_value_cents` (AD-28 e AD-29).
- **E02-REQ-10 — Político:** QUANDO existe `deputy_registration_id`, o serviço deve identificar o Político por `camara:<deputy_registration_id>`.
- **E02-REQ-11 — Atribuição:** SE falta `deputy_registration_id` (inclusive em liderança) ou o vínculo é `SURNAME_ONLY`, ENTÃO o serviço deve excluir o candidato da publicação.
- **E02-REQ-12 — Evidência:** O serviço deve citar `collections_ceap`, `raw_key` e a `record_key` opaca da própria despesa, sem recalculá-la (AD-17 e AD-26).
- **E02-REQ-13 — Lista vazia:** SE o candidato não tem evidências, ENTÃO o serviço deve excluí-lo da publicação.
- **E02-REQ-14 — Origem verificável:** Cada referência deve resolver uma única despesa do mesmo Político e seu arquivo na Coleta fixada.
- **E02-REQ-15 — Identidade:** Uma única macro dbt deve calcular o SHA-256 hexadecimal minúsculo de `rule_id|politician_id|k1,k2,…` com as `record_key` ordenadas por bytes (AD-19).
- **E02-REQ-16 — Estabilidade:** QUANDO apenas a ordem das evidências, a versão da Regra ou o run muda, o serviço deve preservar o id do Indício.
- **E02-REQ-17 — Conteúdo:** O produtor deve identificar o Político de cada Indício no pacote de saída para o E03.
- **E02-REQ-18 — Minimização:** O job deve manter nomes, documentos pessoais e texto bruto da despesa fora da publicação e dos logs.
- **E02-REQ-19 — Contrato:** O produtor deve gravar `politicians.parquet` e `indicios.parquet` com schemas Arrow derivados do descriptor de `rapadura.publication.v1`, mesmo sem achados (AD-14).
- **E02-REQ-20 — Linhagem:** O escritor deve registrar em `inputs` produtor, dataset, run e SHA-256 dos bytes originais do manifesto de cada entrada efetivamente lida.
- **E02-REQ-21 — Publicação:** O produtor deve gravar Parquets e depois `_manifest.json` em novo `intelligence/publication/v1/<run_id>/`, atualizando `_LATEST` por último (AD-15).
- **E02-REQ-22 — Primeira publicação:** SE não existe publicação anterior e as entradas são válidas, ENTÃO o job deve publicar o primeiro run.
- **E02-REQ-23 — Repetição:** SE os runs e a versão da Regra permanecem iguais e íntegros, ENTÃO o job deve sair com 0 sem gravar pacote.
- **E02-REQ-24 — Reavaliação:** QUANDO muda um run de entrada, o job deve reprocessar a rodada.
- **E02-REQ-25 — Falha:** SE falha a leitura, validação, transformação ou escrita, ENTÃO o job deve sair com 1 preservando o último `_LATEST` de publicação.
- **E02-REQ-26 — Antes da revisão:** SE nunca consumiu decisões e inexiste ponteiro do web, ENTÃO o job deve usar uma fonte vazia sem inventar um run.
- **E02-REQ-27 — Decisões:** QUANDO existe `web/review_decisions/v1/_LATEST`, o job deve fixar o snapshot completo como fonte dbt pelo id do Indício (AD-20).
- **E02-REQ-28 — Snapshot perdido:** SE o ponteiro desaparece após consumo ou aponta para pacote incompleto ou corrompido, ENTÃO o job deve falhar.
- **E02-REQ-29 — Nova revisão:** SE a versão decidida é inferior à publicada, ENTÃO o serviço deve marcar `needs_rereview = true`.
- **E02-REQ-30 — Sem pendência de nova revisão:** SE falta decisão ou a versão coincide, ENTÃO o serviço deve indicar ausência de nova revisão pendente (`needs_rereview = false`).
- **E02-REQ-31 — Observabilidade:** O job deve registrar eventos em linhas JSON com `ts`, `level`, `service`, `run_id`, `event` e duração ao terminar.
- **E02-REQ-32 — Verificação:** O CI de inteligência deve executar `dbt build` com testes unitários e de dados sobre a fixture local, sem acessar a Câmara.

## Story Coverage Matrix

Corte aprovado em 22/12/2026. Os OKRs são indiretos em todas as histórias.

| História | Resultado observável | Requisitos | Invariantes | OKRs |
| --- | --- | --- | --- | --- |
| S1 | Uma despesa sintética vira Indício rastreável | E02-REQ-01, E02-REQ-04, E02-REQ-05, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-10, E02-REQ-11, E02-REQ-12, E02-REQ-13, E02-REQ-15, E02-REQ-16, E02-REQ-17, E02-REQ-18, E02-REQ-19, E02-REQ-20, E02-REQ-21, E02-REQ-22, E02-REQ-26, E02-REQ-30, E02-REQ-31, E02-REQ-32 | INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13 | Indiretos (Parked) |
| S2 | Repetições e falhas preservam a publicação | E02-REQ-02, E02-REQ-03, E02-REQ-14, E02-REQ-20, E02-REQ-21, E02-REQ-22, E02-REQ-23, E02-REQ-24, E02-REQ-25 | INV-1, INV-10, INV-11, INV-13 | Indiretos (Parked) |
| S3 | A publicação pede nova revisão na troca de versão | E02-REQ-16, E02-REQ-17, E02-REQ-20, E02-REQ-23, E02-REQ-24, E02-REQ-25, E02-REQ-26, E02-REQ-27, E02-REQ-28, E02-REQ-29, E02-REQ-30 | INV-1, INV-6, INV-10, INV-11, INV-13 | Indiretos (Parked) |
| S4 | A Coleta produzida pelo E01 mantém a rastreabilidade | E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10, E02-REQ-11, E02-REQ-12, E02-REQ-14, E02-REQ-15, E02-REQ-16, E02-REQ-19, E02-REQ-20, E02-REQ-32 | INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13 | Indiretos (Parked) |

## Done when

- A fixture do E01 atravessa o job independente até o pacote v1. Cada Indício resolve a despesa e o arquivo de origem do run registrado.
- O pacote exclui atribuição por sobrenome, evidência vazia e documento inconclusivo. O contrato confere inclusive com zero Indícios.
- A repetição sai com 0 sem escrita. A falha sai com 1 sem trocar o ponteiro. Uma reconstrução com as mesmas chaves preserva os ids.
- A publicação marca decisões de versão anterior para nova revisão. O disparo por mudança isolada de versão depende do acordo de S3.
- Passam P0-002, P0-003 para `publication`, P0-005 e P0-009 (gate E02), além das parcelas de P0-001, P1-001 e P1-002 descritas em S2 e S3.

## Boundaries

- Non-goal: outras Regras, CEAPS e bases externas (INIT-02), Splink (INIT-04), interface e agendamento (E03 e E04).
- Touch point: `collections_ceap`, `Manifest` e protocolo compartilhado — owner: epic-ceap-collection-package. O E02 estende o escritor para aceitar entradas sem alterar a ingestão.
- Touch point: `contracts/proto/rapadura/publication/v1/` e `services/intelligence/` — owner: epic-ceap-indicio-publication. Sem acesso ao raw, à Câmara ou ao Postgres.
- Touch point: `review_decisions`, carga, revisão e perfil — owner: epic-review-and-minimal-profile. O web aplica a decisão imediatamente, mostra “não verificado” sem decisão e nunca apresenta culpa (AD-21, INV-2, INV-3).

## Risks

- **R-019 e R-005** — Máscaras e lideranças podem gerar atribuição indevida. Testar os casos de documentos e inspecionar a saída final, inclusive com candidatos injetados.
- **R-009 e R-004** — Uma chave instável perde a associação com a decisão. Comparar vetores fixos, reconstruções e versões antes de integrar o E01.
- **R-003, R-006 e R-008** — Um pacote parcial, incompatível ou repetido pode substituir a última saída válida. Injetar falhas no armazenamento e conferir ponteiro e manifesto.

## References

- parent — _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md
- prd-program — _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md, INIT-01 e Onda 0
- arch-enterprise — _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md, AD-2 a AD-4 e AD-11
- arch-spine — _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-20, OQ-9 e OQ-10
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- architecture — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, AD-25, AD-26 e AD-28 a AD-30 (revisão do PR #15)
- test-design — _bmad-output/test-artifacts/test-design/test-design-architecture.md, R-003 a R-009 e R-019
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-002, P0-003, P0-005 e P0-009
- proposal — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/refinement-proposal.md, Qual Regra atravessa a Onda 0?

## Notes

- Decision (2026-12-18): o autor escolheu `ceap_invalid_supplier_document` (OQ-9) e excluiu documentos vazios ou mascarados (handoff, P0-009).
- Decision (2026-12-22): o autor aprovou S1 → S2 → S3 → S4. S1 e S2 usam pacotes sintéticos agora, sem esperar pelo PR #15. S2 usa o job de S1. S3 usa a repetição segura de S2 e aguarda acordo com E03 sobre o snapshot, sem depender da entrega do E03. S4 testa o fluxo de S3 com o pacote de E01. Só S4 aguarda a mudança do PR #15.
- Decision (2026-12-22): o autor aprovou LOW fixa na versão 1 (REQ-05), a exclusão dos documentos inconclusivos (REQ-08) e das despesas sem cadastro direto, inclusive lideranças (REQ-11).
- Decision (2026-12-22): o autor aprovou AD-25, AD-26, AD-28, AD-29 e AD-30 da [arquitetura do E01](../epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md) na revisão do PR #15. Valem o CSV extraído e a reutilização da chave por conteúdo, a chave de registro opaca para E02, os centavos com sinal da fonte, a nulabilidade por `optional` e o hash dos bytes armazenados do manifesto. A cópia local pode anteceder essa revisão.
- Decision (2026-12-22, Winston, com a delegação do autor): a S1 publica o mínimo da AD-17, `Politician(politician_id)` e `Indicio(id, politician_id, rule_id, rule_version, severity, evidence[], match_basis, needs_rereview)` com `Evidence(dataset, raw_key, record_key)`. Campos para o perfil do E03 entram depois como campos novos, que não quebram o `buf breaking`.
- Decision (2026-12-22, Winston, com a delegação do autor): uma referência sem origem única interrompe a rodada com código 1 e mantém a última publicação (INV-1).
- Resolved (2026-12-23): S3 · E02-REQ-27 — formato = D2 do E03 (aprovado em 2026-12-22). Pergunta original: Qual formato o E03 adotará? A proposta prevê uma decisão vigente por `indicio_id`, versão inteira e rejeição de duplicata ou versão futura.
- Resolved (2026-12-23): S3 · E02-REQ-24 — a troca isolada de versão vem com código novo, e o S2 republica quando o `producerVersion` muda; sem campo novo no Manifest. Pergunta original: Como detectar mudança isolada de versão após saída vazia? A proposta para o responsável pelo protocolo é registrar a versão opcional no Manifest e reprocessar uma vez se ausente.
- Resolved (2026-12-23): E02-REQ-24 × AD-18 — snapshot novo muda `inputs` (AD-18 reprocessa); só versão da Regra muda `producerVersion` (S2). Conflito original: AD-18 e P1-002 encerram a rodada com runs iguais. A proposta de S3 reprocessa quando só muda a versão da Regra. Conciliar com a arquitetura antes de S3.
- Resolved (2026-12-22): o PR #15 já traz a legislatura anulável, a chave de 11 colunas e o `content_sha256` (commit 2020e04). S1 e S2 usam pacotes sintéticos; S4 confere o contrato depois do merge.
- Decision (2026-12-27, autor): a Regra passa à versão 2 (REQ-05 e REQ-08). No ensaio com a CEAP real de 2023 a 2026, a versão 1 gerou 33.773 Indícios em 834 deputados, todos vindos de cinco códigos que a Câmara usa no lugar do CNPJ (ramal, celular funcional, Correios, linha direta e fornecedor estrangeiro). Um CNPJ real tem o número da filial, a partir de 0001, nas posições 9 a 12; por isso 12 zeros iniciais nunca são um CNPJ. A versão 2 não encontra Indícios nesses anos.
- Assumption: Para E02-REQ-07 e E02-REQ-08, preservar zeros iniciais e reconhecer máscaras antes de retirar espaços, pontos, barras e hífens. Conferir 11 ou 14 dígitos ASCII, inclusive com pontuação irregular.
- Assumption: risco alto pela atribuição pública indevida. Além do aceite, auditar uma amostra sintética de ponta a ponta com um segundo leitor.
- Parked: OKR-1, OKR-2, OKR-3 mantêm as medidas do programa. A Onda 0 habilita os três sem medir conversão nesta entrega.
