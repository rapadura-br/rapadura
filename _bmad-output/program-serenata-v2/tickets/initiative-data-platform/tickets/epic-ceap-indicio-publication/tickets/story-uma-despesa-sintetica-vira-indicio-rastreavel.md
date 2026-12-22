---
id: 1
type: story
title: "Uma despesa sintética vira Indício rastreável"
parent: epic-ceap-indicio-publication
covers: [E02-REQ-01, E02-REQ-04, E02-REQ-05, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-10, E02-REQ-11, E02-REQ-12, E02-REQ-13, E02-REQ-15, E02-REQ-16, E02-REQ-17, E02-REQ-18, E02-REQ-19, E02-REQ-20, E02-REQ-21, E02-REQ-22, E02-REQ-26, E02-REQ-30, E02-REQ-31, E02-REQ-32]
invariants: [INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/collections_ceap/v1/expense.proto, contracts/proto/rapadura/collections_ceap/v1/source_file.proto]
after: []
refined: true
hitl: false
risk: high
---

# Uma despesa sintética vira Indício rastreável

## Description

Com uma Coleta sintética, o autor inspeciona o primeiro Indício sem esperar pelo PR #15. S2 reutiliza o job e o pacote de S1.

## Requirements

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

## Invariants & Boundaries

- Binding invariants: INV-1 — fonte, INV-4 — sobrenome, INV-6 — dados pessoais, INV-9 — código aberto, INV-10 — independência, INV-11 — contratos, INV-13 — inglês
- Must not change: Conferir também que a ingestão mantém inputs vazio e que o novo escritor usa o Manifest existente.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| P0-009 · 06–08 | CPF e CNPJ com e sem pontuação, zero inicial e separadores irregulares | Válidos → 0. Primeiro ou segundo dígito errado → 1 por despesa | Unidade dbt |
| P0-009 · 08 | Vazio, máscara, zeros ou tamanho errado | Zero candidatos em todos os casos | Unidade dbt |
| 08 | Letras ou símbolos fora da pontuação admitida | Zero candidatos | Unidade dbt |
| P0-002 · 11, 13 | Candidatos por sobrenome e sem evidência junto de um direto | Somente o direto com evidência em indicios.parquet | Integração |
| P0-005 · 15–16 | Vetores com uma, várias e repetidas chaves | Mesmo id após permuta ou reconstrução. Outra chave, Regra ou Político muda o id | Macro e vetores fixos |
| P0-003 · 19 | Dois Parquets com e sem achados | Tipos, nulabilidade, enum textual e lista de estruturas conforme descriptor, sem tipos proibidos | Arrow, buf lint e buf breaking contra main |
| P3-002 · 31 | Eventos do job | JSON por linha com ts, level, service, run_id e event | Unidade |
| 01, 04–05, 10–12, 17–18 | Uma despesa elegível e uma liderança sem cadastro, banco limpo | Uma resolução, quatro camadas, um Político com prefixo camara: e um Indício v1 LOW com dataset e chaves exatas. Sem nomes, documentos ou texto bruto no pacote e logs | DuckDB e logs |
| 20–22, 26, 30–32 | Destino vazio sem decisões | Parquets antes do manifesto, ponteiro por último. Só a Coleta em inputs com hash dos bytes. Sem nova revisão. Duração no evento final | Integração e dbt build local |
| INV-10, INV-11, INV-13 | Job isolado | Só contratos versionados entre serviços e código em inglês | CI e revisão do diff |
| INV-9 | Fixture local | Apenas ferramentas abertas e fontes gratuitas | Revisão de dependências |

Verify: Inspecionar no DuckDB o pacote inicial e o pacote vazio, os vetores de identidade e a ausência de dados pessoais nos logs. Executar `just contracts::ci` e `just intelligence::ci`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-20
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-009, P0-002, P0-005, P0-003, P3-002
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest
- contract — contracts/proto/rapadura/collections_ceap/v1/expense.proto, Expense
- contract — contracts/proto/rapadura/collections_ceap/v1/source_file.proto, SourceFile

## Notes

- Decision (2026-12-22, Winston, com a delegação do autor): campos de saída da S1. `Politician`: `politician_id`. `Indicio`: `id`, `politician_id`, `rule_id`, `rule_version`, `severity`, `evidence` (lista de `dataset`, `raw_key`, `record_key`), `match_basis`, `needs_rereview`. É o mínimo da AD-17 do arch-spine. Nome, partido e dados da despesa para o perfil entram quando o E03 for refinado, como campos novos: acrescentar campo não quebra o `buf breaking`, e cada um passa pela INV-6 nesse momento.
- Assumption: risco alto por falso positivo contra um parlamentar. Inspecionar separadamente o pacote com um leitor que desconheça a fixture e reconstruir a evidência citada.
