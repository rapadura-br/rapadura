# Rapadura — Design

Data: 2026-12-14
Status: rascunho para aprovação

## 1. Intenção e porquê

A Operação Serenata de Amor (OKBR, 2016) mostrou que dados abertos + regras
simples + exposição pública fiscalizam político de verdade. Ela só olhava o
reembolso da Cota Parlamentar (CEAP) e está parada há ~2 anos.

Inspirado na Operação Serenata de Amor, o Rapadura amplia a ideia: cruzar várias bases governamentais
abertas para apontar **indícios** de irregularidade, que passam por **revisão
humana**, e mostrá-los num **perfil público por político** que qualquer
brasileiro consiga usar — especialmente em período eleitoral, para separar
candidatos menos problemáticos.

Motivação do autor: indignação com político que acha que pode passar todo mundo
pra trás. É um projeto social, feito nas férias, sem orçamento.

**Sucesso (v1):** digitar o nome de um deputado federal, senador ou candidato e
ver, com fonte linkada, os fatos e indícios relevantes sobre ele, sabendo quais
já foram conferidos por um humano.

## 2. Objetivos, não-objetivos, anti-objetivos

**Objetivos (v1)**
- Ingerir bases federais + TSE (seção 5) de forma reprodutível.
- Resolver entidades: saber que a pessoa/empresa X na base A é a mesma da base B.
- Gerar indícios por regras/estatística/ML, cada um rastreável até a linha da fonte.
- Fila de revisão humana (privada) para confirmar/descartar indícios.
- Perfil por político com busca por nome (modelo "B": fatos + selo de gravidade).
- Rascunho de denúncia gerado a partir de indícios confirmados, só publicado/enviado após revisão humana.

**Não-objetivos (v1)**
- Regras específicas de mandatos estaduais/municipais (diários municipais, cotas de assembleias e câmaras) — fases 2 e 3 (seção 11). O modelo de dados já nasce genérico para qualquer cargo.
- Nota única de honestidade (modelo "A") — descartado.
- Comparativo entre políticos (modelo "C") — fase 2, quando a base estiver confiável.
- Bot de rede social, envio automático de denúncias.
- Hospedagem pública: v1 roda local.

**Anti-objetivos (é fracasso mesmo se "funcionar")**
- Publicar indício sem fonte, ou publicar indício não revisado sem o rótulo "não verificado".
- Enviar denúncia sem revisão humana.
- Apresentar indício como culpa ("fulano é corrupto").
- Expor terceiros privados (parentes, sócios que não são agentes públicos) além do estritamente necessário para entender o indício.
- Depender de serviço pago ou proprietário para funcionar.
- Usar IA generativa onde regra, estatística ou modelo clássico resolve.

## 3. Restrições

- **Tudo open source e barato.** Roda num notebook; nuvem fica para depois.
- **Rastreabilidade obrigatória:** todo indício aponta para a regra (versão) e para os registros-fonte (base, data de coleta, id/URL).
- **LGPD e risco jurídico:** dados de agentes públicos no exercício da função são publicáveis; terceiros aparecem só como necessário e, no perfil público, de forma minimizada (ex.: "empresa de sócio com mesmo sobrenome" e não o nome completo do parente) — ver seção 9.
- Projeto de uma pessoa nas férias: preferir poucas peças e ferramentas maduras.

## 4. Abordagens consideradas

| # | Abordagem | Trade-off | Decisão |
|---|-----------|-----------|---------|
| 1 | Monólito Postgres + Django com jobs (como o Serenata original) | Simples, mas Postgres sofre com cruzamentos de dezenas de GB (CNPJ × TSE × emendas) | Descartada |
| 2 | **Camada analítica DuckDB + Parquet + dbt separada da camada de serviço Postgres + web** | Barato, rápido no notebook, rastreável; custo: duas camadas para sincronizar | **Escolhida pelo autor** |
| 3 | Grafo (Neo4j) como base principal | Ótimo para rede de ligações, mas pesado de operar e exagero agora | Descartada; grafo pode ser derivado da 2 depois |

## 5. Fontes de dados (v1)

| Fonte | O que traz | Acesso |
|-------|-----------|--------|
| Câmara dos Deputados — Dados Abertos | Deputados, CEAP (notas), votações, frentes | API + arquivos anuais |
| Senado Federal — Dados Abertos | Senadores, CEAPS | API + CSV |
| TSE — Dados Abertos | Candidatos, bens declarados, receitas/doações e despesas de campanha | ZIP/CSV por eleição |
| Portal da Transparência (CGU) | Emendas parlamentares, contratos/pagamentos federais, CEIS/CNEP (empresas punidas), servidores | API (chave gratuita) + downloads |
| Receita Federal — CNPJ | Empresas, situação cadastral, data de abertura, CNAE, quadro societário (CPF mascarado) | Dump mensal (dezenas de GB) |

