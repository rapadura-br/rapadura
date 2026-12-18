---
workflowStatus: 'completed'
totalSteps: 5
stepsCompleted: ['step-01-detect-mode', 'step-02-load-context', 'step-03-risk-and-testability', 'step-04-coverage-plan', 'step-05-generate-output']
lastStep: 'step-05-generate-output'
nextStep: ''
lastSaved: '2026-12-18'
workflowType: 'testarch-test-design'
inputDocuments:
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md
  - _bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md
  - _bmad-output/program-serenata-v2/program-serenata-v2.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-scheduled-run-and-rehearsed-deploy/epic-scheduled-run-and-rehearsed-deploy.md
  - knowledge/adr-quality-readiness-checklist.md
  - knowledge/nfr-criteria.md
  - knowledge/test-levels-framework.md
  - knowledge/risk-governance.md
  - knowledge/test-quality.md
  - knowledge/playwright-cli.md
---

# Test Design for Architecture: Rapadura — Fundação (INIT-01, Onda 0)

**Purpose:** Preocupações de arquitetura, lacunas de testabilidade e requisitos não funcionais para o autor (no papel de arquiteto e dev) revisar. É o contrato entre testes e engenharia sobre o que precisa existir antes de começar a escrever testes.

**Date:** 2026-12-18
**Author:** Murat (TEA) com o autor
**Status:** Architecture Review Pending
**Project:** Rapadura (`rapadura`)
**PRD Reference:** [PRD do programa](../../program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md)
**ADR Reference:** [arch-spine INIT-01](../../program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md) (AD-13 a AD-24) e [arch-enterprise](../../program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md) (AD-1 a AD-12)

---

## Executive Summary

**Scope:** os quatro épicos da Onda 0. São três serviços: `ingestion` em Python, `intelligence` em Python com dbt e DuckDB, e `web` em React Router v8 com Postgres. Eles trocam pacotes Parquet com manifesto, e há ainda contratos proto3, CI e deploy ensaiado. Uma Regra da CEAP (`ceap_invalid_supplier_document`) atravessa os três serviços.

**Business Context** (from PRD):

- **Revenue/Impact:** a Onda 0 é habilitadora e move OKR-1 a OKR-3 só de forma indireta. O maior impacto vem da exposição jurídica: um Indício publicado de forma errada contra um político real.
- **Problem:** qualquer brasileiro vê os fatos e indícios dos dados públicos, com fonte e com rótulo de revisão humana.
- **GA Launch:** não há data. O lançamento público espera OQ-2 e OQ-3, e a data é OQ-5 (fim da Onda 2). O gate da Onda 0 pede "Coleta → Indício → revisão → perfil sem passo manual, rodando local e com deploy ensaiado".

**Architecture** (from ADR AD-13..AD-24):

- **Key Decision 1:** pipeline em lote com troca por pacotes de arquivo. A ordem de escrita é Parquet → `_manifest.json` → `_LATEST` (AD-15), e o raw é endereçado por conteúdo (AD-16).
- **Key Decision 2:** contratos proto3 com mapa fixo proto→Arrow. O Python lê o descriptor set (AD-14). O id do Indício é SHA-256, calculado em uma única macro dbt (AD-19).
- **Key Decision 3:** o web é o sistema de registro das decisões. A carga usa troca transacional (AD-21), e o login é Better Auth com TOTP obrigatório e sem rota de cadastro (AD-22).

**Expected Scale** (from ADR):

- Uma VM pequena, e a CEAP inteira cabe em poucos GB. Não há SLO formal antes do lançamento público. O custo máximo é de US$ 20 por mês.

**Risk Summary:**

- **Total risks**: 22
- **High-priority (≥6)**: 12 riscos pedem mitigação antes do gate da Onda 0
- **Test effort**: cerca de 75 a 95 testes, o que dá ~60 a 105 horas (~1,5 a 3 semanas) para uma pessoa (o autor, sem QA dedicado)

---

## Quick Guide

### 🚨 BLOCKERS - Team Must Decide (Can't Proceed Without)

