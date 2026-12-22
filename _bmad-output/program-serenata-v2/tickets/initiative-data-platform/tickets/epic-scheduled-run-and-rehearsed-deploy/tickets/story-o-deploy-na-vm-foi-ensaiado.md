---
id: 4
type: story
title: "O deploy na VM foi ensaiado"
parent: epic-scheduled-run-and-rehearsed-deploy
covers: [E04-REQ-24, E04-REQ-25, E04-REQ-26, E04-REQ-27, E04-REQ-28, E04-REQ-29, E04-REQ-30]
okrs: []
invariants: [INV-6, INV-7, INV-9, INV-10, INV-12, INV-13]
context: [_bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, _bmad-output/test-artifacts/test-design/test-design-architecture.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, .github/workflows/release.yml]
after: [1, 2, 3]
refined: false
hitl: true
risk: high
---

# O deploy na VM foi ensaiado

## Description

O autor cria a VM do provedor de OQ-4 e roda o roteiro de ensaio, que implanta cada serviço sozinho, varre as portas, volta uma versão e restaura um dump. O ensaio termina quando os timers levam uma Coleta ao perfil sem passo manual.

## Requirements

- **E04-REQ-24 — Deploy por serviço:** QUANDO o autor roda `just deploy <service> <tag>`, o deploy deve trocar só o contêiner desse serviço na VM.
- **E04-REQ-25 — TLS:** QUANDO o deploy do web termina, o Caddy deve responder por HTTPS com certificado válido e o perfil da publicação corrente.
- **E04-REQ-26 — Varredura:** QUANDO o roteiro de ensaio roda, o `nmap` de um IP de fora deve encontrar abertas só as portas 80 e 443.
- **E04-REQ-27 — Volta de versão:** QUANDO o autor reimplanta o web com a tag anterior, o perfil deve voltar a responder com a publicação corrente.
- **E04-REQ-28 — Sem passo manual:** QUANDO a VM começa com buckets e banco vazios, os timers devem levar a Coleta até o perfil sem comando manual.
- **E04-REQ-29 — Segredos na VM:** O deploy deve ler credenciais só de arquivos da VM fora do repositório, com cada variável listada no `.env.example`.
- **E04-REQ-30 — Acesso ao ensaio:** Enquanto OQ-2 estiver aberta, o Caddy deve exigir a barreira de acesso decidida e enviar `X-Robots-Tag: noindex`.

## Invariants & Boundaries

- Binding invariants: INV-6 — perfil com nomes reais fechado até OQ-2, INV-7 — segredos só na VM, INV-9 — Caddy, nmap e compose abertos, INV-10 — deploy de um serviço sem tocar nos outros, INV-12 — dado de revisor só na VM e no dump cifrado, INV-13 — código em inglês
- Must not change: imagens, comandos e contratos dos épicos anteriores. O ensaio usa as tags que o `release.yml` publica.
- Must not change: lançamento público. Ele espera OQ-2 e OQ-3.

## Verification

O roteiro `infra/rehearsal/` grava um relatório datado em `docs/ops/rehearsal-<data>.md`, com uma linha por caso.

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| 28 · gate da Onda 0 | VM nova, buckets e banco vazios, timers ligados | Primeiro Indício no perfil em até duas horas, com `run_id` de cada job no journal e nenhum comando do autor | Relatório do ensaio, com os `run_id` |
| 24 · P2-002 | `just deploy intelligence <tag>` com o web aberto | Só o contêiner da inteligência muda de imagem. O `web` mantém o mesmo id de contêiner | Relatório, com `docker ps` antes e depois |
| 25 · P1-004 | Deploy do web e `curl` por HTTPS com a barreira | Certificado válido, 200 e `indicio-card` da publicação corrente | Relatório e o smoke `infra/rehearsal/smoke.sh` |
| 26 · P0-007 | `nmap -Pn -p-` de outro IP | Só 80 e 443 abertas | Relatório, com a saída do nmap |
| 27 · P2-003 | Web com tag nova, depois a anterior | Perfil responde nas duas, com o mesmo `current_publication_run` | Relatório e o smoke |
| P2-006 | Dump da VM restaurado num Postgres descartável | Mesmas decisões e mesma publicação | Relatório e `db-restore` da S3 |
| 29–30 · INV-7 | `gitleaks` no repositório, perfil sem a barreira | Nenhum segredo encontrado. Sem a barreira, 401 com `noindex` | CI de segurança e relatório |

Verify: Ler o relatório datado do roteiro de ensaio, com os sete resultados verdes, e abrir o perfil por HTTPS atrás da barreira de acesso.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-scheduled-run-and-rehearsed-deploy/epic-scheduled-run-and-rehearsed-deploy.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md, AD-5, AD-6, AD-8, AD-9 e OQ-4
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-22 e AD-23
- test-design — _bmad-output/test-artifacts/test-design/test-design-architecture.md, R-012, R-016 e R-017
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-007, P1-004, P2-002, P2-003 e P2-006
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates

## Notes

- Unknown: qual VM e qual provedor a OQ-4 escolhe, e qual barreira de acesso vale até OQ-2. A entrada fica bloqueada até o autor decidir.
- Assumption: o autor faz a parte humana: conta no provedor, VM, firewall com SSH só do seu IP, DNS, chave `age` e arquivo de ambiente na VM.
- Assumption: o domínio do ensaio é um subdomínio de `rapadura.org.br`, se já registrado, ou um nome do tipo `sslip.io` sem custo.
- Assumption: aqui o autor fixa os limites de login em produção, que o E03 deixou para o ensaio.
- Assumption: o relatório do ensaio não traz IP, segredo nem dado de revisor.
