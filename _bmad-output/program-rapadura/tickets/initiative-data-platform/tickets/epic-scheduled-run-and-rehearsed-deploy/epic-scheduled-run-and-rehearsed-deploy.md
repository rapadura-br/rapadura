---
type: epic
title: "Roda sozinho e o deploy foi ensaiado"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-6, INV-7, INV-9, INV-10, INV-12, INV-13]
sources:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md
  - _bmad-output/program-rapadura/program-rapadura.md
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/tickets/story-a-coleta-resiste-a-falha-repeticao-e-mudanca-de-formato-plan.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
  - fixtures/ceap/README.md
companions:
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
after: [epic-ceap-collection-package, epic-ceap-indicio-publication, epic-review-and-minimal-profile]
refined: false
risk: high
---

# Roda sozinho e o deploy foi ensaiado

## Description

Os jobs rodam agendados, uma rodada por vez. O CI vigia a Câmara e as dependências toda noite. O banco do web tem backup que volta. O deploy no provedor escolhido (OQ-4) é ensaiado com os trilhos de segurança ligados. Fecha o gate da Onda 0.

## Outcome

Uma Coleta nova vira Indício no perfil sem passo manual, local e no ambiente de produção ensaiado.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | S1 a S4 (indireto) |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | S1 a S4 (indireto) |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | S1 a S4 (indireto) |

## Invariants

- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício nem identificação pública do mandato (nome parlamentar, partido e UF), ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-7 — Sem credenciais:** O repositório público não deve conter credenciais.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-12 — Dentro da LGPD:** O programa deve tratar dado pessoal só com base legal prevista na LGPD.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Requirements

Proposta de 22/12/2026. As perguntas abertas em Notes condicionam o aceite.

### Vigia noturna (R-021, R-014, AD-12)

- **E04-REQ-01 — Canário:** Toda noite, o CI deve rodar a imagem da ingestão contra o site real da Câmara, num armazenamento descartável (R-021).
- **E04-REQ-02 — Alerta:** SE o canário sair com 1, ENTÃO o CI deve abrir ou atualizar um aviso no canal decidido em Notes.
- **E04-REQ-03 — Fim do alerta:** QUANDO o canário volta a sair com 0, o CI deve fechar o aviso aberto.
- **E04-REQ-04 — Alerta sem dado:** O aviso do canário deve conter só evento, ano, coluna e link da execução, sem linha da fonte (INV-6).
- **E04-REQ-05 — Renovate:** O Renovate deve abrir PRs de atualização para os lockfiles, as imagens base e as actions do repositório (AD-12, R-014).
- **E04-REQ-06 — Arquivos do release:** O Renovate deve deixar intactos `CHANGELOG.md`, `version.txt` e `.release-please-manifest.json`.
- **E04-REQ-07 — Gate de vulnerabilidade:** SE um PR do Renovate trouxer vulnerabilidade alta ou crítica, ENTÃO o CI deve falhar (AD-12, P0-008).

### Agendamento (AD-18, AD-23, restrição do E01)

- **E04-REQ-08 — Stack única:** O `infra/compose.yaml` deve declarar ingestão, inteligência, carga e exportação do web, web e Postgres, com override de dev e de produção (AD-23).
- **E04-REQ-09 — Pipeline local:** QUANDO o autor roda `just run-pipeline`, o repositório deve executar ingestão, inteligência, carga e exportação do web, nessa ordem (AD-18).
- **E04-REQ-10 — Parada no erro:** SE um passo de `just run-pipeline` sair com 1, ENTÃO o comando deve parar ali e sair com 1.
- **E04-REQ-11 — Timers:** Em produção, timers do systemd devem disparar a ingestão uma vez por dia, a inteligência de hora em hora e o web a cada 15 minutos (AD-18).
- **E04-REQ-12 — Uma rodada por job:** SE um job ainda estiver rodando, ENTÃO o disparo seguinte do mesmo job não deve iniciar outra rodada (AD-31).
- **E04-REQ-13 — Volta da VM:** QUANDO a VM volta de uma parada, cada timer deve disparar no máximo uma rodada atrasada.
- **E04-REQ-14 — Um job pesado por vez:** SE um job em lote estiver rodando, ENTÃO outro job em lote deve esperar o fim dele para começar.
- **E04-REQ-15 — Rede pública:** O compose de produção deve publicar só as portas 80 e 443, no Caddy, com só o web atrás dele (AD-9, AD-23).
- **E04-REQ-16 — Rede no CI:** SE o compose de produção publicar outra porta ou outro serviço na rede pública, ENTÃO o CI deve falhar (P0-007).
- **E04-REQ-17 — Imagem sozinha:** Cada imagem deve subir e rodar seu comando sem os contêineres dos outros serviços (AD-8, P2-002, INV-10).
- **E04-REQ-18 — Caminho dourado noturno:** Toda noite, o CI deve rodar em `main` o E2E do caminho dourado e registrar a duração (P0-012, P3-001).
- **E04-REQ-19 — Rodada longa:** SE a rodada completa do E2E noturno passar de 30 minutos, ENTÃO o CI deve emitir um aviso sem falhar (P3-001).