**Pre-Implementation Critical Path** - Estes itens precisam existir antes dos testes de integração:

1. **B-1: Relógio e aleatoriedade injetáveis no `run_id`.** A biblioteca de protocolo em `contracts/` precisa receber o relógio e o gerador de hex como parâmetros, para que os testes produzam `run_id` previsíveis (AD-15). Dono recomendado: autor, na 1ª história do E01.
2. **B-2: Escrita condicional com a mesma semântica em `file://` e `s3://`.** O `raw_store` precisa de um "criar só se não existir" que falhe igual nos dois backends. Também precisa de um S3 local open source em contêiner para o CI exercitar o `If-None-Match: *` (AD-16, INV-8). Dono recomendado: autor, no E01.
3. **B-3: Ganchos de teste do web.** São três: o CLI `create-reviewer` precisa poder rodar no setup dos testes; o segredo TOTP do revisor de teste precisa ser recuperável nesse setup; e os limites de rate limit precisam ser configuráveis por `RAPADURA_*` (AD-22). Dono recomendado: autor, no E03.
4. **B-4: Filtro de caminho do CI.** Uma mudança em `contracts/` precisa disparar os workflows de todos os serviços que consomem o contrato, e não só o de `contracts` (AD-24). Dono recomendado: autor, no E01.
5. **B-5: "Pronto" do E03 em conflito com AD-21.** O épico diz "depois da rodada seguinte da inteligência", e a AD-21 com a OQ-10 diz "na hora". A Sofia precisa corrigir isso no refinamento, senão o teste de aceite vai cobrar o comportamento errado. Dona recomendada: Sofia, antes do refinamento do E03.

**What we need from team:** concluir estes 5 itens antes da história que os usa. Os itens B-1, B-2 e B-4 entram na primeira história do E01.

---

### ⚠️ HIGH PRIORITY - Team Should Validate (We Provide Recommendation, You Approve)

1. **R-006: Parquet divergindo do proto.** Recomendação: teste de contrato em cada produtor, comparando o schema Arrow do arquivo gravado com o schema derivado do descriptor set, e `buf breaking` contra `main`. Quem aprova: autor (implementação no E01).
2. **R-009: id do Indício instável.** Recomendação: testes unitários dbt da macro, com vetores fixos, e um teste de propriedade em Python que reimplementa a fórmula só como oráculo, dentro do teste. Quem aprova: autor (E02).
3. **R-019: falso positivo da Regra.** Recomendação: tabela de casos de CNPJ e CPF, cobrindo válido, dígito errado, vazio, mascarado e formato com pontuação, antes da Regra existir. Documento ausente não vira Indício até o refinamento decidir [ASSUMPTION: documento vazio não conta como "inválido"; confirmar no refinamento do E02]. Quem aprova: autor (E02).

**What we need from team:** revisar e aprovar estas recomendações, ou sugerir mudanças.

---

### 📋 INFO ONLY - Solutions Provided (Review, No Decisions Needed)

1. **Test strategy:** a maior parte dos testes fica em unit e integration, nos núcleos funcionais e nas bordas de pacote. Há testes de API no web e um único E2E de ponta a ponta (AD-24). O pipeline é lote com núcleo funcional, então o grosso cabe abaixo do E2E.
2. **Tooling:**
   - Python: pytest, Hypothesis para propriedades e pyarrow para schemas.
   - dbt: unit tests e data tests do dbt.
   - Web: Vitest, Playwright para API e E2E, e `@seontechnologies/playwright-utils` (a flag está ligada).
   - Banco: Postgres 18 real em contêiner.
   - Segurança: gitleaks e OSV-Scanner.
   - Pact fica de fora, porque os contratos são arquivos e não chamadas HTTP.
3. **Tiered CI/CD:**
   - PR: tudo o que é funcional, por pasta alterada, mais o E2E com a fixture. Meta abaixo de 15 minutos.
   - Noturno: canário contra o site da Câmara e nova varredura OSV.
   - Semanal: ensaio de restauração do `pg_dump`.
