---
title: 'A Câmara e as dependências são vigiadas toda noite'
type: feature
ticket: '1'
created: '2026-12-22'
status: built
baseline_revision: '3b74d17de9aa39547ed48eb5911af90c788473ad'
route: full
route_source: auto
risk: medium
review: thorough
review_source: pinned
lenses_ran: [blind-hunter, edge-case-hunter, verification-gap, intent-alignment]
review_loop_iteration: 0
followup_review_recommended: true
context:
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - fixtures/ceap/README.md
  - .github/workflows/security.yml
  - services/ingestion/Dockerfile
  - docs/ci.md
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Traces:** E04-REQ-01, E04-REQ-02, E04-REQ-03, E04-REQ-04, E04-REQ-05, E04-REQ-06, E04-REQ-07, INV-6, INV-7, INV-9, INV-13

**Problem:** Nada vigia a Câmara fora dos testes de PR, que nunca tocam o site real (R-021), e as dependências só são atualizadas à mão (R-014).

**Approach:** Um workflow `canary.yml` noturno constrói a imagem da ingestão, roda-a contra o site real com armazenamento `file://` temporário e chama `scripts/ci/canary_alert.py`, que abre, comenta ou fecha a issue `canary` com o `GITHUB_TOKEN`. Um `renovate.json` cobre lockfiles, imagens e actions; os PRs dele passam pelo job `osv` que já existe.

## Boundaries & Constraints

**Always:** INV-6 — o texto da issue leva só evento, ano, coluna, linha numérica e link da execução; nunca a mensagem `error` nem valores da fonte. INV-7 — só o `GITHUB_TOKEN`, com `issues: write` apenas no job do canário. INV-9 — Renovate (app gratuito, código aberto) e ferramentas abertas. INV-13 — código, comentários e commits em inglês. Actions fixadas por SHA e `persist-credentials: false`, como em `security.yml`.

**Never:** mudar a ingestão (validação, `schema_mismatch`, `download_failed`, nenhum modo novo); mudar o job `osv` ou o `scripts/ci/osv_gate.py`; instalar o app do Renovate (passo do autor); rede real nos testes; dependência fora da stdlib nos scripts de `scripts/ci/` (rodam com `python3` do runner, 3.12). Agendamento local, compose e timers ficam para a S2 (4.2); backup para a S3 (4.3).

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E04-REQ-01 | Canário verde | Site real, `file://` em `$RUNNER_TEMP`, contêiner `--read-only` | Saída 0, log `run_finished`, nada gravado fora da pasta temporária | Saída diferente de 0 marca o job como falho depois do alerta |
| E04-REQ-02 | Primeira falha | Saída 1, nenhuma issue `canary` aberta | Uma issue `canary` nova | Erro da API: script sai com 1 e o job falha |
| E04-REQ-02 | Falha com issue aberta | Saída 1, uma issue `canary` aberta | Um comentário novo nela, nenhuma issue nova | PRs com o rótulo são ignorados |
| E04-REQ-03 | Volta ao verde | Saída 0, issue aberta | Comentário com o link e issue fechada | Sem issue aberta: nenhuma chamada de escrita |
| E04-REQ-04, INV-6 | Log com dado da fonte | `schema_mismatch` com `error` e campo extra com texto da fonte | Corpo só com evento, ano, coluna, linha e link | Coluna fora de `[A-Za-z0-9_]{1,64}` vira "(not shown)"; sem evento conhecido vira `unknown` |
| E04-REQ-02 | Drill P1-008 | `workflow_dispatch` com `drill: extra-column` | Servidor local serve a fixture com coluna a mais; saída 1, `schema_mismatch`, issue aberta | Servidor só em `127.0.0.1` |
| E04-REQ-06 | Arquivos do release | `renovate.json` | `CHANGELOG.md`, `version.txt` e `.release-please-manifest.json` em `ignorePaths` | Validador falha o CI |

</intent-contract>

## Code Map

