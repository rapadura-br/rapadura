---
id: 3
type: story
title: "O banco do web volta de um backup"
parent: epic-scheduled-run-and-rehearsed-deploy
covers: [E04-REQ-20, E04-REQ-21, E04-REQ-22, E04-REQ-23]
okrs: []
invariants: [INV-6, INV-7, INV-9, INV-12, INV-13]
context: [_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, infra/compose.test.yaml, docs/testing.md]
after: [2, "3.1"]
refined: false
hitl: false
risk: medium
---

# O banco do web volta de um backup

## Description

Um job noturno grava um dump cifrado do banco do web no armazenamento de objetos. O CI restaura um dump sintético toda semana e abre o perfil.

## Requirements

- **E04-REQ-20 — Dump noturno:** Toda noite, o job `db-backup` deve gravar `pg_dump` em formato custom, cifrado com a chave pública `age`, no bucket de backups.
- **E04-REQ-21 — Falha do dump:** SE o dump, a cifra ou o envio falhar, ENTÃO o job deve sair com 1, sem apagar nenhum dump anterior.
- **E04-REQ-22 — Restauração:** QUANDO o comando `db-restore` aplica um dump num Postgres vazio, o perfil deve mostrar a mesma publicação e as mesmas decisões.
- **E04-REQ-23 — Ensaio semanal:** Toda semana, o CI deve gerar, restaurar e abrir o perfil de um dump sintético, falhando se o perfil não abrir.

## Invariants & Boundaries

- Binding invariants: INV-6 — o dump fica em bucket privado, INV-7 — chave e credenciais fora do git, INV-9 — `pg_dump` e `age` abertos, INV-12 — dado de revisor só cifrado, INV-13 — código em inglês
- Must not change: as tabelas e migrações do E03. O backup só lê o banco.
- Must not change: os buckets de pacote. O dump vai para bucket próprio.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| 20 | Postgres e S3 local com dados sintéticos do E03 | Objeto novo no bucket, cifrado (cabeçalho `age`), sem texto do banco legível | `infra/tests/test_db_backup.py::test_nightly_dump_is_encrypted` |
| 21 | Envio ao S3 recusado depois de dois dumps bons | Saída 1, os dois dumps anteriores intactos | `infra/tests/test_db_backup.py::test_failed_upload_keeps_previous_dumps` |
| 22 · P2-006 | Dump restaurado num Postgres vazio | Mesmo `current_publication_run`, mesmas decisões e mesmo HTML do perfil | `infra/tests/test_db_backup.py::test_restore_brings_back_profile` |
| 23 · P2-006 | Workflow semanal | Job verde, e vermelho quando o dump está truncado | `infra.yml` agendado, com o caso negativo `::test_truncated_dump_fails_restore` |

Verify: Rodar o job de backup contra o S3 local, apagar o banco, restaurar e comparar publicação e decisões. Rodar `just infra::ci`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-scheduled-run-and-rehearsed-deploy/epic-scheduled-run-and-rehearsed-deploy.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-23 e Structural seed and operations
- epic — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, Notes (D3)
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P2-006 e Weekly

## Notes

- Assumption: vale a recomendação de backup do épico: Postgres em contêiner, `age`, 30 dumps guardados. Se OQ-4 escolher banco gerenciado, esta história cai, como diz a AD-23.
- Assumption: a chave privada `age` nunca entra na VM nem no CI. O teste usa um par de chaves gerado na hora.
- Assumption: a retenção de 30 dumps fica no ciclo de vida do bucket, não no job.
