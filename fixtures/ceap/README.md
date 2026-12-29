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
| Código da Câmara para fornecedor estrangeiro (`000.000.000/0001-0`), que não é um CNPJ | 2023, linha 3 |

Duas edições sobre os dados reais:

- **Linha repetida:** os quatro arquivos reais não têm duas linhas idênticas, então uma linha real foi copiada.
- **Dado pessoal fictício:** `cpf`, `txtPassageiro` e o nome e o CPF de fornecedor pessoa física são inventados. O formato é o da fonte.

Fornecedor sem documento (`txtCNPJCPF` vazio) e documento mascarado (com `*`) não existem nos quatro arquivos reais. Para esses casos do R-019, use `rapadura_testing.documents`.

## Da Coleta à publicação (E01 → E02)

Na raiz do repositório, rode `just intelligence::ci` para verificar a integração e a cobertura do serviço. Para investigar só a matriz do E01, use `just intelligence::test -k e01`. O recorte mantém o limite de 80% do serviço inteiro e pode sair com erro de cobertura mesmo quando todos os casos passam.

O `just` prepara o ambiente da ingestão com o lockfile antes de iniciar os testes em paralelo. Cada teste usa uma raiz temporária `file://`. O adaptador `build_collection.py` roda via `uv` offline no Python 3.15 da ingestão. Ele adapta os CSVs de 2023 e 2024 em memória e entrega os ZIPs ao ponto de entrada do E01 sem consultar a Câmara. O Python 3.14 da inteligência lê o pacote gerado e executa o `dbt build`.

- Dois cadastros sintéticos (`001` e `002`) têm despesas do mesmo fornecedor com um CNPJ sintético de dígito errado (`012.345.670/0019-6`), inclusive os dois no mesmo ZIP de 2024. A auditoria confere o cadastro, a linha e a URL do ZIP de cada evidência. Os controles são um CNPJ válido com pontuação irregular, o código de fornecedor estrangeiro da linha 3 de 2023, a máscara da fábrica e uma liderança sem cadastro, com `nuDeputadoId` preenchido e CNPJ inválido.
- O sinal do líquido e a presença da legislatura variam entre Coletas. Em outro cenário, as duas linhas idênticas de 2024 recebem o mesmo cadastro. As duas ocorrências mantêm chaves e IDs distintos e estáveis após a reconstrução.
- A suíte confere os schemas e a linhagem, repete o run intacto e altera apenas os bytes do manifesto. Também remove ou altera cada Parquet de entrada em testes isolados e verifica que nenhum pacote é publicado em caso de falha.

## Da Coleta ao perfil público (os três serviços)

`with_site.py` sobe em `127.0.0.1` uma cópia local do site da Câmara, com estas amostras, e roda um comando contra ela: `python3 fixtures/ceap/with_site.py just run-pipeline`, ou `just run-pipeline-fixture`. É a entrada do E2E da AD-24.

- As linhas reais não geram Indício. Por isso cada ano ganha uma despesa sintética do cadastro `001` ("Fixture Deputy 001"), com um CNPJ sintético de dígito errado. Nenhum parlamentar real recebe um Indício de teste.
- Um ano sem amostra própria reusa a mais nova, com o `numAno` trocado. Assim o fluxo não depende da data em que roda.

## Regras

- Só dados públicos da Câmara, com CPF e nome de pessoa física trocados por valores fictícios. Nomes de parlamentares ficam.
- Inclua os casos da tabela de documentos de fornecedor (R-019) que existirem na fonte.
- Toda mudança aqui dispara os workflows de ingestion, intelligence e web.
