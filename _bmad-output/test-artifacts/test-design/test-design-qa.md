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
  - _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-*/epic-*.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
---

# Test Design for QA: Rapadura — Fundação (INIT-01, Onda 0)

**Purpose:** Receita de execução dos testes: o que testar, como testar e o que os testes precisam de outras partes.

**Date:** 2026-12-18
**Author:** Murat (TEA) com o autor
**Status:** Draft
**Project:** Rapadura (`rapadura`)

**Related:** As preocupações de testabilidade e os bloqueios de arquitetura estão no [documento de arquitetura](test-design-architecture.md).

---

## Executive Summary

**Scope:** os quatro épicos da Onda 0. Uma Coleta da CEAP vira pacote, um Indício da CEAP é publicado, o revisor decide e o perfil mostra, e o sistema roda sozinho com deploy ensaiado. O caminho cruza os três serviços (`ingestion`, `intelligence`, `web`) e `contracts/`.

**Risk Summary:**

- Total Risks: 22 (12 high-priority score ≥6, 7 medium, 3 low)
- Critical Categories: DATA (4 altos), SEC (3 altos), BUS (3 altos)

**Coverage Summary:**

- P0 tests: ~48 (integridade de pacote e contrato, id estável, Regra, segurança do revisor, texto público)
- P1 tests: ~30 (idempotência, carga atômica, decisões, CSP, rate limit, dinheiro em centavos)
- P2 tests: ~10 (deploy independente, volta de versão, configuração, restauração)
- P3 tests: ~3 (duração da rodada, formato de log)
- **Total**: ~91 tests (~60 a 105 horas com uma pessoa, ou ~1,5 a 3 semanas de dedicação integral)

---

## Not in Scope

| Item | Reasoning | Mitigation |
| ---- | --------- | ---------- |
| **Teste de carga e performance (k6)** | Não há SLO nem público antes do lançamento (arch-spine, Envelope) | Duração da rodada registrada (P3-001); revisitar antes do lançamento público |
| **Pact / contratos HTTP entre serviços** | Os serviços trocam arquivos Parquet descritos por proto, não chamadas HTTP (AD-2, AD-11) | Teste de contrato proto→Arrow (P0-003) e `buf breaking` |
| **Busca por nome, fila priorizada, perfil modelo B** | Fora da Onda 0 (E03, Boundaries; INIT-06) | Test design do INIT-06 |
| **Identidade visual e regressão visual** | A tela da Onda 0 é mínima até o `ux-system` da Sally | Test design antes da Onda 1 |
| **Outras Regras da Rosie, CEAPS, Splink** | Fora da Onda 0 (E02, Boundaries) | Test design de INIT-02 e INIT-04 |
| **Teste de invasão contra alvo vivo** | Sem lançamento público; a revisão de segurança com o Winston vem antes do gate (roadmap) | Testes de API de segurança e varredura de portas no ensaio |

**Note:** estes itens foram revistos e aceitos como fora do escopo pelo autor nos documentos de origem.

---

## Dependencies & Test Blockers

**CRITICAL:** os testes não avançam sem estes itens.

### Backend/Architecture Dependencies (Pre-Implementation)

**Source:** o Quick Guide do documento de arquitetura tem os planos de mitigação.

1. **B-1: relógio e gerador injetáveis no `run_id`.** Responsável: autor, no E01.
   - Os testes precisam de pastas de run previsíveis.
   - Sem isso, nenhum teste de pacote consegue afirmar caminho ou manifesto.
2. **B-2: escrita condicional igual em `file://` e `s3://`, com S3 local no CI.** Responsável: autor, no E01.
   - Os testes precisam provar a imutabilidade do raw (INV-8) nos dois backends.
   - Sem isso, P0-004 só cobre metade do risco.
3. **B-3: ganchos de teste do web.** Responsável: autor, no E03.
   - Os testes precisam de três coisas: `create-reviewer` no setup, segredo TOTP de teste e rate limit configurável.
   - Sem isso, P0-006, P0-012 e P1-009 não conseguem logar.
4. **B-4: `contracts/**` dispara todos os workflows.** Responsável: autor, no E01.
   - Sem isso, contrato quebrado passa no CI (R-013).
5. **B-5: "pronto" do E03 alinhado à AD-21 ("na hora").** Responsável: Sofia.
   - Sem isso, P1-005 cobra o comportamento errado.