4. **Coverage:** ~32 cenários priorizados de P0 a P3, cada risco pontuado com uma linha rastreável.
5. **Quality gates:** P0 com 100% de aprovação, P1 com pelo menos 95%, nenhum risco ≥6 sem mitigação no gate da Onda 0 e cobertura de linha ≥80% nos núcleos Python e no `app/server` [ASSUMPTION: alvo de cobertura proposto pelo Murat; o autor confirma].

**What we need from team:** só revisar e dar ciência.

---

## For Architects and Devs - Open Topics 👷

### Risk Assessment

**Total risks identified**: 22 (12 high-priority score ≥6, 7 medium, 3 low)

A ordem dos IDs segue a primeira aparição da lacuna nas fontes: o radar de acoplamento e as AD-13 a AD-24 do arch-spine, depois os riscos do PRD.

#### High-Priority Risks (Score ≥6) - IMMEDIATE ATTENTION

| Risk ID   | Category | Description | Probability | Impact | Score | Mitigation | Owner | Timeline |
| --------- | -------- | ----------- | ----------- | ------ | ----- | ---------- | ----- | -------- |
| **R-003** | **DATA** | Leitor pega pacote pela metade, ou dois produtores gravam `run_id` e manifesto em formatos diferentes (AD-15). Um Indício pode sair de dados parciais. | 2 | 3 | **6** | Biblioteca única de protocolo por linguagem em `contracts/`, com testes de integração: run sem manifesto é ignorado, `_LATEST` é escrito por último, e Python e TS leem o mesmo manifesto | Autor | E01 |
| **R-005** | **BUS** | Sobrenome nunca gera Indício público (INV-4), e Indício sem fonte (INV-1) não pode ser publicado (AD-17). Publicar um caso desses é exposição jurídica direta. | 2 | 3 | **6** | Teste de integração do pacote `publication` com linhas `SURNAME_ONLY` e evidência vazia na entrada; nenhuma pode sair | Autor | E02 |
| **R-006** | **DATA** | Schema do Parquet diverge do proto (AD-14). Dinheiro em centavos vira outro tipo, ou um consumidor lê campo errado. | 2 | 3 | **6** | Teste de contrato por produtor (Arrow do arquivo igual ao Arrow do descriptor), mais `buf lint` e `buf breaking` no CI | Autor | E01 (cada épico para o seu contrato) |
| **R-007** | **DATA** | Sobrescrever uma Coleta (INV-8, AD-16) apaga a evidência que sustenta um Indício. | 2 | 3 | **6** | Escrita condicional testada em `file://` e no S3 local; segunda gravação da mesma chave não altera bytes | Autor | E01 |
| **R-009** | **DATA** | Dois cálculos diferentes do id estável fazem decisões de revisão se perderem (AD-19). Um Indício descartado volta como "não verificado". | 2 | 3 | **6** | Testes unitários dbt da macro com vetores fixos, ordem de bytes e chaves repetidas; teste de reprocessamento com ids iguais | Autor | E02 |
| **R-011** | **SEC** | Conta de revisor criada pela internet, ou login sem segundo fator (AD-22). Alguém de fora confirma ou descarta Indícios. | 2 | 3 | **6** | Testes de API: rota de cadastro inexistente, sessão sem TOTP verificado recusada, decisão sem sessão recusada | Autor | E03 |
| **R-012** | **SEC** | Jobs ou Postgres expostos à internet (AD-23, AD-9). Expõe as decisões e as contas de revisor. | 2 | 3 | **6** | Verificação do compose de produção (só o web na rede pública, nenhuma porta do Postgres publicada) e varredura de portas a partir de fora no deploy ensaiado | Autor | E04 |
| **R-013** | **TECH** | Um serviço quebra contrato ou segurança sem o CI acusar (AD-24). Com filtro por pasta, uma mudança em `contracts/` pode não rodar os consumidores. | 2 | 3 | **6** | Filtro de caminho em que `contracts/**` dispara todos os workflows, com um PR de prova que quebra um contrato e precisa ficar vermelho | Autor | E01 |
| **R-014** | **SEC** | Credencial no repositório público (INV-7) ou dependência com vulnerabilidade alta ou crítica (AD-12, AD-24). Um vazamento em repositório público não tem volta. | 2 | 3 | **6** | gitleaks em todo push e pre-commit; OSV-Scanner em todo lockfile; CI falha em alta ou crítica; Renovate ligado | Autor | E01 (scanners) e E04 (Renovate) |
| **R-019** | **BUS** | Falso positivo e homônimo (PRD, riscos). A Regra `ceap_invalid_supplier_document` marca como inválido um documento válido, vazio ou mascarado, e o Indício sai publicado com rótulo "não verificado" contra um parlamentar. | 2 | 3 | **6** | Tabela de casos de validação de CNPJ e CPF em teste unitário dbt antes da Regra; a revisão humana continua como segunda linha | Autor | E02 |
| **R-020** | **BUS** | Jurídico, LGPD e difamação (PRD, riscos; INV-3, INV-6). O perfil apresenta Indício como prova, ou mostra dado pessoal que não é evidência citada. | 2 | 3 | **6** | Teste de API do HTML do perfil: texto de "algo a checar", ausência de termos de culpa e só campos de evidência presentes | Autor | E03 |
| **R-021** | **DATA** | Fonte muda formato (PRD, riscos). A Câmara muda colunas ou codificação do arquivo da CEAP, e a ingestão grava lixo ou quebra em silêncio. | 3 | 2 | **6** | Validação de schema na ingestão com falha alta (código 1, sem `_LATEST`); canário noturno contra o site real | Autor | E01 (validação) e E04 (canário) |