### Backup do banco do web (AD-23, P2-006)

- **E04-REQ-20 — Dump noturno:** Toda noite, um job deve gravar um `pg_dump` cifrado do banco do web no armazenamento de objetos (AD-23).
- **E04-REQ-21 — Falha do dump:** SE o dump ou o envio falhar, ENTÃO o job deve sair com 1 e manter os dumps anteriores.
- **E04-REQ-22 — Restauração:** QUANDO um dump volta num Postgres vazio, o perfil deve abrir com a mesma publicação e as mesmas decisões (P2-006).
- **E04-REQ-23 — Ensaio semanal:** Toda semana, o CI deve restaurar um dump de dados sintéticos e falhar se o perfil não abrir (P2-006).

### Deploy ensaiado (AD-6, AD-8, AD-9, AD-22, AD-23, R-012, R-016, R-017)

- **E04-REQ-24 — Deploy por serviço:** QUANDO o autor implanta um serviço por tag, o deploy deve trocar só o contêiner desse serviço (AD-8, INV-10).
- **E04-REQ-25 — TLS:** QUANDO o deploy termina, o web deve responder por HTTPS com a publicação corrente (P1-004).
- **E04-REQ-26 — Varredura:** QUANDO o ensaio roda, uma varredura de fora da VM deve encontrar abertas só as portas 80 e 443 (P0-007).
- **E04-REQ-27 — Volta de versão:** QUANDO o autor volta o web para a tag anterior, o perfil deve voltar a responder com a publicação corrente (P2-003).
- **E04-REQ-28 — Sem passo manual:** QUANDO o ensaio começa com armazenamento vazio, os timers devem levar a Coleta até o perfil sem comando manual.
- **E04-REQ-29 — Segredos na VM:** O deploy deve ler credenciais só de arquivos da VM fora do repositório, com `.env.example` versionado (INV-7).
- **E04-REQ-30 — Acesso ao ensaio:** Enquanto OQ-2 estiver aberta, o web ensaiado deve exigir a barreira de acesso decidida em Notes.

## Story Coverage Matrix

| História | Resultado observável | Requisitos | Invariantes | OKRs |
| --- | --- | --- | --- | --- |
| S1 | A Câmara e as dependências são vigiadas toda noite | E04-REQ-01 a E04-REQ-07 | INV-6, INV-7, INV-9, INV-13 | Indiretos (Parked) |
| S2 | Os jobs rodam sozinhos, uma rodada por vez | E04-REQ-08 a E04-REQ-19 | INV-7, INV-9, INV-10, INV-13 | Indiretos (Parked) |
| S3 | O banco do web volta de um backup | E04-REQ-20 a E04-REQ-23 | INV-6, INV-7, INV-9, INV-12, INV-13 | Indiretos (Parked) |
| S4 | O deploy na VM foi ensaiado | E04-REQ-24 a E04-REQ-30 | INV-6, INV-7, INV-9, INV-10, INV-12, INV-13 | Indiretos (Parked) |

## Done when

- Na VM ensaiada, a partir de armazenamento vazio, os timers levam uma Coleta da CEAP até o perfil sem nenhum passo manual (gate da Onda 0).
- Localmente, `just run-pipeline` faz o mesmo caminho, e o E2E do caminho dourado (P0-012) fica verde toda noite em `main`.
- Dois disparos do mesmo job nunca produzem duas rodadas ao mesmo tempo, conferido em teste (restrição do E01).
- Cada serviço é implantado sozinho, sem implantar os outros, e o web volta para a tag anterior no ensaio (AD-8, INV-10, P2-002, P2-003).
- O CI barra rede pública errada no compose, e a varredura de fora da VM vê só 80 e 443 (AD-9, P0-007). O web responde por TLS com a publicação corrente (P1-004).
- O canário noturno roda contra a Câmara e avisa no canal decidido. O Renovate está ligado, e o CI falha em vulnerabilidade alta ou crítica (R-021, AD-12, P0-008).
- Um dump do banco do web volta num Postgres vazio, no CI toda semana e uma vez na VM (P2-006).
- Passam todos os P0 e P1 do E04 no handoff do test design, e nenhum risco ≥6 do E04 fica sem mitigação.

## Boundaries