### QA Infrastructure Setup (Pre-Implementation)

1. **Test Data Factories** - autor
   - `fixtures/ceap/`: amostra pequena da CEAP real, versionada. Inclui um fornecedor com CNPJ válido, um com dígito errado, um vazio e um mascarado. Inclui também os formatos reais de valor (AD-28 do E01): ponto decimal com 0 a 2 casas, negativo e vazio.
   - Fábricas de linhas proto (Python e TS) com dados sintéticos e ids únicos por teste.
   - Revisor de teste criado por `create-reviewer`, com e-mail único por worker.
   - Nenhum dado pessoal real fora do que a CEAP já publica.

2. **Test Environments** - autor
   - Local: `just test` sobe Postgres 18 e o S3 local por `infra/compose.dev.yaml`. Cada teste recebe uma raiz de armazenamento temporária.
   - CI/CD: GitHub Actions por pasta. Postgres e S3 local rodam como contêineres de serviço, e o E2E usa as imagens construídas no próprio PR.
   - Staging: não existe (arch-spine). O ensaio de deploy na VM faz esse papel no E04.

**Factory pattern (API do web com playwright-utils):**

```typescript
import { test } from '@seontechnologies/playwright-utils/api-request/fixtures';
import { expect } from '@playwright/test';
import { faker } from '@faker-js/faker';

test('@P0 @API @Security decision without reviewer session is rejected', async ({ apiRequest }) => {
  const indicioId = faker.string.hexadecimal({ length: 64, casing: 'lower', prefix: '' });

  const { status } = await apiRequest({
    method: 'POST',
    path: `/review/indicios/${indicioId}/decision`,
    body: { decision: 'confirmed', reason: 'test' },
  });

  expect(status).toBe(401);
});
```

---

## Risk Assessment

**Note:** os detalhes completos estão no documento de arquitetura. Aqui ficam só os riscos que orientam os testes.

### High-Priority Risks (Score ≥6)

| Risk ID | Category | Description | Score | QA Test Coverage |
| ------- | -------- | ----------- | ----- | ---------------- |
| **R-003** | DATA | Leitor pega pacote pela metade; formatos de `run_id` ou manifesto divergem | **6** | P0-001 |
| **R-005** | BUS | Indício por sobrenome ou sem fonte publicado | **6** | P0-002 |
| **R-006** | DATA | Schema do Parquet diverge do proto | **6** | P0-003 |
| **R-007** | DATA | Coleta sobrescrita | **6** | P0-004 |
| **R-009** | DATA | Dois cálculos do id estável; decisões perdidas | **6** | P0-005 |
| **R-011** | SEC | Revisor criado pela internet ou sem segundo fator | **6** | P0-006 |
| **R-012** | SEC | Jobs ou Postgres expostos à internet | **6** | P0-007 |
| **R-013** | TECH | CI não acusa contrato quebrado | **6** | P1-007 |
| **R-014** | SEC | Credencial no repositório ou dependência vulnerável | **6** | P0-008 |
| **R-019** | BUS | Falso positivo da Regra de documento inválido | **6** | P0-009 |
| **R-020** | BUS | Perfil apresenta Indício como culpa ou expõe dado pessoal | **6** | P0-010 |
| **R-021** | DATA | Câmara muda o formato da CEAP | **6** | P1-008 |

### Medium/Low-Priority Risks (Score 1-5)

| Risk ID | Category | Description | Score | QA Test Coverage |
| ------- | -------- | ----------- | ----- | ---------------- |
| R-001 | TECH | Serviço importa código de outro fora de `contracts/` | 2 | P2-001 |
| R-002 | OPS | Deploy de um serviço exige outro | 2 | P2-002 |
| R-004 | BUS | Decisões lidas de jeitos diferentes; `needs_rereview` não marcado | 4 | P1-001 |
| R-008 | OPS | Rodada repetida gera pacote duplicado | 4 | P1-002 |
| R-010 | DATA | Carga parcial visível no site | 4 | P1-003 |
| R-015 | PERF | Sem SLO; rodada cresce sem ninguém ver | 2 | P3-001 |
| R-016 | OPS | Sem staging; deploy ruim sem ambiente intermediário | 4 | P2-003 |
| R-017 | OPS | OQ-4 aberta bloqueia o deploy ensaiado | 4 | P1-004 |
| R-018 | BUS | "Pronto" do E03 cobra decisão só depois da rodada | 4 | P1-005 |
| R-022 | OPS | Projeto de uma pessoa; ninguém mais roda a suíte | 4 | P2-004 |