- `services/ingestion/src/rapadura_ingestion/__main__.py` -- saída 0/1; eventos `run_finished`, `schema_mismatch` (year, column, line, error), `download_failed` (year, status, error), `run_failed`. Só leitura.
- `services/ingestion/src/rapadura_ingestion/settings.py` -- `RAPADURA_STORAGE_URI`, `RAPADURA_CEAP_BASE_URL`, `RAPADURA_CEAP_YEARS` (padrão 4). Só leitura.
- `services/ingestion/src/rapadura_ingestion/job.py` -- busca primeiro o ano do relógio, depois os anteriores; `Ano-<ano>.csv.zip`. Só leitura.
- `services/ingestion/Dockerfile` -- imagem construída da raiz; usuário 10001. Só leitura.
- `fixtures/ceap/Ano-2023..2026.csv` -- base do drill de coluna a mais.
- `.github/workflows/security.yml` -- job `osv` (intocado); job `tooling` roda `scripts/ci/tests` com `pipx` e `python3`.
- `scripts/ci/osv_gate.py`, `scripts/ci/tests/test_osv_gate.py` -- estilo dos scripts e testes (import por `sys.path`, `main(argv) -> int`).
- `justfile` -- `test-tooling` roda `scripts/ci/tests` com pytest no 3.15.
- `docs/ci.md` -- tabela de workflows, supply chain, "Configuração do repositório" e "Ainda falta".

## Tasks & Acceptance

**Execution:**
- [x] `scripts/ci/canary_alert.py` -- lê o log JSON e a saída da ingestão, monta o corpo permitido e fala com a API REST do GitHub (urllib, `GITHUB_API_URL`) -- lógica testável fora do workflow
- [x] `scripts/ci/canary_fixture.py` -- grava `Ano-<ano>.csv.zip` com uma coluna a mais para o ano do relógio e os quatro anteriores, a partir de `fixtures/ceap` -- drill P1-008 sem rede externa
- [x] `scripts/ci/tests/test_canary_alert.py` -- testes contra uma API falsa em `127.0.0.1` (thread com `http.server`), incluindo os três nomes da história -- prova E04-REQ-02 a 04
- [x] `scripts/ci/tests/test_canary_fixture.py` -- o zip gerado tem a coluna extra e o BOM -- prova do drill
- [x] `.github/workflows/canary.yml` -- cron noturno e `workflow_dispatch` (`drill`: `none`/`extra-column`, `base_url` opcional); build da imagem, `docker run --read-only` com `file://` em `$RUNNER_TEMP`, alerta e falha final -- E04-REQ-01 a 03
- [x] `renovate.json` -- `config:recommended`, digests das actions, uv, pnpm, Dockerfile, compose, imagens em `docker run` dos workflows, `ignorePaths` com os três arquivos do release -- E04-REQ-05 e 06
- [x] `scripts/ci/tests/test_renovate_config.py` -- `test_release_files_ignored` e managers cobertos -- E04-REQ-05 e 06
- [x] `scripts/ci/tests/test_canary_workflow.py` -- confere no texto do `canary.yml` o cron, o `--read-only`, o `file://` sob `$RUNNER_TEMP`, `issues: write` só no job e nenhum `secrets.` -- cobre a linha E04-REQ-01 da matriz (stdlib, sem YAML)
- [x] `.github/workflows/security.yml` -- novo job `renovate-config` com `renovate-config-validator` em imagem fixada; `osv` intocado -- E04-REQ-05
- [x] `docs/ci.md` -- canário, Renovate, passos do autor -- documentação

**Acceptance Criteria:**
- E04-REQ-01: WHEN o cron noturno dispara, the `canary.yml` shall rodar a imagem da ingestão contra `https://www.camara.leg.br/cotas` com `RAPADURA_STORAGE_URI` `file://` sob `$RUNNER_TEMP`.
- E04-REQ-02: IF a ingestão sair com 1, THEN the workflow shall abrir a issue `canary` ou comentar na aberta, e terminar em falha.
- E04-REQ-03: WHEN a ingestão sair com 0 e houver issue `canary` aberta, the workflow shall fechá-la com o link da execução.
- E04-REQ-05: The `renovate.json` shall passar no `renovate-config-validator --strict` no CI.
- E04-REQ-07: WHEN um PR do Renovate abre, the job `osv` de `security.yml` shall rodar nele sem filtro de caminho.

## Implementation Notes

