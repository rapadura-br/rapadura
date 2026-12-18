# fixtures/ceap

Amostra pequena do arquivo da CEAP. É a entrada de todos os testes da ingestão e do E2E (AD-24). A primeira história do E01 adiciona o arquivo. Os testes de PR nunca acessam o site da Câmara (R-021): o canário noturno do E04 faz isso.

Regras:

- Só dados públicos da Câmara, sem dado pessoal além do que o arquivo original já publica.
- Inclua os casos da tabela de documentos de fornecedor (R-019): válido, dígito errado, vazio e mascarado.
- Toda mudança aqui dispara os workflows de ingestion, intelligence e web.