---

## NFR Test Coverage Plan

**Purpose:** mapear cada NFR para a validação planejada. Esta seção diz que evidência criar, sem dar status final.

| NFR Category | Requirement / Threshold | Planned Validation | Tool / Level | Evidence Artifact | Priority |
| ------------ | ----------------------- | ------------------ | ------------ | ----------------- | -------- |
| Security | TOTP obrigatório, sem cadastro, CSP com nonce, rate limit por IP, CI falha em alta ou crítica (AD-12, AD-22) | P0-006, P0-007, P0-008, P1-006, P1-009 | Playwright API, gitleaks, OSV-Scanner, varredura de portas | Relatório Playwright, SARIF do gitleaks e do OSV, relatório da varredura | P0 |
| Performance | Sem SLO; gatilho de 30 minutos por rodada completa | P3-001 | Log JSON da rodada | Duração por `run_id` no log do job | P3 |
| Reliability | Jobs idempotentes, código 0 ou 1, nenhum `_LATEST` parcial, troca transacional, `pg_dump` noturno | P0-001, P1-002, P1-003, P2-006 | pytest, Vitest com Postgres real | Relatórios JUnit do CI; registro do ensaio de restauração | P0 |
| Maintainability | Lint, type check e testes por pasta; cobertura proposta de 80% | P2-004 e o pipeline do AD-24 | Ruff, mypy, Biome, tsc, coverage.py, Vitest coverage | Relatório de cobertura por serviço | P2 |

**Missing thresholds or evidence sources:** números do rate limit (UNKNOWN), alvo de cobertura (80%, confirmado), RTO (UNKNOWN), ensaio de restauração (proposto semanal, a confirmar).

---

## Entry Criteria

**Os testes de cada história só começam quando:**

- [ ] O "pronto" da história cita os cenários deste plano que ela cobre
- [ ] Os bloqueios que ela usa (B-1 a B-5) estão resolvidos
- [ ] `fixtures/ceap/` contém os casos de documento e de valor listados acima
- [ ] Postgres 18 e o S3 local sobem com `just dev`
- [ ] O framework de testes do serviço está montado (TF)
- [ ] Os testes P0 da história foram escritos primeiro e falham pelo motivo certo (ATDD)

## Exit Criteria

**Um épico só fecha quando:**

- [ ] Todos os testes P0 do épico passam
- [ ] Os testes P1 passam ou cada falha tem triagem e aceite do autor
- [ ] Nenhum risco ≥6 do épico está sem mitigação
- [ ] A cobertura de linha dos núcleos Python e do `app/server` está em 80% ou mais
- [ ] Nenhum `.only`, `skip` sem motivo ou espera fixa entrou no branch
- [ ] O E2E do caminho dourado (P0-012) está verde no fechamento do E03 e do E04

---

## Test Coverage Plan

**IMPORTANT:** P0, P1, P2 e P3 indicam **prioridade e risco**, não o momento de execução. Os momentos estão em Execution Strategy.

Cada risco pontuado aparece em uma única linha, no nível onde a falha fica observável primeiro. As linhas com `-` cobrem um comportamento exigido pelo épico ou pela arquitetura que não tem risco registrado.

### P0 (Critical)

**Criteria:** Critical business, security, data-integrity, or compliance impact with no safe workaround. Risk score is supporting evidence and is not a required condition.