#### Medium-Priority Risks (Score 3-5)

| Risk ID | Category | Description | Probability | Impact | Score | Mitigation | Owner |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ---------- | ----- |
| R-004 | BUS | Decisões de revisão lidas de jeitos diferentes (AD-20). Uma mudança de versão da Regra não marca `needs_rereview`. | 2 | 2 | 4 | Teste de integração com snapshot `review_decisions` como fonte dbt e versão de Regra maior | Autor (E02) |
| R-008 | OPS | Rodada repetida gera trabalho ou pacote duplicado (AD-18). Enche o armazenamento e confunde o `_LATEST`. | 2 | 2 | 4 | Teste de integração: segunda execução com entradas iguais sai com 0 e não grava pacote | Autor (E01, E02) |
| R-010 | DATA | Carga parcial visível no site (AD-21). O perfil mostra metade de uma publicação. | 2 | 2 | 4 | Teste de integração com Postgres real: falha no meio da carga mantém `current_publication_run` anterior | Autor (E03) |
| R-016 | OPS | Sem staging: o ensaio de deploy usa a própria VM. Um deploy ruim não tem ambiente intermediário. | 2 | 2 | 4 | Roteiro de deploy e volta testado no ensaio, trocando a tag da imagem pela anterior | Autor (E04) |
| R-017 | OPS | OQ-4 (provedor) segue aberta e o gate da Onda 0 exige deploy ensaiado. Sem provedor, o E04 não fecha. | 2 | 2 | 4 | Smoke do deploy no provedor escolhido; decisão antes do E04 | Autor com Winston (E04) |
| R-018 | BUS | O "pronto" do E03 precisa ser ajustado pela Sofia (OQ-10): o épico ainda diz "depois da rodada seguinte da inteligência". Os testes podem cobrar o comportamento errado. | 2 | 2 | 4 | Corrigir o épico (B-5) e cobrir "na hora" em teste de API | Sofia, depois autor (E03) |
| R-022 | OPS | Projeto de uma pessoa (PRD, riscos). Se o autor parar, ninguém consegue rodar a suíte. | 2 | 2 | 4 | `just test` verde a partir de um clone limpo, documentado e conferido no CI | Autor (E01) |

#### Low-Priority Risks (Score 1-2)

