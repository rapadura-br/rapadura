---
id: 2
type: story
title: "Os jobs rodam sozinhos, uma rodada por vez"
parent: epic-scheduled-run-and-rehearsed-deploy
covers: [E04-REQ-08, E04-REQ-09, E04-REQ-10, E04-REQ-11, E04-REQ-12, E04-REQ-13, E04-REQ-14, E04-REQ-15, E04-REQ-16, E04-REQ-17, E04-REQ-18, E04-REQ-19]
okrs: []
invariants: [INV-7, INV-9, INV-10, INV-13]
context: [_bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, infra/compose.test.yaml, justfile, docs/testing.md]
after: ["3.4"]
refined: false
hitl: false
risk: high
---

# Os jobs rodam sozinhos, uma rodada por vez

## Description

O compose único sobe os três serviços, `just run-pipeline` roda o caminho local e os timers do systemd disparam cada job sem rodadas sobrepostas. O CI barra rede pública errada e roda o caminho dourado toda noite.

## Requirements

- **E04-REQ-08 — Stack única:** O `infra/compose.yaml` deve declarar `ingestion`, `intelligence`, `web-load`, `web-export`, `web`, `postgres` e `caddy`, com `compose.dev.yaml` e `compose.prod.yaml`.
- **E04-REQ-09 — Pipeline local:** QUANDO o autor roda `just run-pipeline`, o comando deve rodar ingestão, inteligência, `web-load` e `web-export`, nessa ordem.
- **E04-REQ-10 — Parada no erro:** SE um passo de `just run-pipeline` sair com 1, ENTÃO o comando deve pular os passos seguintes e sair com 1.
- **E04-REQ-11 — Timers:** O `infra/systemd/` deve trazer um timer por job: ingestão diária, inteligência de hora em hora, `web-load` e `web-export` a cada 15 minutos.
- **E04-REQ-12 — Uma rodada por job:** SE o timer disparar com a rodada anterior do mesmo job ativa, ENTÃO o systemd não deve iniciar segunda rodada.
- **E04-REQ-13 — Volta da VM:** QUANDO a VM liga depois de perder disparos, cada timer deve iniciar no máximo uma rodada atrasada.
- **E04-REQ-14 — Um job pesado por vez:** SE ingestão ou inteligência estiver rodando, ENTÃO a outra deve esperar a trava comum antes de começar.
- **E04-REQ-15 — Rede pública:** O `compose.prod.yaml` deve publicar só 80 e 443 no `caddy`, e só `web` deve compartilhar rede com ele.
- **E04-REQ-16 — Rede no CI:** SE o compose de produção resolvido publicar outra porta ou ligar outro serviço à rede pública, ENTÃO `infra.yml` deve falhar.
- **E04-REQ-17 — Imagem sozinha:** O CI deve subir cada imagem sozinha e rodar seu comando de ajuda ou de nada a fazer com saída 0.
- **E04-REQ-18 — Caminho dourado noturno:** Toda noite, o CI deve rodar em `main` o E2E do caminho dourado e gravar a duração da rodada.
- **E04-REQ-19 — Rodada longa:** SE a rodada do E2E noturno passar de 30 minutos, ENTÃO o CI deve emitir um aviso sem falhar o job.

## Invariants & Boundaries

- Binding invariants: INV-7 — credenciais só em arquivo de ambiente fora do git, INV-9 — systemd, compose e `flock` abertos, INV-10 — cada job e cada imagem sozinhos, INV-13 — código em inglês
- Must not change: os comandos e códigos de saída dos jobs do E01, E02 e E03. Este trabalho só os chama.
- Must not change: o protocolo de pacote. A garantia de uma rodada por vez fica no agendamento, não no `_LATEST` (restrição do E01).

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| 08 | `docker compose -f infra/compose.yaml -f infra/compose.dev.yaml config` | Os sete serviços resolvidos, sem erro | `infra/tests/test_compose.py::test_dev_stack_declares_all_services` |
| 09 · P0-012 | `just run-pipeline` com a fixture e armazenamento e banco isolados | Indício da fixture no perfil local | `just run-pipeline` e o Playwright do E03 S4 contra a stack local |
| 10 | Passo da inteligência forçado a sair com 1 | `web-load` não roda, comando sai com 1 | `infra/tests/test_run_pipeline.py::test_stops_at_first_failure` |
| 11 | Unidades e timers em `infra/systemd/` | `systemd-analyze verify` sem erro, `OnCalendar` diário, horário e de 15 minutos | `infra/tests/test_systemd_units.py::test_timer_calendars` |
| 12 · AD-31 | Num contêiner com systemd, disparar a unidade da ingestão duas vezes com um job lento de teste | Um só `run_id` no journal e um só `_LATEST` gravado | `infra/tests/test_systemd_units.py::test_second_trigger_does_not_overlap` |
| 13 | Timer com `Persistent=true` e três disparos perdidos | Uma só rodada atrasada | `infra/tests/test_systemd_units.py::test_missed_runs_fire_once` |
| 14 | Ingestão lenta ativa, timer da inteligência dispara | Inteligência começa só depois do fim da ingestão | `infra/tests/test_systemd_units.py::test_heavy_jobs_share_one_lock` |
| 15–16 · P0-007 | Compose de produção resolvido e um compose de teste que publica 5432 | O resolvido passa. O de teste faz o CI falhar | `infra/tests/test_compose.py::test_only_caddy_publishes_ports` e `::test_published_postgres_port_fails` |
| 17 · P2-002 | Cada imagem com `docker run --rm`, sem rede para os outros | Saída 0 em cada uma | `infra/tests/test_images.py::test_each_image_runs_alone` |
| 18–19 · P3-001 | Workflow noturno em `main` | Duração no resumo do job e aviso acima de 30 minutos | `scripts/ci/tests/test_run_duration.py::test_warns_over_thirty_minutes` |

Verify: Rodar `just run-pipeline` com a fixture e ver o Indício no perfil local. Disparar a mesma unidade duas vezes num contêiner com systemd e ver um só `run_id`. Rodar `just infra::ci`.

## References

- parent — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-scheduled-run-and-rehearsed-deploy/epic-scheduled-run-and-rehearsed-deploy.md, Requirements e Notes
- architecture — _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-18, AD-23 e AD-24
- epic — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md, Notes (AD-31)
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-007, P0-012, P2-002 e P3-001
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates

## Notes

- Parcial (2026-12-29): o E04-REQ-09 e o E04-REQ-10 foram adiantados no `justfile` da raiz, que roda os jobs direto do código, sem compose. O teste está em `scripts/ci/tests/test_run_pipeline.py`, porque `infra/tests/` ainda não existe. O compose único (E04-REQ-08) e o resto desta história continuam abertos.
- Assumption: os testes de systemd rodam num contêiner com systemd como PID 1 no CI. Se o runner não permitir, o caso 12 passa a rodar só na S4, na VM.
- Assumption: `web-load` e `web-export` são os comandos que o E03 S2 e o E03 S3 entregam. Os nomes finais vêm de lá.
- Assumption: a trava comum de E04-REQ-14 depende de OQ-4. Com VM de memória folgada, ela pode sair, e o requisito volta para o épico.
- Assumption: `test_second_trigger_does_not_overlap` usa uma imagem de teste lenta, não a ingestão real, para não depender da rede.