| Test IDs | Requirement | Test Level | Risk Link | Test Count | Notes |
| -------- | ----------- | ---------- | --------- | ---------: | ----- |
| **P0-001** | Protocolo de pacote: run sem manifesto ignorado; `_LATEST` escrito por último; falha antes do `_LATEST` mantém o run anterior; hash errado recusado; Python e TS leem os mesmos pacotes-exemplo (AD-15) | Integration | R-003 | 6 | Mecanismo: escrita e leitura de arquivos no armazenamento. Fronteira: um store (pasta de pacotes), logo Integration. Consequência: Indício gerado de dado parcial. Contorno: nenhum automático. |
| **P0-002** | Pacote `publication` exclui `match_basis = SURNAME_ONLY` e Indício sem evidência (AD-17, INV-1, INV-4) | Integration | R-005 | 3 | Mecanismo: modelo dbt grava o pacote. Fronteira: arquivo de saída, logo Integration. Consequência: exposição jurídica. Contorno: nenhum antes da publicação. |
| **P0-003** | Parquet de cada produtor tem schema igual ao Arrow do descriptor set; mapa de tipos fixo; `buf lint` STANDARD e `buf breaking` contra `main` (AD-14, AD-11) | API | R-006 | 5 | Mecanismo: contrato entre serviços. Fronteira: contrato de um serviço, logo API. Consequência: dinheiro ou campo corrompido no consumidor. Contorno: nenhum, a divergência pode ser silenciosa. Casos: tipos, enum como texto, lista, struct e tipos proibidos. |
| **P0-004** | Raw endereçado por conteúdo: segunda escrita da mesma chave não altera bytes, em `file://` e no S3 local com `If-None-Match: *` (AD-16, INV-8) | Integration | R-007 | 4 | Mecanismo: escrita no store. Fronteira: um store, logo Integration. Consequência: perda de evidência. Contorno: nenhum. |
| **P0-005** | id do Indício: vetores fixos da macro; permutar chaves não muda o id; chaves diferentes mudam o id; reprocessar a mesma Coleta gera os mesmos ids (AD-19, AD-4) | Unit | R-009 | 4 | Mecanismo: função pura na macro dbt. Fronteira: nenhuma, logo Unit. Consequência: Indício descartado volta ao público. Contorno: revisar tudo de novo, o que não é seguro. Hypothesis só como oráculo. |
| **P0-006** | Login de revisor: nenhuma rota de cadastro responde; sessão sem TOTP verificado não decide; decisão sem sessão é recusada; TOTP errado é recusado; `create-reviewer` cria conta (AD-22) | API | R-011 | 5 | Mecanismo: rotas HTTP do web. Fronteira: HTTP de um serviço, logo API. Consequência: terceiros confirmam ou descartam Indícios. Contorno: nenhum. |
| **P0-007** | Só o web na rede pública: compose de produção resolvido sem porta de Postgres ou de job publicada; varredura de fora da VM vê só 80 e 443 (AD-23, AD-9) | E2E | R-012 | 2 | Mecanismo: rede de vários contêineres. Fronteira: mais de um deployable, logo E2E. Consequência: dados e contas expostos. Contorno: nenhum. A checagem do compose roda no CI e a varredura no ensaio do E04. |
| **P0-008** | gitleaks barra um segredo falso em pre-commit e no CI; OSV-Scanner falha em vulnerabilidade alta ou crítica (INV-7, AD-12, AD-24) | Integration | R-014 | 3 | Mecanismo: varredura dos arquivos do repositório. Fronteira: um store (repositório), logo Integration. Consequência: vazamento sem volta em repositório público. Contorno: nenhum. |
| **P0-009** | Regra `ceap_invalid_supplier_document`: CNPJ e CPF válidos, dígito errado, vazio, mascarado, com e sem pontuação, só zeros, tamanho errado | Unit | R-019 | 10 | Mecanismo: lógica da Regra no dbt. Fronteira: nenhuma, logo Unit (teste unitário dbt). Consequência: Indício falso contra parlamentar real. Contorno: o revisor descarta, mas só depois da exposição pública. Por isso é P0. |
| **P0-010** | Perfil renderizado no servidor apresenta Indício como "algo a checar", sem termos de culpa, e mostra só campos de evidência citada (INV-3, INV-6) | API | R-020 | 3 | Mecanismo: HTML da rota pública. Fronteira: HTTP do web, logo API. Consequência: difamação ou violação da LGPD. Contorno: nenhum. |
| **P0-011** | Indício sem Decisão de revisão aparece com o rótulo "não verificado" no perfil (INV-2) | API | - | 2 | Exigido pelo "pronto" do E03. Consequência: Indício sem revisão parece confirmado. Contorno: nenhum. |
| **P0-012** | Caminho dourado: a fixture da CEAP atravessa ingestão, inteligência e carga do web, e o Playwright vê o Indício no perfil (AD-24) | E2E | - | 1 | Gate da Onda 0. Usa os comandos de disparo imediato da carga (sem esperar timer) e um armazenamento e banco isolados. |

**Total P0:** ~48 tests

---

### P1 (High)

**Criteria:** Core, frequent, or complex behavior with material user reach and a limited workaround. Risk score is supporting evidence and is not a required condition.