| Risk ID | Category | Description | Probability | Impact | Score | Action |
| ------- | -------- | ----------- | ----------- | ------ | ----- | ------ |
| R-001 | TECH | Cada serviço inventa seu próprio jeito de rodar, testar e importar código do outro (AD-13). | 1 | 2 | 2 | Document; checagem estática de import entre serviços |
| R-002 | OPS | Deploy de um serviço exige outro (AD-23, INV-10). | 1 | 2 | 2 | Document; subir cada imagem sozinha no ensaio |
| R-015 | PERF | Sem SLO formal antes do lançamento público. A rodada completa cresce sem ninguém ver. | 1 | 2 | 2 | Document; registrar a duração da rodada e comparar com o gatilho de 30 minutos |

#### Risk Category Legend

- **TECH**: Technical/Architecture (flaws, integration, scalability)
- **SEC**: Security (access controls, auth, data exposure)
- **PERF**: Performance (SLA violations, degradation, resource limits)
- **DATA**: Data Integrity (loss, corruption, inconsistency)
- **BUS**: Business Impact (UX harm, logic errors, revenue)
- **OPS**: Operations (deployment, config, monitoring)

---

### NFR Testability Requirements

**Purpose:** o que a arquitetura precisa oferecer para a validação de NFR ser automática depois. É planejamento, não avaliação de evidência.

| NFR Category    | Threshold / Requirement | Current Design Support | Gap / Decision Needed | Planned Evidence |
| --------------- | ----------------------- | ---------------------- | --------------------- | ---------------- |
| Security | TOTP obrigatório; nenhuma rota de cadastro; CSP com nonce em toda resposta; rate limit por IP no login e na busca; CI falha em vulnerabilidade alta ou crítica; correção em até 7 dias (AD-12, AD-22) | Supported | Números do rate limit: UNKNOWN | Testes de API do web, relatório gitleaks e OSV no CI, varredura de portas no ensaio |
| Performance | Sem SLO antes do lançamento. Gatilhos de decisão: rodada completa acima de 30 minutos, armazenamento acima de 5 GB | Partial | Latência do perfil: UNKNOWN (fora da Onda 0 por decisão) | Duração da rodada nos logs JSON (`run_id`), tamanho do bucket |
| Reliability | Jobs idempotentes; código de saída 0 ou 1; nenhum pacote parcial com `_LATEST`; troca transacional; `pg_dump` noturno (RPO de 24 h implícito) | Supported | RTO: UNKNOWN; restauração do backup sem ensaio previsto nas fontes | Testes de integração, ensaio de restauração semanal |
| Maintainability | Lint, type check e testes por pasta (AD-24); logs JSON com `run_id`; `just` com verbos iguais por serviço (AD-13) | Supported | Alvo de cobertura: UNKNOWN (proposto 80%) | Relatório de cobertura no CI, Ruff, mypy, Biome, tsc |

**Unknown thresholds:**

- Números do rate limit de login e de busca.
- Alvo de cobertura.
- RTO do banco.
- Ensaio de restauração.
- Latência do perfil, que fica fora por decisão: não há SLO antes do lançamento.

Os quatro primeiros viram itens de esclarecimento na seção Assumptions.

**Assessment boundary:** o status final PASS/CONCERNS/FAIL fica com o `nfr-assess`, depois que existir evidência da implementação.

---

### Testability Concerns and Architectural Gaps

**🚨 ACTIONABLE CONCERNS - Architecture Team Must Address.**

#### 1. Blockers to Fast Feedback (WHAT WE NEED FROM ARCHITECTURE)

