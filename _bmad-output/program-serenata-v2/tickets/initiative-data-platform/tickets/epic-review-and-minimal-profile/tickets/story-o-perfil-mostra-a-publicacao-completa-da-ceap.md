---
id: 3
type: story
title: "O perfil mostra a publicação completa da CEAP"
parent: epic-review-and-minimal-profile
covers: [E03-REQ-19, E03-REQ-20, E03-REQ-21, E03-REQ-22, E03-REQ-23, E03-REQ-24, E03-REQ-25, E03-REQ-26]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-6, INV-9, INV-10, INV-11, INV-12, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-uma-despesa-sintetica-vira-indicio-rastreavel.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md, contracts/proto/rapadura/package/v1/manifest.proto, contracts/proto/rapadura/collections_ceap/v1/expense.proto]
after: [2, "2.1", "1.3"]
refined: true
hitl: false
risk: high
---

# O perfil mostra a publicação completa da CEAP

## Description

Após S2 estabilizar a biblioteca de pacotes, o perfil de S1 recebe um pacote do E02 com as evidências permitidas. S4 reutiliza a carga e a leitura pública.

## Requirements

- **E03-REQ-19 — Entrada:** QUANDO o ponteiro mudar durante a leitura, o carregador deve concluir apenas o run fixado.
- **E03-REQ-20 — Integridade:** SE um arquivo divergir mesmo em repetição, ENTÃO o comando deve retornar 1.
- **E03-REQ-21 — Atomicidade:** QUANDO a carga terminar, o leitor deve encontrar políticos e Indícios do mesmo run.
- **E03-REQ-22 — Falha:** SE a gravação parar no meio, ENTÃO o banco deve desfazer o lote.
- **E03-REQ-23 — Idempotência:** QUANDO o mesmo pacote voltar, o histórico de revisão deve permanecer intacto.
- **E03-REQ-24 — Rastreabilidade:** SE faltar origem ou houver somente sobrenome, ENTÃO o perfil deve impedir a exposição do achado.
- **E03-REQ-25 — Exibição:** O leitor deve aceitar tanto o mínimo da AD-17 quanto a extensão aditiva da v1.
- **E03-REQ-26 — Minimização:** SE o fornecedor puder identificar pessoa física sem justificativa, ENTÃO a resposta deve omitir seu nome.

## Invariants & Boundaries

- Binding invariants: INV-1 — origem, INV-2 — rótulo, INV-3 — sem culpa, INV-4 — sobrenome, INV-6 — minimização, INV-9 — código aberto, INV-10 — independência, INV-11 — contratos, INV-12 — base legal, INV-13 — inglês
- Must not change: Preservar a identidade da AD-19 e os campos originais do E02. Não consultar a Coleta pelo web.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| P0-001 · 19–20 | Trocar ponteiro durante A. Omitir cada Parquet, adulterar hash, produtor, dataset, run, major ou schema isoladamente | Só A na primeira leitura. Cada pacote inválido sai com 1 sem troca, inclusive com id repetido | Integração file:// e S3 local |
| P1-003, P1-002 · 21–23 | A, A, falha após políticos de B, B válido, run vazio tipado | Segunda execução 0 sem escrita. Nenhum leitor vê mistura. Falha mantém A, sucesso ativa B, vazio remove cartões. Histórico sobrevive | Postgres e HTTP concorrente |
| P0-010, P0-011 · 24–26 | Dois cadastros, evidência vazia, sobrenome isolado, dados privados sentinela, link inseguro | Só achados diretos rastreáveis no perfil correto, “não verificado”, Regra e versão, uma citação por registro. Sem sentinelas em HTML, hidratação ou logs | Lista permitida no pacote e na resposta |
| P0-003 · 25–26 | Pacote mínimo e ampliado, dados ausentes, partidos divergentes, valor negativo e zero | Leitor novo aceita ambos. Campos ausentes omitidos, partido divergente omitido, centavos exatos. Leitor anterior lê o núcleo ampliado | Descriptor, buf breaking contra main e teste cruzado |
| Invariantes transversais | Build isolado e diff | Código em inglês, dependências abertas, contratos versionados, dados sintéticos, sem credenciais ou imports entre serviços | CI e revisão |

Verify: Carregar A, interromper B e comparar o HTML antes e depois da retomada. Rodar `just contracts::ci`, `just intelligence::ci`, `just web::ci` e `just web::test-api`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-19 e AD-21
- ticket — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Notes
- ticket — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-uma-despesa-sintetica-vira-indicio-rastreavel.md, Notes
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-001, P0-003, P0-010, P0-011, P1-002, P1-003
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest
- contract — contracts/proto/rapadura/collections_ceap/v1/expense.proto, Expense

## Notes

- Resolved (2026-12-22, Winston, com a delegação do autor): Aprovar D1 com o dono de publication e conferir o leitor TypeScript do E01. Ver as decisões D1 a D4 no épico.
- Assumption: risco alto. Uma citação trocada atribui gasto a terceiro. Confrontar dois homônimos sintéticos com as chaves de origem.
