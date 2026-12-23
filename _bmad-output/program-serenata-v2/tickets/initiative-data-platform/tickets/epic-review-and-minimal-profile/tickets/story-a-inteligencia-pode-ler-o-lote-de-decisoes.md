---
id: 2
type: story
title: "A inteligência pode ler o lote de decisões"
parent: epic-review-and-minimal-profile
covers: [E03-REQ-13, E03-REQ-14, E03-REQ-15, E03-REQ-16, E03-REQ-17, E03-REQ-18]
invariants: [INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-o-indicio-mantem-o-id-e-pede-nova-revisao.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto]
after: [1]
refined: true
hitl: false
risk: high
---

# A inteligência pode ler o lote de decisões

## Description

O web exporta as decisões de S1 em pacote que um leitor Python isolado consegue validar. S3 reutiliza a biblioteca de pacotes e S4 entrega o lote ao job do E02.

## Requirements

- **E03-REQ-13 — Snapshot:** QUANDO só um Indício mudar, o exportador deve incluir também as decisões inalteradas.
- **E03-REQ-14 — Linha:** QUANDO houver duas revisões do mesmo Indício, o arquivo deve conter somente a última.
- **E03-REQ-15 — Rejeição:** SE duas linhas disputarem o mesmo id, ENTÃO o exportador deve terminar com código 1.
- **E03-REQ-16 — Publicação:** O leitor independente deve encontrar todos os arquivos descritos ao resolver o novo ponteiro.
- **E03-REQ-17 — Recuperação:** QUANDO o comando repetir após falha, o próximo snapshot deve incluir a decisão salva.
- **E03-REQ-18 — Repetição:** QUANDO repetir o disparo sem mudança, o armazenamento deve conservar os mesmos objetos.

## Invariants & Boundaries

- Binding invariants: INV-6 — minimização, INV-7 — credenciais, INV-9 — código aberto, INV-10 — independência, INV-11 — contratos, INV-12 — base legal, INV-13 — inglês
- Must not change: S2 acrescenta a escrita a contracts/ts sem alterar o leitor do E01. Não exigir o job dbt nem importar o código da inteligência.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| P1-010 · 13–14 | Lote com A e B, depois revisão de A. Disparar por comando e simular janela de 15 minutos | Segundo snapshot contém A atualizado e B intacto, só quatro colunas, sem motivo nem revisor. Dois disparos automáticos na janela geram no máximo um run | Relógio controlado e leitor Python |
| P0-003 · 14–15 | Zero linhas tipadas em fixture de contrato, depois duplicata, versão zero, futura, nula, enum desconhecido ou instante inválido | Fixture vazia legível. Cada mutação falha por inteiro com 1 e sem avanço. Tipos e nulabilidade iguais ao descriptor | Arrow, buf lint STANDARD e breaking contra main |
| P0-001 · 16–17 | Interromper antes do manifesto e antes do ponteiro, inclusive na estreia | Nenhum parcial selecionado, ponteiro intacto ou ausente, 1. Retomada publica o lote completo em novo run | file:// e VersityGW |
| P1-002 · 16–18 | Repetir sucesso, salvar durante exportação | Repetição sem mudança retorna 0 sem escrita. Decisão concorrente entra no próximo lote sem perda. Conferir contagem, tamanho, SHA-256 e ordem de escrita | Inspeção de objetos e manifesto |
| Invariantes transversais | Build isolado e diff | Código em inglês, dependências abertas, contratos versionados, dados sintéticos, sem credenciais ou imports entre serviços | CI e revisão |

Verify: Comparar dois lotes com o leitor de contratos e inspecionar o ponteiro após falha. Rodar `just contracts::ci` e `just web::ci`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14, AD-15, AD-18 e AD-21
- ticket — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-o-indicio-mantem-o-id-e-pede-nova-revisao.md, Requirements e Notes
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-001, P0-003, P1-002, P1-010
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest

## Notes

- Resolved (2026-12-22, Winston, com a delegação do autor): Aprovar o contrato e a cadência de D2 com o E02. Ver as decisões D1 a D4 no épico.
- Assumption: risco alto. Perda de decisão altera a próxima revisão. Reconstruir o snapshot a partir do histórico em uma segunda leitura.