| Concern | Impact | What Architecture Must Provide | Owner | Timeline |
| ------- | ------ | ------------------------------ | ----- | -------- |
| **`run_id` usa hora UTC e hex aleatório** | Testes não conseguem prever pastas nem comparar manifestos | Relógio e gerador injetáveis na biblioteca de protocolo (B-1) | Autor | 1ª história do E01 |
| **Escrita condicional só descrita para S3** | `file://` em dev pode sobrescrever sem acusar, e o teste passa em dev mas falha em prod | Mesma operação "criar se não existir" nos dois backends, com S3 local no CI (B-2) | Autor | E01 |
| **Login com TOTP e rate limit** | E2E e testes de API não conseguem logar, ou são bloqueados pelo próprio limite | `create-reviewer` chamável no setup, segredo TOTP de teste e limites por variável (B-3) | Autor | E03 |
| **Exportação de decisões "no máximo a cada 15 minutos" e carga a cada 15 minutos** | O E2E teria de esperar o timer | Um comando que dispara a exportação e a carga na hora; o timer só chama esse comando | Autor | E03 |
| **Site da Câmara** | Teste de PR dependendo de rede externa vira teste instável | A ingestão lê a fonte por um adaptador que aceita arquivo local; a fixture em `fixtures/ceap/` é a entrada dos testes | Autor | E01 |

#### 2. Architectural Improvements Needed (WHAT SHOULD BE CHANGED)

1. **Isolamento do armazenamento por teste**
   - **Current problem**: `RAPADURA_STORAGE_URI` aponta para uma raiz única (`.data/`).
   - **Required change**: cada teste ou worker recebe uma raiz temporária própria, e nenhum código monta caminho fora da biblioteca (AD-15 já exige isso).
   - **Impact if not fixed**: testes paralelos leem o `_LATEST` uns dos outros.
   - **Owner**: Autor
   - **Timeline**: E01

2. **Banco por worker no web**
   - **Current problem**: o Postgres do web é um só.
   - **Required change**: os testes criam um banco por worker a partir de um banco-modelo migrado pelo Drizzle Kit.
   - **Impact if not fixed**: testes de API e de carga interferem entre si, e a suíte fica instável.
   - **Owner**: Autor
   - **Timeline**: E03

3. **Rotas de log verificáveis**
   - **Current problem**: logs JSON com `run_id` estão definidos, mas sem lista de eventos.
   - **Required change**: os eventos principais (`package_written`, `nothing_to_do`, `schema_mismatch`) ficam fixos como constantes, para os testes poderem afirmar sobre eles.
   - **Impact if not fixed**: a observabilidade da rodada não é testável.
   - **Owner**: Autor
   - **Timeline**: E01

---

### Testability Assessment Summary

**📊 CURRENT STATE - FYI.**

#### What Works Well

- ✅ O manifesto com SHA-256 e contagem de linhas por arquivo é um oráculo pronto para testes de integração e de contrato.
- ✅ Os jobs são programas em lote sem estado, com código de saída definido, então dá para testar cada um sozinho.
- ✅ O núcleo funcional com bordas finas permite que regras e transformações sejam testadas sem I/O.
- ✅ O id do Indício tem fórmula exata e um único lugar de cálculo (AD-19).
- ✅ Como a reconstrução é completa a cada rodada e o DuckDB é descartável, as rodadas se reproduzem a partir dos pacotes de entrada.
- ✅ A fixture da CEAP já está prevista no layout (`fixtures/ceap/`).

#### Accepted Trade-offs (No Action Required)

Para a Onda 0, estas escolhas são aceitáveis:

- **Sem teste de carga (k6):** não há SLO nem público antes do lançamento. Revisitar antes do lançamento público.
- **Sem Pact:** os contratos são arquivos Parquet descritos por proto, não chamadas HTTP entre serviços. O teste de contrato proto→Arrow cobre o mesmo risco.
- **Um só E2E:** o caminho dourado da fixture até o perfil (AD-24). O resto fica em níveis mais baixos.

Isso é aceitável para a Onda 0 e precisa ser revisto antes do lançamento público.

---

### Risk Mitigation Plans (High-Priority Risks ≥6)

**Purpose**: mitigação dos 12 riscos de nota 6 ou mais. Todos precisam estar resolvidos antes do gate da Onda 0.

#### R-003: Pacote lido pela metade ou protocolo divergente (Score: 6) - HIGH

**Mitigation Strategy:**