- `canary.yml`: cron `41 5 * * *` (depois do noturno do `security.yml`), `permissions: {}` no topo e `contents: read` + `issues: write` só no job `canary`. A imagem é construída com `docker build` simples, sem cache do buildx, para não precisar de outra action. O contêiner roda com `--read-only --tmpfs /tmp --network host --user "$(id -u):$(id -g)"`: o `--user` troca o 10001 da imagem pelo usuário do runner só para ele poder escrever na pasta montada de `$RUNNER_TEMP`; a imagem não muda. `--network host` deixa o contêiner alcançar o servidor do drill em `127.0.0.1:8765` no runner Linux.
- O alerta só roda quando o passo da ingestão terminou (o passo usa `set +e` e grava `exit-code`). Se o `docker build` falhar, o job fica vermelho sem issue: vale o e-mail padrão do GitHub. Fica registrado como limite conhecido.
- `canary_alert.py`: o corpo segue o golden das Design Notes; coluna `null` vira `(none)`, coluna fora do padrão vira `(not shown)`, ano e linha só entram se forem inteiros (booleano não conta). Na volta ao verde, comenta "passed again" com o link e fecha com `state_reason: completed`. Erro HTTP, falha de rede ou variável de ambiente faltando saem com 1.
- `canary_fixture.py`: reescreve a fixture com `csv` (`QUOTE_ALL`, `;`, LF), acrescenta `extraColumn` no cabeçalho e `""` em cada linha; as linhas originais ficam byte a byte iguais. Ano sem fixture própria (por exemplo 2022) usa a mais nova.
- `renovate.json`: `enabledManagers` = `pep621` (lê o `uv.lock`), `npm` (pnpm), `dockerfile`, `docker-compose`, `github-actions` e `custom.regex` para imagens de `docker run` nos workflows (pega gitleaks, osv-scanner, buf e o próprio renovate; não pega `ghcr.io/rapadura-br/...`, que vem de expressão). Além dos três arquivos do release, `ignorePaths` inclui `**/node_modules/**` e o conteúdo vendorizado (`.agents/`, `.claude/skills/`, `_bmad/`). Como `ignorePaths` substitui o do preset, as pastas de teste deixaram de ser ignoradas, o que é o desejado aqui.
- Job `renovate-config` em `security.yml`: `ghcr.io/renovatebot/renovate:45.49.1` fixada por digest do índice (`sha256:b7a5489e…`), repositório montado só leitura. Divergência do plano: o validador roda com `--strict` **sem** o nome do arquivo. Com `renovate.json` como argumento, ele valida o arquivo como configuração global; sem argumento, acha o `renovate.json` e o valida como configuração de repositório, que é o caso real. Um `test -f renovate.json` antes impede que a ausência do arquivo passe em silêncio. Conferido: config inválida sai com 1, a nossa sai com 0. O job `osv` e o `osv_gate.py` não mudaram.
- Teste extra além do plano: `test_canary_workflow.py::test_osv_runs_on_every_pull_request_without_path_filter` prova o E04-REQ-07 no texto do `security.yml`.
- `timeout-minutes: 45` no job do canário: a execução real local (Docker Desktop) levou cerca de 9 minutos; o runner deve ser mais rápido, mas a folga evita falso alarme.
- Verificação local: 43 testes passam no 3.12 e no 3.15; `actionlint` e `zizmor --offline` limpos nos dois workflows. Drill local com a imagem construída: saída 1, `schema_mismatch` com `year` 2026, `column` `extraColumn` e `line` nulo, e o corpo gerado a partir desse log bate com o golden. No macOS o `--network host` do Docker Desktop não alcança o `127.0.0.1` do Mac, então o drill local usou `host.docker.internal`; no runner Linux vale o `127.0.0.1` do workflow. Execução real contra `https://www.camara.leg.br/cotas` com a mesma linha de `docker run` (`--read-only`, `--tmpfs /tmp`, `--user`, `file://` montado): saída 0, `run_finished`, `package_written`, e só a pasta montada recebeu arquivos. `renovate-config-validator --strict` passou (npx 45.49.1 e a imagem do CI). `just lint` verde (depois de `pnpm install` no worktree).
- Correções da revisão: o alerta e o passo final rodam com `if: ${{ !cancelled() }}` e `${EXIT_CODE:-1}`, então falha no build ou no preparo do drill também abre a issue (evento `unknown`), o que resolve o limite registrado acima; a ingestão roda com `timeout 40m` (travada sai com 124 e é alertada); `renovate.json` ganhou `minimumReleaseAge: 3 days` e `packageRules` com `semanticCommitType: fix` para dependências de runtime (`pep621`, `project.dependencies`) e imagens base (`dockerfile`), para o release-please publicar essas atualizações; `docs/ci.md` diz "≠ 0" e inclui `security / renovate-config` na branch protection. Novo teste roda o bloco `run:` da ingestão com `docker` e `timeout` falsos e prova que o código de saída (0 e 1) chega ao `GITHUB_OUTPUT`. Sob `pipefail` (shell padrão do Actions) `$?` também daria o código do `docker`; o teste guarda o repasse como um todo.
- Fica com o autor: instalar o app do Renovate, disparar o `canary` com `drill: extra-column` e depois sem drill no GitHub, e conferir o `osv` no primeiro PR do Renovate.