| Test IDs | Requirement | Test Level | Risk Link | Test Count | Notes |
| -------- | ----------- | ---------- | --------- | ---------: | ----- |
| **P1-001** | Snapshot `review_decisions` lido como fonte dbt; decisão com versão de Regra menor gera `needs_rereview = true` (AD-20) | Integration | R-004 | 3 | Mecanismo: pacote de entrada lido pelo dbt. Fronteira: arquivo, logo Integration. Consequência: decisão antiga vale para Regra nova. Contorno: revisão manual da fila. |
| **P1-002** | Job com entradas iguais sai com 0 e não grava pacote; falha sai com 1 e não move `_LATEST` (AD-18) | Integration | R-008 | 4 | Mecanismo: comparação do manifesto com o `_LATEST`. Fronteira: store, logo Integration. Consequência: pacotes duplicados. Contorno: limpar à mão. |
| **P1-003** | Carga do web: uma publicação por transação; falha no meio mantém o `current_publication_run` anterior (AD-21) | Integration | R-010 | 3 | Mecanismo: transação no Postgres. Fronteira: um store, logo Integration. Consequência: perfil incompleto por até 15 minutos. Contorno: a próxima carga corrige. |
| **P1-004** | Smoke do deploy no provedor de OQ-4: web responde por TLS e lê a publicação | E2E | R-017 | 1 | Mecanismo: deploy completo. Fronteira: vários deployables, logo E2E. Consequência: gate da Onda 0 não fecha. Contorno: adiar o gate. |
| **P1-005** | Decisão salva pelo revisor aparece no perfil na hora, antes da próxima rodada da inteligência (AD-21, OQ-10) | API | R-018 | 2 | Mecanismo: leitura do Postgres do web. Fronteira: HTTP do web, logo API. Consequência: Indício descartado segue visível até a rodada. Contorno: esperar a rodada. Depende de B-5. |
| **P1-006** | Toda resposta traz Content Security Policy com nonce, e as páginas públicas saem renderizadas no servidor (AD-10, AD-12) | API | - | 2 | Exigido pelo "pronto" do E03. |
| **P1-007** | PR de prova que muda `contracts/` dispara os workflows de todos os serviços e fica vermelho quando quebra um consumidor (AD-24) | Integration | R-013 | 1 | Mecanismo: filtros de caminho do CI sobre o repositório. Fronteira: um store, logo Integration. Consequência: contrato quebrado chega a `main`. Contorno: o E2E pode pegar depois. |
| **P1-008** | Arquivo da CEAP com coluna faltando, coluna nova ou codificação diferente gera `schema_mismatch`, código 1 e nenhum `_LATEST` novo | Integration | R-021 | 3 | Mecanismo: o parser lê o arquivo da fonte. Fronteira: arquivo, logo Integration. Consequência: Coleta com lixo. Contorno: o último pacote bom continua valendo. O canário noturno é evidência complementar. |
| **P1-009** | Login e busca devolvem 429 depois do limite por IP (AD-22) | API | - | 2 | Os números de produção são UNKNOWN; o teste usa limites por variável. |
| **P1-010** | Depois de um lote de decisões, o web exporta o snapshot completo `review_decisions/v1` com manifesto válido (AD-21) | Integration | - | 2 | O disparo é feito por comando, sem esperar 15 minutos. |
| **P1-011** | Valores da CEAP viram `int64` em centavos sem perda: `49.9`, `-3393.53` (estorno), `0` e vazio (null em campo `optional`); `1,50`, `1.234,56`, `1.505` e vazio em campo obrigatório geram `schema_mismatch` (AD-11, AD-28 do E01) | Unit | - | 5 | Função pura do núcleo da ingestão. Formato medido na fonte real em 2026-12-18. |
| **P1-012** | O pacote `collections_ceap` lista as chaves raw e as URLs de origem; nova rodada com arquivo novo gera novo `run_id` (AD-16, E01) | Integration | - | 2 | Exigido pelo "pronto" do E01. |

**Total P1:** ~30 tests

---

### P2 (Medium)

**Criteria:** Secondary behavior with narrower user reach and an acceptable workaround. Risk score is supporting evidence and is not a required condition.