1. Uma biblioteca de protocolo em Python e outra em TS dentro de `contracts/`, com um conjunto de pacotes-exemplo compartilhado pelos dois testes.
2. Testes de integração para três casos: run sem manifesto ignorado, falha antes do `_LATEST` mantendo o run anterior, e manifesto com hash errado recusado.
3. As duas linguagens leem os mesmos pacotes-exemplo e precisam chegar ao mesmo resultado.

**Owner:** Autor
**Timeline:** E01
**Status:** Planned
**Verification:** P0-001 verde nas duas linguagens.

#### R-005: Indício por sobrenome ou sem fonte publicado (Score: 6) - HIGH

**Mitigation Strategy:**

1. Fixture com uma linha `SURNAME_ONLY` e uma linha sem evidência na saída da Regra.
2. Teste de data do dbt e teste de integração do pacote `publication` afirmando que nenhuma das duas sai.
3. Teste de contrato exigindo `match_basis` e lista de evidência não vazia em cada linha.

**Owner:** Autor
**Timeline:** E02
**Status:** Planned
**Verification:** P0-002 verde.

#### R-006: Parquet diverge do proto (Score: 6) - HIGH

**Mitigation Strategy:**

1. Uma única função proto→Arrow em `contracts/python`, com teste unitário do mapa de tipos fixo, que proíbe `Timestamp`, `Any`, `map` e `oneof`.
2. Teste de contrato em cada produtor: o schema do Parquet gravado é igual ao schema da função.
3. `buf lint` (STANDARD) e `buf breaking` contra `main` no CI.

**Owner:** Autor
**Timeline:** E01 para `package` e `collections_ceap`, E02 para `publication` e E03 para `review_decisions`
**Status:** Planned
**Verification:** P0-003 verde e um PR de prova com campo removido falhando no `buf breaking`.

#### R-007: Coleta sobrescrita (Score: 6) - HIGH

**Mitigation Strategy:**

1. Operação "criar se não existir" no `raw_store`, com o mesmo erro tipado em `file://` e em `s3://`.
2. Teste de integração nos dois backends: segunda escrita com a mesma chave não muda bytes nem data de modificação.
3. S3 local em contêiner no CI.

**Owner:** Autor
**Timeline:** E01
**Status:** Planned
**Verification:** P0-004 verde nos dois backends.

#### R-009: id do Indício instável (Score: 6) - HIGH

**Mitigation Strategy:**

1. Vetores fixos de id (entrada e hash esperado) num teste unitário dbt da macro.
2. Teste de propriedade em Python (Hypothesis): a permutação das chaves de evidência não muda o id, e chaves diferentes mudam o id.
3. Teste de reprocessamento: a mesma Coleta gera os mesmos ids.

**Owner:** Autor
**Timeline:** E02
**Status:** Planned
**Verification:** P0-005 verde.

#### R-011: Revisor sem segundo fator ou criado pela internet (Score: 6) - HIGH

**Mitigation Strategy:**

1. Testes de API para quatro casos: nenhuma rota de cadastro responde, login sem TOTP verificado não abre sessão de revisor, ação de decisão sem sessão é recusada, e TOTP errado é recusado.
2. Teste do CLI `create-reviewer`.

**Owner:** Autor
**Timeline:** E03
**Status:** Planned
**Verification:** P0-006 verde.

#### R-012: Postgres ou jobs expostos (Score: 6) - HIGH

**Mitigation Strategy:**

1. Teste no CI que lê o compose de produção já resolvido e falha se algum serviço além do web estiver na rede pública ou publicar porta.
2. Varredura de portas de fora da VM no deploy ensaiado: só 80 e 443 respondem.

**Owner:** Autor
**Timeline:** E04
**Status:** Planned
**Verification:** P0-007 verde e relatório da varredura salvo.

#### R-013: CI não acusa contrato quebrado (Score: 6) - HIGH

**Mitigation Strategy:**