## Plan Change Log

## Review Triage Log

### 2026-12-22 — Review pass
- verdicts: 31 findings — high 0, medium 5, low 14, false 12, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent-alignment) R-021 só verificado no texto do workflow — a própria história põe essa verificação em `workflow_dispatch` manual; fica como passo do autor.
  - `[false]` `[reject]` (intent-alignment) drill em vez de input de URL — os dois existem (`drill` e `base_url`); o servidor local precisa nascer dentro do runner.
  - `[false]` `[reject]` (intent-alignment) linhas 02 a 04 batem com os testes nomeados — sem defeito.
  - `[false]` `[reject]` (intent-alignment) prova do Renovate e do `osv` adiada — as Notes da história fazem disso passo do autor.
  - `[false]` `[reject]` (intent-alignment) imagem do checkout e não a publicada — o `release.yml` não tem tag estável; o Dockerfile é o mesmo, sem modo novo.
  - `[false]` `[reject]` (intent-alignment) saída ≠ 0 tratada como falha e fechamento com comentário — superconjunto coerente de REQ-02 e REQ-03.
  - `[medium]` `[patch]` (verification-gap) passagem do código de saída (`PIPESTATUS`, `GITHUB_OUTPUT`) sem teste — novo `test_ingestion_exit_code_reaches_the_output` roda o bloco `run:` com `docker` falso para 0 e 1.
  - `[low]` `[reject]` (verification-gap) drill gera 5 anos e a ingestão pede 4 — só quebraria com `ceap_years` > 5, que ninguém configura; acoplar os dois números adiciona complexidade.
  - `[medium]` `[patch]` (verification-gap) alerta não roda quando um passo anterior falha — mesma causa de blind-hunter 2 e edge-case 1; corrigido com `if: ${{ !cancelled() }}` e `${EXIT_CODE:-1}`.
  - `[false]` `[reject]` (blind-hunter) disparo manual com `base_url` mexe na issue real — é o comportamento que a Verificação da história pede (drill abre, URL real fecha); só quem tem escrita dispara.
  - `[medium]` `[patch]` (blind-hunter) falha antes da ingestão não abre issue — ver a linha agrupada acima.
  - `[low]` `[patch]` (blind-hunter) tabela do `docs/ci.md` dizia "1" — agora "≠ 0" e explica `unknown` e 124.
  - `[low]` `[patch]` (blind-hunter) `security / renovate-config` fora da branch protection — adicionado à lista.
  - `[low]` `[reject]` (blind-hunter) sem gerenciadores `nvm` e `pyenv` — o E04-REQ-05 lista lockfiles, imagens e actions; o docs diz exatamente o que cobre.
  - `[low]` `[reject]` (blind-hunter) sem `packageRules` para Python 3.14, Node 26 e Postgres 19 — PRs de major são revisados e fechar um ignora a versão; regras por caminho somam complexidade.
  - `[medium]` `[patch]` (blind-hunter) `chore(deps)` não gera release — `packageRules` com `semanticCommitType: fix` para `pep621` `project.dependencies` e `dockerfile`, com teste.
  - `[low]` `[patch]` (blind-hunter) sem `minimumReleaseAge` — `"3 days"` adicionado, com teste.
  - `[low]` `[reject]` (blind-hunter) `ignorePaths` substitui os padrões do preset — nenhum manifesto versionado em `tests/`, `fixtures/`, `vendor/` ou `examples/` (conferido com `git ls-files`).
  - `[low]` `[reject]` (blind-hunter) imagens sem digest e regex exige `/` — a política de SHA vale para actions; todas as imagens de `docker run` atuais têm `/`.
  - `[low]` `[patch]` (blind-hunter) teste fixava `Ano-2026.csv` como fixture mais nova — compara com `max(FIXTURES.glob(...))`.
  - `[false]` `[reject]` (blind-hunter) comentário repetido toda noite — o E04-REQ-02 pede comentar na issue aberta a cada falha.
  - `[low]` `[reject]` (blind-hunter) mensagem do erro da API descartada — o status HTTP já aparece no log; carregar o corpo exige mais encanamento.
  - `[low]` `[reject]` (blind-hunter) imagem do Renovate baixada em todo push — minutos de Actions de repositório público não custam; um workflow com filtro de caminho complicaria a branch protection.
  - `[medium]` `[patch]` (edge-case) build quebrado pula o alerta — ver a linha agrupada acima.
  - `[low]` `[patch]` (edge-case) ingestão travada estoura o timeout do job antes do alerta — `timeout 40m docker run` faz a trava virar saída 124 alertada.
  - `[false]` `[reject]` (edge-case) `base_url` alternativa fecha a issue real — igual à linha do blind-hunter; comportamento pedido pela história.
  - `[low]` `[reject]` (edge-case) 2xx com corpo que não é JSON — a API do GitHub sempre devolve JSON; o script sai com 1 de qualquer jeito, só com traceback.
  - `[false]` `[reject]` (edge-case) item da lista sem `number` — a API de issues sempre traz `number`.
  - `[false]` `[reject]` (edge-case) `--log` como diretório — o caminho é fixo no workflow (`$RUNNER_TEMP/canary.log`).
  - `[false]` `[reject]` (edge-case) `fixtures/ceap` vazio — as quatro fixtures estão versionadas e o drill só roda no repositório.
  - `[low]` `[reject]` (edge-case) `ignorePaths` substitui o padrão — mesma refutação da linha do blind-hunter.


