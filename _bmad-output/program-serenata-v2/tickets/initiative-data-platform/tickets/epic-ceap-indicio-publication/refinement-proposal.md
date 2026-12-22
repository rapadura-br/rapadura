# E02 — Comparação de Regras e fontes

## Qual Regra atravessa a Onda 0?

A [arquitetura da iniciativa](../../arch-spine-data-platform/arch-spine-data-platform.md#open-questions) registra a escolha de `ceap_invalid_supplier_document` em 18/12. O [handoff](../../../../../test-artifacts/test-design/rapadura-handoff.md) já especifica os casos centrais. A vantagem é poder explicar o resultado apontando para uma única linha, sem inferir quanto foi reembolsado.

**Limite da verificação.** Conferi as famílias de classificadores no [quadro publicado nos anais da ALAIC, pp. 23–24](https://www.alaic.org/wp-content/uploads/2022/03/GT-10-ALAIC-2018.pdf#page=23) e na [discussão do projeto sobre anomalias](https://github.com/okfn-brasil/serenata-de-amor/issues/478). O [README da Rosie](https://github.com/okfn-brasil/serenata-de-amor/blob/main/rosie/README.md) descreve a execução. Não consegui conferir o código dos classificadores. Colunas, agrupamentos, tratamentos de exceção e conjuntos de evidência abaixo são propostas para o Rapadura. Não atribuo à Rosie filtros, limiares ou comportamento exato de memória.

O [Expense v1](../../../../../../contracts/proto/rapadura/collections_ceap/v1/expense.proto) preserva `txtCNPJCPF` em `supplier_document`, inclusive quando o fornecedor é pessoa física. A AD-27 remove o `cpf` do parlamentar e `txtPassageiro`. A origem de cada despesa consta em [SourceFile](../../../../../../contracts/proto/rapadura/collections_ceap/v1/source_file.proto).

| Família e sinal | Colunas adicionais e disponibilidade no E01 | Evidência de um Indício | Risco de falso positivo e viabilidade |
| --- | --- | --- | --- |
| `InvalidCnpjCpfClassifier` — dígito verificador incompatível | Apenas `supplier_document`, texto disponível | Uma despesa | Erro de digitação, ocultação ou pontuação irregular. Viável com os critérios do [E02](epic-ceap-indicio-publication.md#requirements). O teste não determina situação cadastral nem conduta. |
| `MonthlySubquotaLimitClassifier` — total mensal acima do teto | `year`, `month`, `subquota_number`, `net_value_cents` existem. Falta o teto vigente, que teria de integrar a Regra versionada | Todas as linhas que compõem o saldo de um Político, mês e subcota, inclusive ajustes | Alto se houver estornos, exceções de teto ou sinal invertido. A AD-28 impede o uso do líquido. Somar `document_value_cents` mede outro fenômeno. |
| `MealPriceOutlierClassifier` — refeição de preço atípico | `subquota_number`, `issue_date`, `supplier_document` e `net_value_cents` existem. O pacote não classifica o estabelecimento | A despesa e as linhas do grupo usado como referência, com período e método reproduzíveis | Alto por diferenças de estabelecimento, local e amostra. A AD-28 impede o uso do líquido. Uma variante só com valor do documento e pares da CEAP seria possível, mas mudaria o sinal e tornaria o id sensível à amostra. |

Só a primeira passa sem ressalvas de insumo. Para as demais famílias do quadro, nem a comparação básica cabe no pacote. Velocidade de deslocamento exigiria duas despesas datadas e coordenadas ausentes (risco de confundir emissão com presença). Despesa eleitoral exigiria uma despesa e registro externo da candidatura no período (risco de homônimo). Empresa irregular exigiria uma despesa e situação cadastral histórica da Receita (risco de aplicar o estado atual ao passado). Ficam fora do E02.