Fase 2: Querido Diário (diários municipais), DOU, TCU, tribunais.

## 6. Arquitetura

```
 fontes ──► ingestão (Python) ──► raw/ (arquivos originais, imutáveis, datados)
                                     │
                                     ▼
                           DuckDB + Parquet (dbt)
                     staging ► entidades ► indícios
                                     │   ▲
                       ML / agentes ─┘   │ (etapas do pipeline)
                                     ▼
                     export ──► Postgres (serviço)
                                     │
                         Django: perfil público + fila de revisão
```

### 6.1 Ingestão
- Scripts Python por fonte, idempotentes, guardando o arquivo original em `data/raw/<fonte>/<data_coleta>/`. Nunca sobrescrever raw.
- Cada arquivo registrado num manifesto (fonte, URL, data, hash) — base da rastreabilidade.
- Execução via CLI única (ex.: `rapadura ingest camara`) + `Makefile`.

### 6.2 Camada analítica (DuckDB + dbt)
- `staging`: limpeza e tipagem por fonte, nomes/CPFs/CNPJs normalizados.
- `entidades`: tabelas canônicas de **pessoa**, **empresa**, **político/candidato**, com chaves de ligação para cada fonte.
- `indicios`: um modelo dbt por regra; saída padronizada:
  `id, regra, versao_regra, politico_id, gravidade, valor_envolvido, descricao_gerada, evidencias[] (fonte, registro_id, url), score_confianca, gerado_em`.
- Testes dbt nos invariantes (CNPJ válido, chaves únicas, toda evidência resolvível).

### 6.3 Resolução de entidades (a parte mais difícil)
- CPF/CNPJ quando existe. A base de sócios da Receita mascara o CPF (`***123456**`): casar por nome normalizado + dígitos visíveis do CPF.
- Para o resto, **Splink** (open source, roda sobre DuckDB) com match probabilístico; cada ligação guarda probabilidade.
- Ligação abaixo do limiar não gera indício público; pode gerar item de revisão.

### 6.4 IA — a ferramenta mais simples que resolve
| Problema | Ferramenta |
|----------|-----------|
| Maioria dos indícios (outlier de valor, empresa nova, CNPJ inapto, empresa punida contratada) | Regras SQL + estatística (z-score, IQR por categoria/UF) |
| Casar pessoas/empresas entre bases | Splink (Fellegi-Sunter) |
| Classificar despesas, priorizar fila de revisão | scikit-learn (modelos clássicos), treinados com as decisões de revisão |
| Ler texto não estruturado (fase 2: diários), resumir dossiê, rascunhar denúncia | LLM open-weight local via Ollama, atrás de uma interface trocável |

LLM nunca decide se algo é indício; só extrai, resume e redige.

### 6.5 Catálogo inicial de indícios (v1)
1. **CEAP** — porte das regras da Rosie: refeição muito acima da média, fornecedor com CNPJ inapto/baixado na data da nota, despesa em período eleitoral, deslocamento impossível (duas cidades no mesmo dia), estouro de subcota.
2. **Fornecedor ligado** — fornecedor da CEAP ou de campanha cujo quadro societário inclui o próprio político ou sócio com mesmo sobrenome.
3. **Doador ↔ beneficiário** — doador de campanha (pessoa ou sócio) de empresa que depois recebeu contrato federal ou recurso de emenda do mesmo parlamentar.
4. **Empresa relâmpago** — empresa aberta pouco antes de receber recurso de CEAP/emenda/campanha, ou com CNAE incompatível com o serviço.
5. **Empresa punida** — fornecedor presente no CEIS/CNEP na data do pagamento.
6. **Patrimônio** — evolução dos bens declarados ao TSE entre eleições muito acima da renda do cargo.

### 6.6 Revisão humana
- Fila privada (v1: só o autor; depois voluntários com login).
- Ações: confirmar, descartar (com motivo), pedir mais evidência. Toda decisão registrada com autor e data.
- Status visíveis no perfil (decisão do autor: pendentes aparecem detalhados): 🔴 confirmado por revisão, 🟡 aguardando checagem, com rótulo "não verificado" bem visível em cada item 🟡. Descartados não aparecem.
- Só vão ao público como 🟡 indícios cujas ligações de entidade passaram do limiar do Splink; matches só por sobrenome ficam restritos à fila de revisão.
- Decisões alimentam o modelo de priorização da fila.

### 6.7 Perfil público (modelo B)
```
Fulano de Tal (PX-SP) — Deputado Federal
🔴 2 indícios confirmados   🟡 7 aguardando checagem
• Empresa de sócio com mesmo sobrenome recebeu R$ 1,2 mi em emenda dele  [fonte]
• 14 notas de restaurante acima de 3x a média                            [fonte]
Gastos CEAP | Doações de campanha | Bens declarados | Empresas ligadas
```
- Busca por nome (Postgres full-text + trigram).
- Cada item: descrição, valor, fonte linkada, status, versão da regra.
- Aviso fixo: "indício não é prova de crime".

