---
title: 'O revisor decide e o perfil muda na hora'
type: feature
ticket: '1'
created: '2026-12-24'
status: built
baseline_revision: '578256e2cfa878f1bef465001e644f07145952ef'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
  - docs/testing.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E03-REQ-01, E03-REQ-02, E03-REQ-03, E03-REQ-04, E03-REQ-05, E03-REQ-06, E03-REQ-07, E03-REQ-08, E03-REQ-09, E03-REQ-10, E03-REQ-11, E03-REQ-12. INV-1, INV-2, INV-3, INV-4, INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13. OKR-1 a OKR-3 indiretos.

**Problem:** O web só tem o andaime de testes. Ninguém consegue revisar um Indício nem ver o perfil.

**Approach:** Criar o app React Router com Postgres, login de revisor com TOTP, gravação de decisões e perfil público. Os dados são sintéticos.

## Boundaries & Constraints

**Always:** INV-1, INV-2, INV-3, INV-4, INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13. AD-33 a AD-35, AD-37, AD-39 e AD-41 do desenho do E03.

**Never:** Ler ou gravar pacotes (S2 e S3). Mudar contratos. Recalcular o id do Indício. Busca, índice público e identidade visual (INIT-06).

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E03-REQ-01 | Cadastro HTTP | POST no caminho de cadastro e nos demais caminhos não usados | 404 | Nenhuma conta criada |
| E03-REQ-02 | Login incompleto | Só senha, inscrição pendente, TOTP errado, sessão vencida ou encerrada | Sem acesso a `/review` | 401 |
| E03-REQ-02 | Dispensa do TOTP | `trustDevice` ou `rememberMe` no corpo | 400 | Nenhum cookie |
| E03-REQ-03 | Excesso de login | Dois IPs, um acima do limite | 429 só no IP limitado | — |
| E03-REQ-04 | Decisão sem sessão | POST anônimo | 401 sem gravação | — |
| E03-REQ-05 | Duas decisões | Confirma e depois descarta | Duas linhas, a primeira intacta | `UPDATE` e `DELETE` recusados |
| E03-REQ-06 | Decisão inválida | Motivo em branco, id inexistente, versão trocada, outro `Origin` | 400, 404, 409, 403 | Histórico igual |
| E03-REQ-07, E03-REQ-08 | Efeito imediato | Confirma um, descarta outro, sem jobs | GET anônimo mostra os dois estados | — |
| E03-REQ-08 | Regra nova | Versão publicada maior que a decidida | "não verificado" | — |
| E03-REQ-09 | Deputado sem Indício | Perfil sem cartões | "nenhum Indício nas Regras atuais" | — |
| E03-REQ-11 | CSP | Sucesso, erro, redirecionamento e arquivo estático | CSP com nonce diferente a cada resposta | — |
| E03-REQ-12 | Sigilo | Marcadores no motivo e no revisor | Ausentes do HTML, dos dados de hidratação e dos logs | — |

</frozen-after-approval>

## Code Map

- `services/web/` -- só testes e configuração; o app nasce em `app/`, com `app/server/{db,auth}`.
- `services/web/tests/support/` -- reusar `merged-fixtures.ts`, `auth-fixture.ts`, `helpers/totp.ts` e a factory de revisor.
- `services/web/tests/{api,e2e}/*.spec.ts` -- ativar os testes de API marcados `fixme`; o E2E do pipeline fica para S4.
- `infra/compose.test.yaml` -- Postgres 19 na porta 5433; faltam os papéis `rapadura_web` e `rapadura_jobs`.
- `.github/workflows/web.yml` -- job `playwright` precisa do Postgres.
- `contracts/` -- não mudar.

## Tasks & Acceptance