1. Filtros de caminho em que `contracts/**` dispara os workflows `ingestion`, `intelligence` e `web`.
2. Um PR de prova que quebra um contrato e precisa ficar vermelho nos consumidores.

**Owner:** Autor
**Timeline:** E01
**Status:** Planned
**Verification:** P1-007 com o PR de prova registrado.

#### R-014: Credencial vazada ou dependência vulnerável (Score: 6) - HIGH

**Mitigation Strategy:**

1. gitleaks em pre-commit e em todo push.
2. OSV-Scanner em todo lockfile, falhando em alta ou crítica.
3. Renovate ligado (E04).
4. Um teste de prova com segredo falso, que precisa barrar o commit.

**Owner:** Autor
**Timeline:** E01 e E04
**Status:** Planned
**Verification:** P0-008 verde.

#### R-019: Falso positivo da Regra (Score: 6) - HIGH

**Mitigation Strategy:**

1. Tabela de casos de CNPJ e CPF: válido, dígito verificador errado, vazio, mascarado, com e sem pontuação, só zeros e tamanho errado.
2. Teste unitário dbt da Regra com essa tabela, escrito antes da Regra.
3. Documento vazio ou mascarado fica fora da Regra até o refinamento do E02 decidir.

**Owner:** Autor
**Timeline:** E02
**Status:** Planned
**Verification:** P0-009 verde.

#### R-020: Perfil apresenta Indício como culpa ou expõe dado pessoal (Score: 6) - HIGH

**Mitigation Strategy:**

1. Teste de API do HTML renderizado no servidor, com três afirmações: o texto apresenta o Indício como "algo a checar", não aparece nenhum termo de culpa da lista negativa, e o perfil só mostra campos da evidência citada.
2. Teste de contrato do `publication` que permite só os campos públicos.

**Owner:** Autor
**Timeline:** E03
**Status:** Planned
**Verification:** P0-010 verde.

#### R-021: Câmara muda o formato da CEAP (Score: 6) - HIGH

**Mitigation Strategy:**

1. Validação de colunas, tipos e codificação na ingestão. Diferença gera evento `schema_mismatch`, saída com código 1 e nenhum `_LATEST` novo.
2. Canário noturno contra o site real, fora do CI de PR.

**Owner:** Autor
**Timeline:** E01 e E04
**Status:** Planned
**Verification:** P1-008 verde e canário rodando.

---

### Assumptions and Dependencies

#### Assumptions

1. Documento de fornecedor vazio ou mascarado não conta como "inválido" na Regra `ceap_invalid_supplier_document` até o refinamento do E02 decidir.
2. Alvo de cobertura de linha de 80% nos núcleos Python e no `app/server` do web. O autor confirma.
3. Rate limit de teste configurável por variável. Os números de produção ficam como item de esclarecimento (UNKNOWN).
4. Não existe QA dedicado: o autor escreve os testes junto com cada história.

#### Dependencies

1. Correção do "pronto" do E03 pela Sofia (B-5). Necessária antes do refinamento do E03.
2. OQ-4 (provedor). Necessária antes do E04.
3. Um S3 local open source em contêiner para o CI (B-2). Necessário no E01. A escolha da ferramenta fica com o setup do framework.

#### Risks to Plan

- **Risk**: o E2E de três serviços com Postgres e S3 local passa de 15 minutos no PR.
  - **Impact**: o feedback fica lento e o autor tende a pular a suíte.
  - **Contingency**: o E2E roda só em PRs que tocam `services/` ou `contracts/`, e no noturno.

---

**End of Architecture Document.**

**Next Steps for Architecture Team:**

1. Revisar o Quick Guide e priorizar os bloqueios B-1 a B-5.
2. Confirmar donos e prazos dos riscos de nota 6 ou mais.
3. Validar as premissas e dependências.
4. Responder aos itens UNKNOWN.

**Next Steps for QA Team:**

1. Resolver os bloqueios da primeira história.
2. Usar o documento de QA ([test-design-qa.md](test-design-qa.md)) para os cenários.
3. Montar a infraestrutura de testes com o framework/CI (TF).
