# E02 — Proposta de refinamento

**Recomendação para o autor em 22/12/2026.** Manter a OQ-9 e aprovar quatro histórias. A primeira entrega uma publicação inspecionável com uma única despesa sintética. A última prova que a mesma cadeia funciona com o pacote que o E01 realmente produz. O [ticket](epic-ceap-indicio-publication.md) continua em discussão.

## Qual Regra atravessa a Onda 0?

A [arquitetura da iniciativa](../../arch-spine-data-platform/arch-spine-data-platform.md#open-questions) registra a escolha de `ceap_invalid_supplier_document` em 18/12. O [handoff](../../../../../test-artifacts/test-design/rapadura-handoff.md) já especifica os casos centrais. A vantagem é poder explicar o resultado apontando para uma única linha, sem inferir quanto foi reembolsado.

**Limite da verificação.** Conferi as famílias de classificadores no [quadro publicado nos anais da ALAIC, pp. 23–24](https://www.alaic.org/wp-content/uploads/2022/03/GT-10-ALAIC-2018.pdf#page=23) e na [discussão do projeto sobre anomalias](https://github.com/okfn-brasil/serenata-de-amor/issues/478). O [README da Rosie](https://github.com/okfn-brasil/serenata-de-amor/blob/main/rosie/README.md) descreve a execução. Não consegui conferir o código dos classificadores. Colunas, agrupamentos, tratamentos de exceção e conjuntos de evidência abaixo são propostas para o Rapadura. Não atribuo à Rosie filtros, limiares ou comportamento exato de memória.

O [Expense v1](../../../../../../contracts/proto/rapadura/collections_ceap/v1/expense.proto) preserva `txtCNPJCPF` em `supplier_document`, inclusive quando o fornecedor é pessoa física. A AD-27 remove o `cpf` do parlamentar e `txtPassageiro`. Nenhuma opção pode recuperá-los do raw. Todas precisam de `deputy_registration_id` para atribuição direta, `record_key` e `raw_key` para citação e da correspondência em [SourceFile](../../../../../../contracts/proto/rapadura/collections_ceap/v1/source_file.proto). O E01 publica essas chaves, mas lideranças podem vir sem cadastro.

| Família e sinal | Colunas adicionais e disponibilidade no E01 | Evidência de um Indício | Risco de falso positivo e viabilidade |
| --- | --- | --- | --- |
| `InvalidCnpjCpfClassifier` — dígito verificador incompatível | Apenas `supplier_document`, texto disponível | Uma despesa. Duas despesas do mesmo fornecedor com chaves distintas produzem dois Indícios | Erro de digitação, ocultação ou pontuação irregular. Viável com as salvaguardas abaixo. O teste não determina situação cadastral nem conduta. |
| `MonthlySubquotaLimitClassifier` — total mensal acima do teto | `year`, `month`, `subquota_number`, `net_value_cents` existem. Falta o teto vigente, que teria de integrar a Regra versionada | Todas as linhas que compõem o saldo de um Político, mês e subcota, inclusive ajustes | Alto se houver estornos, exceções de teto ou sinal invertido. Inviável com o líquido atual. Somar `document_value_cents` mede outro fenômeno. |
| `MealPriceOutlierClassifier` — refeição de preço atípico | `subquota_number`, `issue_date`, `supplier_document` e `net_value_cents` existem. O pacote não classifica o estabelecimento | A despesa e as linhas do grupo usado como referência, com período e método reproduzíveis | Alto por diferenças de estabelecimento, local e amostra. Uma variante só com valor do documento e pares da CEAP seria possível, mas mudaria o sinal e tornaria o id sensível à amostra. |

Só a primeira passa sem ressalvas de insumo. Para as demais famílias do quadro, nem a comparação básica cabe no pacote. Velocidade de deslocamento exigiria duas despesas datadas e coordenadas ausentes (risco de confundir emissão com presença). Despesa eleitoral exigiria uma despesa e registro externo da candidatura no período (risco de homônimo). Empresa irregular exigiria uma despesa e situação cadastral histórica da Receita (risco de aplicar o estado atual ao passado). Ficam fora do E02.

### Tabela de decisão proposta para a versão 1

Aplicar a ambos os tipos de documento. Reconhecer ocultação **antes** de remover pontuação. Preservar zeros iniciais. Aceitar dígitos ASCII, espaços, pontos, hífens e barras, inclusive nas posições irregulares da Câmara. Remover só esses separadores. Nunca converter o identificador inteiro em número.

| Entrada sintética | Candidatos por despesa com cadastro | Fundamento |
| --- | ---: | --- |
| CPF com 11 ou CNPJ com 14 dígitos e ambos os verificadores corretos, com ou sem pontuação | 0 | P0-009 |
| Mesmos comprimentos, primeiro ou segundo verificador incorreto, inclusive com pontuação | 1 | P0-009 |
| Ausente, em branco ou oculto por asteriscos | 0 | Decisão do autor de 18/12 |
| Só zeros, comprimento diferente de 11 e 14, letras ou símbolos não reconhecidos | 0 | Proposta conservadora. Tratar como inconclusivo, sem completar dígitos nem presumir fraude |

Os dois últimos casos pendentes em `contracts/python/rapadura_testing/documents.py` são `all-zeros-cnpj` e `wrong-length` (`UNDECIDED`). Após aprovação, fixar as expectativas antes de implementar a Regra. Usar `supplier_document_cases(rng)` e acrescentar o formato irregular válido descrito em `fixtures/ceap/README.md`. Não depender da ocorrência de ocultação na amostra gravada.

## Histórias propostas

Ordem S1 → S2 → S3 → S4. “Pode começar agora” indica independência das três decisões do E01, respeitando as predecessoras e a aprovação do corte. Só S1 está livre de predecessoras internas. O `after` do épico permanece como está. Para execução antecipada no quadro, o autor precisa autorizar a mudança de dependência. As histórias compartilham o job, o escritor e a fixture. Executá-las em série evita contratos concorrentes.

### S1 — Uma despesa com documento inválido vira Indício rastreável

**Pode começar agora.** Depende do acordo sobre a tabela e a saída mínima. Usar pacote sintético, chaves opacas e nenhuma decisão. Recomendo `plan_checkpoint` pelo primeiro contrato de saída e pela extensão do escritor.

1. Dado um pacote com uma despesa elegível e controles válidos, executar o job isolado. Ler no DuckDB um Político e um Indício com versão, gravidade, referência exata e `needs_rereview = false`. Com apenas controles, obter zero Indícios e schema idêntico.
2. Exercitar a tabela antes da Regra. Injetar candidatos sem evidência, por sobrenome e sem cadastro junto de um válido. Só o válido sai. Conferir ausência de nomes e documentos no pacote e nos logs.
3. Comparar a macro com vetores fixos de uma e várias chaves. Permutar chaves preserva o id. Trocar chave, Político ou `rule_id` muda o id. Reconstruir em outro destino vazio com as mesmas entradas preserva os ids. Hypothesis pode servir de oráculo apenas nos testes.
4. Conferir enum como texto, lista de estruturas e nulabilidade contra o descriptor, `buf lint` e `buf breaking` contra `main`. Verificar manifesto e entrada da Coleta. A ingestão continua com `inputs` vazio.
5. Executar `dbt build` no CI com os testes de unidade e de dados. Hoje `services/intelligence/justfile` chama apenas `dbt parse` na etapa dbt do CI. Conferir duração e run no log de conclusão.

**Testes** — P0-002, P0-003 (saída), P0-005 (macro e reconstrução), P0-009, P3-001 (duração do job). Riscos R-005, R-006, R-009 e R-019.

### S2 — O autor pode repetir a rodada sem perder a última publicação

**Pode começar agora**, após S1. Usar pacotes sintéticos e o protocolo compartilhado em `file://` e no S3 local.

1. Publicar A. Repetir A com a mesma versão retorna 0 sem novo objeto. Trocar para B produz outro run e preserva A. Rodada sem Coleta retorna 1, inclusive antes da primeira publicação.
2. Para cada Parquet obrigatório, testar separadamente arquivo ausente e entrada omitida do manifesto com arquivo presente. Recusar também manifesto ausente, hash divergente, schema incorreto e referência órfã ou ambígua. Incluir hash divergente com run inalterado.
3. Mudar o ponteiro de A para B depois da resolução de A. A saída cita apenas A e o hash dos bytes armazenados do manifesto A, inclusive se o JSON tiver espaços. Só a rodada seguinte incorpora B.
4. Interromper o job durante o dbt, após os Parquets e antes da troca do ponteiro. Cada falha retorna 1. O leitor continua vendo a saída anterior ou nenhuma na primeira execução. Um run sem manifesto nunca vira alternativa.

**Testes** — P0-001 (protocolo no consumidor e produtor Python), P0-002 (integridade da evidência), P1-002. A paridade dos leitores Python e TypeScript pertence ao E01. A cobertura adicional de manifesto omisso e corrida de ponteiro não cria novos ids de teste.

### S3 — Uma Regra nova pede nova revisão sem mudar o Indício

**Pode começar agora**, após S2 e acordo com o E03 sobre a entrada mínima. Testar com snapshot sintético versionado. O E03 continua dono do proto definitivo e do exportador.

1. Antes do primeiro snapshot, duas execuções válidas geram só uma publicação. Um primeiro snapshot válido, mesmo com zero decisões, dispara outra e aparece em `inputs`. Uma decisão de outro id não afeta o achado.
2. Com a Coleta fixa, trocar apenas o snapshot. Confirmar que o job lê o conjunto completo, sem acumular decisões de rodadas anteriores. Uma decisão duplicada para o mesmo id ou de versão futura interrompe a rodada com código 1, sem troca do ponteiro. Versão igual mantém o sinal falso. Versão inferior, inclusive em descarte, ativa o sinal.
3. Manter os dois runs e subir a Regra de 1 para 2. O mesmo achado conserva o id, publica versão 2 e pede revisão da decisão de versão 1. Repetir retorna 0 sem escrita. Repetir o cenário com saída anterior vazia também dispara a reavaliação uma única vez.
4. Sumir com o ponteiro já consumido, apontá-lo para manifesto ou Parquet ausente, corromper bytes ou simular erro de acesso na primeira leitura. Cada caso retorna 1 e preserva a publicação. Nunca interpretar erro de acesso como ausência inicial.

**Testes** — P1-001, P1-002, P0-005 (versão), P0-001 (snapshot). P1-010 e P1-005 ficam no E03. `needs_rereview` não substitui o estado de revisão do web.

### S4 — A Coleta do E01 chega ao pacote que o web vai ler

**Aguarda as decisões do E01.** Depende de S3 e das AD-26, AD-28 e AD-29 consolidadas no contrato e na fixture. Não fixar agora ids derivados do CSV.

1. Produzir `collections_ceap` com o job do E01 sobre a fixture local anonimizada. Executar inteligência sem importar código da ingestão. Conferir o achado esperado, a exclusão do documento válido com pontuação irregular e a ligação de cada evidência até o arquivo e sua URL no pacote de entrada.
2. Reconstruir a mesma Coleta em armazenamento isolado e comparar os ids com vetores derivados do contrato aprovado. Conferir registros repetidos conforme a AD-26 final. Não deduplicar por `document_id`.
3. Variar sinal do líquido e presença de legislatura nos casos permitidos pelo E01. Comparar elegibilidade e contagem. Exigir igualdade de ids somente quando as chaves, o Político e a Regra permanecem iguais.
4. Entregar ao E03 uma publicação de teste legível pelo protocolo, sem dados pessoais reais. Conferir os schemas de saída no CI e a execução do job sem os demais serviços ativos.

**Testes** — P0-002, P0-003, P0-005 e P0-009 integrados, parcela de P2-001 (imports) e preparação do P0-012. A prova do perfil em Playwright fecha no E03/E04. P1-011 e P1-012 continuam sob responsabilidade do E01.

## Decisões do autor

As recomendações abaixo sustentam o rascunho. O PRD e a OQ-9 já delimitam o resultado da Onda 0. Recomendo registrar os acordos de contrato com Winston em um `arch-epic` antes da implementação.

| Decisão | Recomendação | Consequência |
| --- | --- | --- |
| Corte e dependência | Aprovar S1–S4 e deslocar a espera pelo E01 para S4 ao formalizar as histórias | S1 pode abrir a sequência com entradas sintéticas. Manter o bloqueio global impede o início formal antecipado. |
| Casos inconclusivos e gravidade | Adotar a tabela acima, versão inteira 1 e gravidade fixa `LOW` | Menos alertas sobre dados incompletos. Formatos não numéricos ficam sem avaliação. Mudança semântica exige nova versão. |
| Unidade e atribuição | Uma despesa por Indício, com `camara:<deputy_registration_id>` e sem substituição por nome ou `deputy_id` | Lideranças sem cadastro ficam fora. Despesas distintas do mesmo fornecedor podem gerar revisões separadas. |
| Saída mínima para E03 | `Politician(politician_id)` para cada cadastro direto distinto e `Indicio(id, politician_id, rule_id, rule_version, severity, evidence[], match_basis, needs_rereview)`. Cada `Evidence` leva `dataset, raw_key, record_key` | O perfil mínimo identifica pelo id. Exibir nome ou navegar até a fonte sem acesso à Coleta exigirá acordar campos adicionais com E03 e rever INV-6. |
| Evidência inconsistente | Filtrar lista vazia e sobrenome. Abortar com referência não vazia que não resolve | Uma referência quebrada bloqueia a rodada inteira e conserva a última publicação íntegra. |
| Início e contrato de decisões | Acordar com E03 uma linha vigente por `indicio_id` com `rule_version` inteira. Usar os `inputs` da última publicação para reconhecer consumo anterior. Recusar duplicidade e versão futura | Evita dependência circular e impede regressão silenciosa. Sem histórico local, um ponteiro ausente é indistinguível de uma instalação nova. |
| Versão sem mudança de run | Acrescentar ao manifesto, com o dono do protocolo, metadado opcional da versão da única Regra. Compará-lo além dos runs e reprocessar uma vez se ausente | Exige extensão compatível no proto e ajuste da AD-18. Funciona com zero Indícios e evita confundir versão do produtor com versão da Regra. |
| AD-26, AD-28 e AD-29 | Deixar o fechamento com o E01. Tratar `record_key` como opaca e excluir líquido e legislatura do predicado | A inversão relatada em 21/12, exceto passagens aéreas, não muda a classificação. A estabilidade dos ids entre Coletas depende da AD-26 final. |

## Verificação na implementação

Executar `just contracts::ci` e `just intelligence::ci`, além dos consumidores acionados por mudanças em contratos. Manter cobertura mínima de 80% de linhas. Usar relógio, gerador hexadecimal, `rng` e armazenamento isolado das fixtures do projeto. Nenhum PR consulta a Câmara. O critério de conclusão do E02 é a inspeção do pacote publicado, com os quatro P0 do [gate](../../../../../test-artifacts/test-design/rapadura-handoff.md) verdes.