**Execution:**
- [x] `services/web/drizzle/`, `app/server/db/` -- tabelas, papéis e gatilho -- AD-34, AD-39
- [x] `app/server/auth/`, `scripts/` -- login, caminhos permitidos, comandos `migrate`, `create-reviewer` e `reset-reviewer` -- AD-37
- [x] `app/server/http/`, `server/` -- CSP, cabeçalhos, IP do cliente -- AD-41
- [x] `app/routes/` -- perfil, revisão, login e recuperação -- E03-REQ-07 a E03-REQ-10
- [x] `tests/`, `infra/`, `.github/workflows/web.yml` -- banco e servidor por worker, casos da matriz -- P0-006, P0-010, P0-011, P1-005, P1-006, P1-009
- [x] `docs/`, `.env.example` -- variáveis e como rodar

**Acceptance Criteria:**
- E03-REQ-10: WHILE JavaScript is disabled, the web service shall show the review state on the profile.
- INV-7: The repository shall contain no credential other than throwaway local test values.

## Implementation Notes

- 2026-12-24: plano seguido sem parada para aprovação. O autor aprovou o desenho no mesmo dia, mandou começar e mantém a delegação de 2026-12-22. A aprovação final é o PR.
- `support/auth-fixture.ts` saiu: cada worker tem banco e servidor próprios, então a sessão em disco do playwright-utils não serve. `site-fixture.ts` faz o login.
- AD-41 previa `Referrer-Policy: no-referrer`. O navegador passa a mandar `Origin: null` nos nossos formulários, e a checagem de origem os recusa. Trocado por `same-origin`, com nota no desenho.
- `Dockerfile` do web não entra aqui; fica para quando houver carga (S3/S4) ou para o E04.

## Plan Change Log

## Review Triage Log

Revisão independente de segurança em 2026-12-24. Todos os achados foram corrigidos neste PR.

| Achado | Veredito | Rota | Evidência e correção |
|---|---|---|---|
| Biblioteca de login imprime erro com parâmetros | high | patch | `better-call` cai em `console.error`; `onAPIError.throw` leva o erro ao nosso log |
| Papel do site escolhe `seq` | high | patch | `OVERRIDING SYSTEM VALUE` funciona; gatilho passa a atribuir o valor |
| Troca de senha deixa outros links e logins pela metade valendo | medium | patch | `onPasswordReset` apaga as linhas de `verification` do revisor |
| Cookie sem `Secure` com `RAPADURA_ENV` ausente | high | patch | `Secure` e HSTS passam a seguir o `https` do endereço público |
| Testes da trava não provam a trava | medium | patch | O teste espera a trava aparecer em `pg_locks`; sem ela, falha |
| Espera pela trava sem limite | medium | patch | `lock_timeout` de 3 s e `statement_timeout` de 10 s |
| Código TOTP aceito mais de uma vez | medium | patch | Tabela `used_totp_codes`; o desenho não pedia, a RFC 6238 pede |
| Formulário recusado mostra JSON | medium | patch | Resposta em texto simples para formulário |
| Corpo que não é formulário gera 500 | medium | patch | `readForm` devolve formulário vazio e a validação responde 400 |
| Arquivos estáticos nunca ficam em cache | medium | patch | `no-store` só depois dos estáticos |
| Login falha atrás de TLS sem `RAPADURA_TRUSTED_PROXY` | low | patch | Falha fechada; documentado no README e no `.env.example` |
| E-mail de troca de senha limitado só por endereço | medium | patch | Janela de uma hora para esse caminho; limite por conta não existe |
| Papéis criam tabela temporária | low | patch | `REVOKE TEMPORARY` na migração |
| Teste de log quase não exercita o log | medium | patch | Novo teste derruba uma consulta dentro da biblioteca |

## Design Notes

- O app roda num servidor Express próprio, para que cabeçalhos e CSP cubram também erros e arquivos estáticos.
- O servidor calcula o IP do cliente e sobrescreve o cabeçalho interno que o limitador lê.
- Os testes sobem um servidor e um banco por worker.

## Verification

**Commands:**
- `just web::ci` -- expected: lint, tipos e testes verdes, cobertura ≥80%
- `just web::test-api` -- expected: casos da matriz verdes
- `just web::test-e2e` -- expected: revisão no navegador verde; pipeline completo segue `fixme` até S4