### 6.8 Rascunho de denúncia
- Gerado (LLM local) só a partir de indícios **confirmados**, citando as evidências.
- Fica como rascunho; só um humano exporta/envia (ex.: para MPF, TCU, Fala.BR).

## 7. Decisões tomadas pelo autor
- Começar por federal + TSE.
- Perfil modelo B; C depois; A nunca.
- Abordagem 2.
- Tudo open source, barato, rodando local primeiro; hospedagem depois.
- IA de todo tipo, a mais simples que resolve; não generativa em tudo.
- Indícios não revisados podem aparecer no perfil, rotulados "não verificado"; revisão humana é obrigatória para marcar como confirmado e para qualquer denúncia.
- Tempo não é restrição: o plano cobre o projeto completo, em fases.
- Cobertura deve crescer até todos os cargos possíveis: presidente, governador, senador, deputados, prefeito, vereador.
- BMAD disponível para quebrar o trabalho em épicos/histórias se útil.

## 8. Decisões do Claude (revisáveis)
- Python 3.12 + `uv`; CLI com Typer; `Makefile` como orquestração (Dagster/Prefect só se fizer falta).
- dbt-duckdb na camada analítica; Splink para resolução de entidades.
- Django + Postgres na camada de serviço: o Django Admin serve como fila de revisão inicial; perfil com templates + HTMX (sem SPA).
- Ollama com modelo open-weight para as tarefas de LLM, atrás de uma interface que permite trocar de provedor.
- Docker Compose só para o Postgres (e Ollama, opcional).
- Minimização de terceiros no perfil público (seção 3).
- **Universo v1:** o TSE é ingerido para **todos os cargos** (federais, estaduais e municipais) nas eleições 2018–2026, então todo candidato já tem perfil com doações, despesas de campanha, bens e empresas ligadas. As regras ligadas ao mandato (CEAP/CEAPS desde 2019, emendas) cobrem deputados federais e senadores na v1. O modelo de político tem `cargo`, `esfera`, `uf` e `municipio` desde o início.
- **Emendas:** regras 3 e 4 só consideram favorecidos diretos das emendas do próprio parlamentar listados no Portal da Transparência; contratos federais sem vínculo com o parlamentar ficam fora.
- **Sobrenome:** match só por sobrenome nunca gera indício público; vai apenas para a fila de revisão, priorizado pela raridade do sobrenome.
- **Identidade do indício:** id estável = hash(regra, político, evidências). Reprocessar com as mesmas evidências mantém a decisão de revisão; mudança de versão da regra mantém a decisão, mas marca "revisar de novo"; se as evidências somem na fonte, o indício é despublicado e a decisão fica arquivada. Decisões são exportadas de volta para o DuckDB para treinar o priorizador.
- **Gravidade:** escala fixa baixa/média/alta, definida por regra no catálogo e ajustada por faixa de valor envolvido; documentada junto a cada regra.
- Servidores, votações e frentes saem da ingestão v1 (nenhuma regra usa).

## 9. Riscos
- **Falso positivo / homônimo** → limiar de confiança, revisão humana, linguagem de "indício".
- **Jurídico (difamação, LGPD)** → só fatos com fonte, sem veredito, minimização de terceiros; consultar um advogado antes de abrir ao público.
- **Volume da base CNPJ** → DuckDB/Parquet; filtrar cedo pelas empresas que aparecem nas outras bases.
- **Fontes mudam formato** → raw imutável + manifesto + testes dbt.

## 10. Deixado para quem for construir
- Estrutura exata de pastas e nomes de modelos.
- Limiares numéricos de cada regra (calibrar com dados reais).
- Modelo exato do Ollama.
- Forma de sincronizar DuckDB → Postgres (export completo a cada execução é aceitável na v1).

## 11. Fases (decisão do Claude sobre a ordem; escopo completo decidido pelo autor)
1. **Fatia vertical:** CEAP da Câmara → regras da Rosie → fila de revisão → perfil de deputado.
2. **Senado + TSE (todos os cargos):** perfis de todos os candidatos, doações, despesas de campanha, bens; regra de Patrimônio.
3. **CNPJ/Receita + resolução de entidades (Splink):** regras Fornecedor ligado, Empresa relâmpago, Empresa punida (CEIS/CNEP).
4. **Emendas (Portal da Transparência):** regra Doador ↔ beneficiário; priorizador scikit-learn da fila.
5. **Rascunho de denúncia** (LLM local) e perfil comparativo (modelo C).
6. **Esfera estadual:** governador e deputados estaduais, com as fontes de transparência dos estados que existirem.
7. **Esfera municipal:** prefeitos e vereadores, com Querido Diário e extração de diários oficiais (NER/classificação, LLM onde necessário).
8. **Hospedagem pública barata**, depois de consultar um advogado.
