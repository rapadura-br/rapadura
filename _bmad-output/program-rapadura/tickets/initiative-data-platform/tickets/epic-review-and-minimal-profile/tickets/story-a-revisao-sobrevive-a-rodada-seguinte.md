---
id: 4
type: story
title: "A revisão sobrevive à rodada seguinte"
parent: epic-review-and-minimal-profile
covers: [E03-REQ-27, E03-REQ-28, E03-REQ-29]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13]
context: [_bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-o-indicio-mantem-o-id-e-pede-nova-revisao.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto]
after: [3, "2.4"]
refined: true
hitl: false
risk: high
---

# A revisão sobrevive à rodada seguinte

## Description

O autor acompanha a fixture do E01 pela publicação integrada do E02 até o perfil de S3 e confere o retorno do lote de S2.

## Requirements

- **E03-REQ-27 — Retorno:** QUANDO chegar publicação baseada em snapshot antigo, o perfil deve respeitar a revisão local mais recente.
- **E03-REQ-28 — Nova revisão:** SE a decisão anterior for descarte, ENTÃO a revisão privada deve sinalizar a nova versão como pendente.
- **E03-REQ-29 — Integração:** QUANDO os jobs terminarem, o Playwright deve localizar o Indício esperado com suas evidências.

## Invariants & Boundaries

- Binding invariants: INV-1 — origem, INV-2 — rótulo, INV-3 — sem culpa, INV-4 — sobrenome, INV-6 — minimização, INV-7 — credenciais, INV-9 — código aberto, INV-10 — independência, INV-11 — contratos, INV-12 — base legal, INV-13 — inglês
- Must not change: Usar os comandos independentes. E04 assume timers, rede e ensaio de deploy.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| P0-012 · 29 | Fixture CEAP sintética → ingestão → inteligência → carga imediata, banco e armazenamento isolados | Playwright encontra o cartão esperado pelo id, rótulo e evidência, sem rede externa nem cópia manual | Um E2E com imagens do PR para mudanças em services ou contracts |
| P1-005, P1-010 · 27 | Salvar, ler, exportar, salvar outra decisão antes de recarregar a publicação da primeira | Estado imediato persiste após carga atrasada. Manifesto da inteligência identifica run e hash do snapshot consumido | API e integração |
| P1-001 · 27–28 | Mesmo id, versão igual, ausente ou inferior na decisão. Incluir descarte anterior e novo run de entrada ao mudar a Regra | Sinal falso para igual ou ausente, verdadeiro para inferior. Histórico preservado. Novo julgamento local prevalece mesmo com sinal atrasado | dbt, Postgres e HTTP |
| D2 · 27 | Injetar snapshot duplicado ou futuro no consumidor do E02 | Rodada falha com 1 sem substituir publicação ou alterar perfil | Integração negativa após acordo com E02 |
| Invariantes transversais | Build isolado e diff | Código em inglês, dependências abertas, contratos versionados, dados sintéticos, sem credenciais ou imports entre serviços | CI e revisão |

Verify: Executar `just web::test-e2e` com a fixture local e comparar HTML, histórico e manifestos antes e depois dos jobs. Rodar `just contracts::ci`, `just ingestion::ci`, `just intelligence::ci` e `just web::ci`.

## References

- parent — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, Requirements e Notes
- architecture — _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-18 a AD-24
- ticket — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Notes
- ticket — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-o-indicio-mantem-o-id-e-pede-nova-revisao.md, Requirements e Notes
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-012, P1-001, P1-005, P1-010
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest

## Notes

- Ativar o cenário Playwright de perfil hoje marcado como `fixme`. Usar `indicio-card`, `indicio-review-label` e `indicio-evidence-list` do handoff. Executar no CI além da suíte unitária atual.

- Resolved (2026-12-22, Winston, com a delegação do autor): Validar a reapresentação de descartes antigos em D3 e o acordo de versão do E02 S3. Ver as decisões D1 a D4 no épico.
- Parcial (2026-12-29): o E03-REQ-29 está coberto por `services/web/tests/e2e/profile.spec.ts`, que roda o `just run-pipeline` sobre `fixtures/ceap`. Os casos dos requisitos 27 e 28 e o caso D2 continuam nesta história.
- Divergência (2026-12-29): o E2E roda os jobs a partir do código, e não com as imagens do PR, porque os Dockerfiles que faltam são do E04. O id do cenário mudou de `camara:204554` para `camara:001`, um cadastro sintético: um Indício de teste não deve apontar para um cadastro que pode ser de um parlamentar real.
- Assumption: risco alto. Uma versão nova pode herdar confirmação indevida. Repetir o ciclo com três versões e outro id de controle.