| Test IDs | Requirement | Test Level | Risk Link | Test Count | Notes |
| -------- | ----------- | ---------- | --------- | ---------: | ----- |
| **P2-001** | Nenhum serviço importa código de outro fora de `contracts/` (AD-13) | Unit | R-001 | 1 | Checagem estática de import. Consequência: acoplamento. Contorno: refatorar. |
| **P2-002** | Cada imagem sobe e roda sozinha, sem os outros serviços (AD-8, INV-10) | E2E | R-002 | 3 | Fronteira: mais de um deployable. Contorno: deploy conjunto. |
| **P2-003** | No ensaio, voltar o web para a tag anterior restaura o serviço | E2E | R-016 | 1 | Fronteira: deploy. Contorno: corrigir para frente. |
| **P2-004** | `just test` passa a partir de um clone limpo no CI (AD-13) | Integration | R-022 | 1 | Contorno: o autor roda local. |
| **P2-005** | Variáveis `RAPADURA_*` inválidas ou faltando derrubam o serviço na partida com mensagem clara (pydantic-settings e zod) | Unit | - | 3 | Convenção de config do arch-spine. |
| **P2-006** | Um `pg_dump` noturno restaura num Postgres vazio e o perfil volta a abrir | Integration | - | 1 | Só vale se a OQ-4 não escolher banco gerenciado (AD-23). |

**Total P2:** ~10 tests

---

### P3 (Low)

**Criteria:** Rare, cosmetic, or experimental behavior with minimal impact and an easy workaround. Risk score is supporting evidence and is not a required condition.

| Test IDs | Requirement | Test Level | Risk Link | Test Count | Notes |
| -------- | ----------- | ---------- | --------- | ---------: | ----- |
| **P3-001** | A rodada completa registra a duração no log com `run_id`, e o CI avisa quando passar de 30 minutos | E2E | R-015 | 1 | Gatilho do arch-spine para o cache do DuckDB. Aviso, não falha. |
| **P3-002** | Logs são JSON por linha com `ts`, `level`, `service`, `run_id`, `event` | Unit | - | 2 | Convenção de logs do arch-spine. |

**Total P3:** ~3 tests

---

## Execution Strategy

**Philosophy:** rodar tudo no PR se couber em menos de 15 minutos, e adiar só o que depende de rede externa, é caro ou é longo. Playwright e pytest com paralelismo (`--workers`, `pytest-xdist`) rodam centenas de testes em 10 a 15 minutos.

**Organized by TOOL TYPE:**

### Every PR: suítes por pasta alterada (~10-15 min)

- `contracts/`: `buf lint`, `buf breaking`, testes do protocolo em Python e TS, e P0-003. Mudança aqui dispara os workflows de todos os serviços (B-4).
- `services/ingestion` e `services/intelligence`: Ruff, mypy, pytest (unit e integration com S3 local), `dbt build` com unit tests e data tests sobre a fixture.
- `services/web`: Biome, tsc, Vitest (unit e integration com Postgres real) e Playwright API.
- Todo push: gitleaks. Todo lockfile alterado: OSV-Scanner.
- PRs que tocam `services/` ou `contracts/`: E2E do caminho dourado (P0-012) com as imagens do PR.

**Why run in PRs:** a fixture é pequena e não há infraestrutura paga.

### Nightly: canário e varreduras (~10-20 min)

- Canário contra o site da Câmara: baixa o arquivo atual e roda só a validação de schema da ingestão (complementa P1-008).
- OSV-Scanner em todos os lockfiles, mesmo sem mudança.
- E2E do caminho dourado em `main`, com a medição de duração (P3-001).

**Why defer to nightly:** depende de rede externa, e um teste de PR que depende de rede fica instável.

### Weekly: restauração (~15 min)

- Ensaio de restauração do `pg_dump` (P2-006), enquanto o banco não for gerenciado.

**Manual tests** (fora da automação):

- Varredura de portas de fora e volta de versão no ensaio de deploy do E04 (P0-007 parte 2, P2-003). Os dois são roteirizados, mas rodam na VM.

---

## QA Effort Estimate

**Esforço só de desenvolvimento de testes, feito pelo autor junto com cada história:**

| Priority | Count | Effort Range | Notes |
| -------- | ----- | ------------ | ----- |
| P0 | ~48 | ~30-50 horas | Protocolo em duas linguagens, S3 local, TOTP, Regra |
| P1 | ~30 | ~20-35 horas | Integração com Postgres e dbt |
| P2 | ~10 | ~8-15 horas | Deploy e configuração |
| P3 | ~3 | ~2-4 horas | Logs |
| **Total** | ~91 | **~60-105 horas (~1,5-3 semanas)** | **Uma pessoa, em paralelo ao código; inclui o setup do framework** |

