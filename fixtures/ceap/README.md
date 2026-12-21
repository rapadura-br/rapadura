# fixtures/ceap

Amostra pequena do arquivo da CEAP. É a entrada de todos os testes da ingestão e do E2E (AD-24). Os testes de PR nunca acessam o site da Câmara (R-021): o canário noturno do E04 faz isso.

`Ano-2023.csv` a `Ano-2026.csv` são linhas cortadas de `https://www.camara.leg.br/cotas/Ano-<ano>.csv.zip` em 2026-12-18, com o BOM, as aspas e o cabeçalho originais. A fonte serve um zip por ano; os testes compactam o CSV na hora.

## Casos

A linha conta a partir da primeira linha de dados do arquivo da fixture.

| Caso | Onde |
| --- | --- |
| Liderança (sem `cpf` e sem `ideCadastro`) | 2023, linha 1 |
| Valor negativo e `vlrGlosa` vazia | 2023, linha 7 |
| `vlrRestituicao` e `datPagamentoRestituicao` preenchidas | 2024, linha 6 |
| `datEmissao` vazia | 2023, linha 6 |
| Valor com 0, 1 e 2 casas decimais | 2023, linhas 2 e 1 |
| `txtPassageiro` preenchido (prova que o nome não chega ao pacote, AD-27) | 2023, linha 4 |
| Linha repetida (chave `:0` e `:1`, AD-26) | 2024, linhas 2 e 3 |
| CNPJ com a máscara torta da fonte (`085.324.290/0013-1`), dígito certo | 2023, linha 1 |
| CPF com a máscara torta da fonte (`111.444.777/35  -`), dígito certo | 2023, linha 5 |
| CNPJ com dígito verificador errado | 2023, linha 3 |

Duas edições sobre os dados reais:

- **Linha repetida:** os quatro arquivos reais não têm duas linhas idênticas, então uma linha real foi copiada.
- **Dado pessoal fictício:** `cpf`, `txtPassageiro` e o nome e o CPF de fornecedor pessoa física são inventados. O formato é o da fonte.

Fornecedor sem documento (`txtCNPJCPF` vazio) e documento mascarado (com `*`) não existem nos quatro arquivos reais. Para esses casos do R-019, use `rapadura_testing.documents`.

## Regras

- Só dados públicos da Câmara, com CPF e nome de pessoa física trocados por valores fictícios. Nomes de parlamentares ficam.
- Inclua os casos da tabela de documentos de fornecedor (R-019) que existirem na fonte.
- Toda mudança aqui dispara os workflows de ingestion, intelligence e web.