## Design Notes

- Imagem construída do checkout (`main` no cron): o `release.yml` publica só por versão e git-sha, sem tag estável; o código é o mesmo da produção.
- Corpo da issue (golden):
  ```
  The nightly canary of the CEAP ingestion failed.

  - event: `schema_mismatch`
  - year: 2026
  - column: `extraColumn`
  - line: (none)
  - run: https://github.com/<repo>/actions/runs/<id>
  ```
  O link vem de `GITHUB_SERVER_URL`, `GITHUB_REPOSITORY` e `GITHUB_RUN_ID`, nunca do log. Evento fica numa lista fechada.
- Rótulo `canary` garantido com `POST /labels` (422 = já existe). Issue aberta = a mais antiga aberta com o rótulo que não é PR.
- Inputs do `workflow_dispatch` entram só por `env:`, nunca interpolados no `run:` (zizmor).
- Instalar o app do Renovate é passo do autor: o build para no `renovate.json` pronto (história, Notes).

## Verification

**Commands:**
- `just test-tooling` -- expected: todos os testes de `scripts/ci/tests` passam
- `uv run --no-project --python 3.12 --with pytest==9.2.0 pytest -q scripts/ci/tests` -- expected: passa no Python do runner
- `actionlint .github/workflows/canary.yml .github/workflows/security.yml` -- expected: sem achados
- `npx --yes --package renovate@45.49.1 renovate-config-validator --strict renovate.json` -- expected: config válida
- `just lint` -- expected: verde
- Drill local: construir a imagem, servir `canary_fixture.py` e rodar o contêiner com `--network host` -- expected: saída 1 e `schema_mismatch`

**Manual checks (if no CLI):**
- Autor: disparar `canary.yml` com `drill: extra-column` e ver a issue; depois sem drill e ver a issue fechada; instalar o app do Renovate e ver o painel, o primeiro PR e o `osv` nele.

