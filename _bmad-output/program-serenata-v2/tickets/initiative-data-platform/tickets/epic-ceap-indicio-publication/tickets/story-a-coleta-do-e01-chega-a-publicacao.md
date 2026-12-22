---
id: 4
type: story
title: "A Coleta do E01 chega à publicação"
parent: epic-ceap-indicio-publication
covers: [E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-06, E02-REQ-07, E02-REQ-08, E02-REQ-09, E02-REQ-10, E02-REQ-11, E02-REQ-12, E02-REQ-14, E02-REQ-15, E02-REQ-16, E02-REQ-19, E02-REQ-20, E02-REQ-32]
invariants: [INV-1, INV-4, INV-6, INV-9, INV-10, INV-11, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, fixtures/ceap/README.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/collections_ceap/v1/expense.proto, contracts/proto/rapadura/collections_ceap/v1/source_file.proto]
after: [3, "1.1"]
refined: true
hitl: false
risk: high
---

# A Coleta do E01 chega à publicação

## Description

Após S3 e a mudança do PR #15, o autor rastreia cada Indício até a despesa e o arquivo do pacote produzido pelo E01.

## Requirements

- **E02-REQ-01 — Coleta fixada:** O job deve consumir o run publicado pelo produtor do E01.
- **E02-REQ-02 — Coleta completa:** SE faltar um arquivo obrigatório desse run, ENTÃO o leitor deve recusar a entrada.
- **E02-REQ-03 — Integridade:** SE os bytes divergirem do manifesto, ENTÃO o leitor deve rejeitar o pacote.
- **E02-REQ-06 — Dígitos incorretos:** O produtor deve distinguir despesas sinalizadas com chaves diferentes do mesmo fornecedor.
- **E02-REQ-07 — Documento válido:** A Regra deve aceitar o documento válido com pontuação irregular.
- **E02-REQ-08 — Documento inconclusivo:** SE o documento vier mascarado no CSV, ENTÃO o pacote deve omitir o achado.
- **E02-REQ-09 — Independência:** A classificação deve permanecer igual sob variações permitidas de sinal e legislatura.
- **E02-REQ-10 — Político:** O Indício deve identificar o cadastro da linha original.
- **E02-REQ-11 — Atribuição:** SE a linha representar liderança sem cadastro, ENTÃO a publicação deve excluí-la.
- **E02-REQ-12 — Evidência:** A inteligência deve preservar as chaves recebidas do E01.
- **E02-REQ-14 — Origem verificável:** O leitor deve localizar uma única despesa do Político e seu arquivo de origem por evidência.
- **E02-REQ-15 — Identidade:** A macro deve reproduzir o vetor calculado sobre as chaves fornecidas pelo pacote.
- **E02-REQ-16 — Estabilidade:** QUANDO o E01 reconstruir a Coleta com as mesmas chaves, o job deve reproduzir os ids.
- **E02-REQ-19 — Contrato:** O pacote integrado deve respeitar o descriptor de publicação.
- **E02-REQ-20 — Linhagem:** O manifesto de saída deve identificar os bytes do manifesto de entrada.
- **E02-REQ-32 — Verificação:** O CI deve executar a integração local sem consultar a Câmara.

## Invariants & Boundaries

- Binding invariants: INV-1 — fonte, INV-4 — sobrenome, INV-6 — dados pessoais, INV-9 — código aberto, INV-10 — independência, INV-11 — contratos, INV-13 — inglês
- Must not change: Reexecutar os testes de S1 para exclusões e documentos. A entrega ao E03 é o pacote de teste, sem exigir a interface.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| 01–03, 20 | Pacote sintético do PR #15 e cópias sem cada Parquet ou com bytes alterados | Somente o íntegro é aceito. Run e hash do manifesto conferem | Integração local |
| 06–11 | Duas despesas elegíveis, controle válido irregular, máscara e liderança. Variar sinal e legislatura nula | Dois achados diretos em cada variante, sem exposição de documentos | DuckDB |
| 12, 14 | Cada evidência publicada | Uma despesa do mesmo cadastro, arquivo e URL do ZIP correspondentes, sem ler o raw | Junção com Expense e SourceFile |
| P0-005 · 15–16 | Reconstrução com linhas repetidas e mesmo document_id | Chaves opacas distintas preservadas. Mesmos ids com a mesma Regra, Político e chaves | Vetores e comparação entre runs |
| P0-003 · 19 | Saída integrada | Ambos os schemas correspondem ao descriptor de publicação | Teste de contrato |
| P2-001 | Dependências dos serviços | Nenhum import entre serviços fora de contracts | Análise estática |
| 32 | Fixture sintética do E01 | dbt build passa sem serviços externos | CI local |
| INV-10, INV-11, INV-13 | Job isolado | Só contratos versionados entre serviços e código em inglês | CI e revisão do diff |
| INV-9 | Fixture local | Apenas ferramentas abertas e fontes gratuitas | Revisão de dependências |

Verify: Resolver cada evidência na Coleta de teste do E01 e comparar ids após reconstrução. Executar `just contracts::ci` e `just intelligence::ci`. Executar também `just ingestion::ci`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-20
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-005, P0-003, P2-001
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, AD-25, AD-26 e AD-28 a AD-30 (PR #15)
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest
- contract — contracts/proto/rapadura/collections_ceap/v1/expense.proto, Expense
- contract — contracts/proto/rapadura/collections_ceap/v1/source_file.proto, SourceFile

## Notes

- Resolved (2026-12-22): O contrato, o produtor e a fixture do E01 já incorporam a mudança do PR #15? Sim: o PR #15 entrou na main em 2026-12-22, com `content_sha256`, chave de 11 valores e legislatura opcional.
- Assumption: risco alto por troca de autoria entre linhas. Conferir manualmente dois cadastros distintos com o mesmo fornecedor contra os registros de origem.