**Assumptions:**

- Inclui escrever, depurar e ligar no CI.
- Não inclui manutenção, que fica em ~10% do esforço.
- Supõe o framework montado pelo TF.

**Dependencies from other teams:**

- Veja Dependencies & Test Blockers.

---

## Implementation Planning Handoff (Optional)

| Work Item | Owner | Target Milestone (Optional) | Dependencies/Notes |
| --------- | ----- | --------------------------- | ------------------ |
| Framework de testes e CI por pasta (TF, escopo `both`) | Murat com o autor | Antes da 1ª história do E01 | B-4 |
| Relógio e gerador injetáveis no protocolo | Autor | 1ª história do E01 | B-1 |
| `raw_store` com escrita condicional e S3 local | Autor | E01 | B-2 |
| `fixtures/ceap/` com os casos de documento e de valor | Autor | E01 | P0-009, P1-011 |
| Ganchos de teste do web | Autor | E03 | B-3 |
| Corrigir o "pronto" do E03 | Sofia | Refinamento do E03 | B-5 |

---

## Tooling & Access

| Tool or Service | Purpose | Access Required | Status |
| --------------- | ------- | --------------- | ------ |
| S3 local open source em contêiner | Testar a escrita condicional (P0-004) | Nenhum | Pending (escolha no TF) |
| GitHub Actions | CI por pasta | Organização `rapadura-br` e repositório | Pending (o autor cria) |

**Access requests needed (if any):**

- [ ] Criar a organização `rapadura-br` e o repositório no GitHub para o CI rodar

---

## Interworking & Regression

| Service/Component | Impact | Regression Scope | Validation Steps |
| ----------------- | ------ | ---------------- | ---------------- |
| **contracts/** | Todo serviço lê dele | Todos os workflows | B-4 e `buf breaking` |
| **ingestion** | Produz `collections_ceap` | Testes da inteligência que leem o pacote | P0-003, P0-012 |
| **intelligence** | Produz `publication` e lê `review_decisions` | Testes de carga do web | P0-003, P1-001, P0-012 |
| **web** | Produz `review_decisions` | Testes da inteligência | P1-010, P0-012 |

**Regression test strategy:**

- O E2E do caminho dourado é a regressão entre serviços e roda em todo PR que toca `services/` ou `contracts/`.
- Mudança em `contracts/` dispara as suítes de todos os consumidores.

---

## Appendix A: Code Examples & Tagging

**Tags do Playwright para execução seletiva:**

```typescript
import { test } from '@seontechnologies/playwright-utils/api-request/fixtures';
import { expect } from '@playwright/test';

test('@P0 @API @Security sign-up route does not exist', async ({ apiRequest }) => {
  const { status } = await apiRequest({
    method: 'POST',
    path: '/api/auth/sign-up/email',
    body: { email: 'someone@example.com', password: 'x'.repeat(16) },
  });

  expect(status).toBe(404);
});
```

**Markers do pytest com o mesmo esquema:**

```python
import pytest

@pytest.mark.p0
@pytest.mark.integration
def test_raw_store_second_write_keeps_bytes(raw_store, tmp_storage):
    key = raw_store.put_if_absent(b"original", source="ceap", ext="zip")
    raw_store.put_if_absent(b"original", source="ceap", ext="zip")
    assert tmp_storage.read_bytes(key) == b"original"
```

**Run specific tags:**

```bash
# Only P0 on the web
pnpm --filter @rapadura/web exec playwright test --grep @P0

# Only P0 in a Python service
uv run pytest -m p0

# Everything, as CI does
just test
```

---

## Appendix B: Knowledge Base References

- **Risk Governance**: `risk-governance.md` - Risk scoring methodology
- **Test Priorities Matrix**: `test-priorities-matrix.md` - P0-P3 criteria
- **Test Levels Framework**: `test-levels-framework.md` - E2E vs API vs Unit selection
- **Test Quality**: `test-quality.md` - Definition of Done (no hard waits, ≤1000 lines, <1.5 min)

---

**Generated by:** BMad TEA Agent
**Workflow:** `bmad-tea-test-design`
**Version:** 4.0 (BMad v6)