## Auto Run Result

Status: built

- **Resumo:** `canary.yml` noturno roda a imagem da ingestão contra a Câmara com `file://` temporário e `--read-only`; `canary_alert.py` abre, comenta ou fecha a issue `canary` só com o `GITHUB_TOKEN` e um corpo restrito a evento, ano, coluna, linha e link (INV-6). `renovate.json` cobre uv, pnpm, Dockerfile, compose, actions e imagens de `docker run`, ignora os arquivos do release e passa pelo `osv` existente; `security.yml` ganhou o job `renovate-config`.
- **Arquivos:** `.github/workflows/canary.yml` (novo, canário); `.github/workflows/security.yml` (job `renovate-config`); `renovate.json` (novo); `scripts/ci/canary_alert.py` (novo, alerta); `scripts/ci/canary_fixture.py` (novo, drill P1-008); `scripts/ci/tests/test_canary_alert.py`, `test_canary_fixture.py`, `test_canary_workflow.py`, `test_renovate_config.py` (novos); `docs/ci.md` (canário, Renovate, passos do autor).
- **Revisão:** 31 achados; 9 linhas viraram patch (5 médias em 3 entradas, 4 baixas), 0 adiados, 22 rejeitados com o motivo no Review Triage Log.
- **Recomendação de nova revisão:** `true` — três entradas médias corrigidas; o risco não verificado é o comportamento real no GitHub do `if: ${{ !cancelled() }}` com `timeout 40m` e das `packageRules` de `semanticCommitType` no Renovate de verdade. Patches por veredito: médio 3 entradas, baixo 4.
- **Verificação:** `just test-tooling` (3.15) e pytest no 3.12: 47 passaram; `actionlint` limpo; `zizmor --offline` limpo (implementador); `renovate-config-validator --strict` na imagem do CI: válido; `just lint`: verde. Drill local (fixture com coluna a mais): saída 1, `schema_mismatch` 2026 `extraColumn`. Rodada real contra a Câmara: saída 0, `run_finished`, arquivos só na pasta montada.
- **Riscos residuais:** o drill com `127.0.0.1` e `--network host` só se confirma num runner Linux; o regex do gerenciador custom só foi testado com o equivalente em Python; instalar o app do Renovate, disparar o canário com e sem drill e ver o `osv` no primeiro PR do Renovate são passos do autor.

## Prova no GitHub (2026-12-23)

Rodadas manuais do `canary.yml` na `main`, depois do merge do #29:

| Rodada | Entrada | Resultado | Esperado? |
|---|---|---|---|
| [51231802036](https://github.com/rapadura-br/rapadura/actions/runs/51231802036) | `drill: extra-column` | Saída 1, `schema_mismatch` 2026 `extraColumn`; abriu a issue #31 | Sim |
| [51231954600](https://github.com/rapadura-br/rapadura/actions/runs/51231954600) | sem drill | Saída 1, `download_failed` 2026: `Connection timed out` após ~7 min; comentou na #31 | Não: falha passageira de rede |
| [51234267584](https://github.com/rapadura-br/rapadura/actions/runs/51234267584) | sem drill | Saída 0: 4 anos baixados, 886.661 despesas no pacote; fechou a #31 com o link | Sim |

- O drill com `127.0.0.1` e `--network host` se confirmou no runner Linux, e o `if: ${{ !cancelled() }}` abriu, comentou e fechou a issue como previsto. Esses riscos residuais saem da lista.
- A Câmara aceita conexão dos runners do GitHub; o timeout da segunda rodada não se repetiu 15 minutos depois. Daqui, o mesmo arquivo respondia 200 em 0,3 s.
- Ainda pendentes: instalar o app do Renovate, ver o primeiro PR dele com o `osv` e pôr `security / renovate-config` na proteção da `main`.
- Aberto: a ingestão não tenta de novo (`fetch_url` faz uma tentativa só, timeout de 300 s). Um timeout isolado abre a issue na primeira noite. Se isso virar alarme falso, a proposta é repetir a conexão com espera crescente antes de desistir, na ingestão (vale para a produção também), e não no canário. Fica para decidir com o autor.