- Non-goal: lançamento público; ele espera OQ-2 e OQ-3.
- Non-goal: stack de observabilidade dedicada; só logs JSON com `run_id` e o aviso do canário.
- Non-goal: ambiente de staging; o ensaio usa a própria VM (arch-spine, Ambientes).
- Non-goal: retenção de runs antigos nos buckets; volta quando o armazenamento passar de 5 GB (arch-spine).
- Touch point: E01 é dono da imagem da ingestão, do `schema_mismatch` e do protocolo de pacote. O E04 só agenda e vigia.
- Touch point: E02 e E03 entregam as imagens da inteligência e do web e os comandos de carga e exportação. O E04 só os agenda e implanta.
- Touch point: `.github/workflows/security.yml` já roda OSV toda noite e o gate de alta ou crítica (E01). O E04 só confere que o gate cobre os PRs do Renovate.

## Risks

- **R-012** — Jobs ou Postgres expostos. Testar o compose resolvido no CI e varrer portas de fora no ensaio.
- **R-021** — A Câmara muda o arquivo. O canário noturno roda o mesmo código da produção contra o site real.
- **R-014** — Dependência vulnerável. Renovate mais o gate do OSV já existente.
- **R-016 e R-017** — Sem staging e OQ-4 aberta. Ensaiar deploy e volta de versão na própria VM, com roteiro.
- **R-002** — Um deploy exige outro. Subir cada imagem sozinha no CI e no ensaio.
- **Restrição do E01** — Duas rodadas desfazem o `_LATEST`. Trava por job, testada com dois disparos.

## References

- parent — _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md, Outcome
- prd-program — _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md, Rollout and integration strategy e Open questions
- program — _bmad-output/program-rapadura/program-rapadura.md, Boundaries
- arch-enterprise — _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md, AD-5, AD-6, AD-8, AD-9, AD-12 e OQ-4
- arch-spine — _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-18, AD-22, AD-23, AD-24 e Structural seed and operations
- epic — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/epic-ceap-collection-package.md, Notes
- plan — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/tickets/story-a-coleta-resiste-a-falha-repeticao-e-mudanca-de-formato-plan.md, medições da rodada real
- epic — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, Boundaries e Notes
- test-design — _bmad-output/test-artifacts/test-design/test-design-architecture.md, R-012, R-016, R-017 e R-021
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-007, P0-012, P1-004, P2-002, P2-003, P2-006 e P3-001
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- fixture — fixtures/ceap/README.md

## Notes

- Decision (2026-12-22, autor): OQ-4. Ensaio da história 4 no notebook do autor (4 GB), só na rede local. Produção na Oracle Cloud Always Free: VM Ampere A1 (ARM) de até 2 OCPU e 12 GB, região de São Paulo se houver vaga. Consequências: as imagens ganham build `arm64`; vigiar a recuperação de VM ociosa (se ocorrer, conta Pay As You Go com alerta de orçamento de US$ 1); credenciais da Oracle só no ambiente, nunca no repositório (INV-7). Plano B: VM paga de 4 GB na AWS.

- Resolved (2026-12-22, ver a decisão acima): comparação de OQ-4: opções medidas contra o pico de 2,1 GB da ingestão, que divide a VM com Postgres, web e inteligência.
  - Notebook do autor (4 GB, sem tela): serve para o ensaio da história 4 na rede local, sem expor a casa à internet.
  - GCP e2-micro e AWS grátis: 1 GB de RAM, não cabe. Na GCP, a saída grátis é de só 1 GB por mês.
  - Oracle Always Free (VM ARM Ampere): a maior folga sem custo. Riscos: falta de vaga na região, recuperação de VM ociosa, e as imagens precisam de build `arm64`.
  - Recomendação: ensaiar no notebook agora; produção na Oracle grátis; plano B uma VM paga de 4 GB (AWS, que o autor conhece, ou VPS barata). O Compose (AD-5) torna a troca barata.

- Constraint (2026-12-24, do E03): segurança do web, AD-37 a AD-40 do desenho do E03. O deploy cria três papéis no Postgres com senhas próprias. O contêiner do site não recebe credencial de armazenamento, e os jobs do web não leem o `rapadura-raw`. O Caddy sobrescreve o cabeçalho de IP do cliente. Provar cada item no compose ou no ensaio. Falta escolher o servidor SMTP gratuito para a recuperação de senha. Sem ele, a recuperação fica desligada.

- Constraint (2026-12-22, do E01): o protocolo de pacote grava o `_LATEST` sem condição. Duas rodadas da mesma ingestão ao mesmo tempo podem desfazer a publicação mais nova, por exemplo na virada do ano (AD-31). O agendamento deve garantir uma rodada por vez: um timer do systemd por job, sem `Persistent` que dispare duas, e o `just run-pipeline` em sequência. Testar ao refinar este épico.
- Resolved (2026-12-18): o `arch-spine` do INIT-01 saiu final. AD-18, AD-23 e AD-24 regem este épico.
- Resolved (2026-12-22): OQ-4 decidida (Oracle Always Free; ensaio no notebook). A S4 deixa de esperar o provedor. S1 a S3 rodam local e no CI.
- Decision (2026-12-22): por instrução do autor, Sofia registra propostas sem aprovação, só neste diretório. O corte e a ordem ficam na pergunta de ordem abaixo.
- Source conflict: o PRD e o programa dizem "Nunca: dependência de serviço pago ou proprietário". A arquitetura enterprise aceita até US$ 20/mês e a AD-23 cogita Postgres gerenciado. A INV-9 fala só de ferramentas e fontes, não de hospedagem. Correção: o autor confirma a leitura proposta em OQ-4 abaixo, e John ajusta a frase do PRD.
- Resolved (2026-12-22, decisão do autor acima): OQ-4 · Qual VM e qual provedor? Proposta original: Recomendo uma VM paga de 2 vCPU, 4 GB de RAM, 2 GB de swap e 40 GB de disco, dentro de US$ 20/mês. A ingestão real chega a 2,1 GB de pico em 14 s. As VMs grátis de AWS e GCP têm 1 GB e não cabem. Armazenamento: qualquer S3, de preferência com saída grátis. Consequência: vale a leitura de "pago" como "trocável" (AD-5), e o pico da inteligência precisa ser medido no E02 S4 antes da compra.
- Decision (2026-12-22, Winston, com a delegação do autor): canal de alerta do canário. Proposta aceita: Recomendo uma issue no próprio repositório, aberta ou atualizada pelo workflow com o `GITHUB_TOKEN`, e fechada no primeiro verde. Não pede segredo novo (INV-7) nem serviço novo, e o autor recebe a notificação do GitHub. Consequência: o texto da issue fica público quando o repositório abrir. Por isso leva só evento, ano e coluna.
- Open question: Backup do Postgres? Recomendo Postgres em contêiner na VM, com `pg_dump` noturno cifrado com `age` para um bucket privado próprio, 30 dumps guardados e restauração semanal no CI. O dump leva contas e segredos TOTP dos revisores. Consequência: o autor guarda a chave privada fora da VM, e perder a chave perde os backups. RPO de 24 h. O RTO sai medido do ensaio. Banco gerenciado fica para depois, apesar da preferência do autor, por custo e pela AD-5.
- Open question: Como provar o deploy ensaiado? Recomendo um roteiro versionado e repetível, rodado pelo autor contra a VM, que grava um relatório datado com os resultados. O relatório traz deploy de cada serviço sozinho, TLS com a publicação corrente, varredura de portas, volta de versão do web, restauração de um dump e o ciclo sem passo manual a partir de armazenamento vazio. Até OQ-2, o web ensaiado fica atrás de autenticação básica no Caddy e com `noindex`. Consequência: a S4 tem `hitl`, não roda no CI, e o perfil com nomes reais não fica aberto antes da consulta jurídica.
- Open question: Ordem das histórias? Recomendo S1 → S2 → S3 → S4. A S1 depende só do E01 e pode começar já, em paralelo ao E02 e ao E03. A S2 espera o E03 S4, que entrega os três comandos e as imagens. A S3 espera a S2 e o banco do E03 S1. A S4 espera as três e OQ-4. Consequência: o caminho mais arriscado, o deploy, fica por último. Por isso OQ-4 precisa sair antes do fim do E03.
- Assumption: as imagens da inteligência e do web nascem no E02 e no E03 (AD-23). O `release.yml` já publica `ghcr.io/rapadura-br/<service>` por versão e por git-sha.
- Assumption: a exportação de decisões do web roda no mesmo timer de 15 minutos da carga, logo depois dela. Ela já sai com 0 sem escrever quando nada mudou (E03-REQ-18).
- Assumption: a trava por job e a trava de job pesado usam `flock` na unidade do systemd. O E04-REQ-14 só vale se a VM tiver menos memória do que a soma dos picos.
- Assumption: o SSH fica limitado ao IP do autor no firewall do provedor. A varredura do E04-REQ-26 parte de outro IP.
- Assumption: o Renovate roda pelo app gratuito do GitHub, e o código dele é open source (INV-9). O teste do Renovate é ver o painel e o primeiro PR abertos.
- Assumption: os testes de `infra/` são pytest em `infra/tests/`, rodados por um workflow `infra.yml` e por `just infra::ci`. O escopo `infra` já existe em docs/ci.md.
- Assumption: a S4 também fixa os limites de login em produção, que o E03 deixou para o ensaio.
- Parked: OKR-1, OKR-2, OKR-3 são indiretos em todas as histórias. Telemetria aguarda OQ-8.
