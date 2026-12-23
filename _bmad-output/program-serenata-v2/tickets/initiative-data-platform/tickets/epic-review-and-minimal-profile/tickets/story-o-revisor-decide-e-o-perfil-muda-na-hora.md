---
id: 1
type: story
title: "O revisor decide e o perfil muda na hora"
parent: epic-review-and-minimal-profile
covers: [E03-REQ-01, E03-REQ-02, E03-REQ-03, E03-REQ-04, E03-REQ-05, E03-REQ-06, E03-REQ-07, E03-REQ-08, E03-REQ-09, E03-REQ-10, E03-REQ-11, E03-REQ-12]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13]
context: [_bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md, _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, _bmad-output/test-artifacts/test-design/test-design-qa.md, _bmad-output/test-artifacts/test-design/rapadura-handoff.md, docs/testing.md]
after: []
refined: true
hitl: false
risk: high
---

# O revisor decide e o perfil muda na hora

## Description

Com Indícios sintéticos no Postgres, o revisor testa as duas decisões antes de qualquer job. S2 exporta o histórico vigente e S3 alimenta o mesmo perfil.

## Requirements

- **E03-REQ-01 — Conta:** SE alguém tentar cadastro HTTP, ENTÃO o servidor deve responder 404.
- **E03-REQ-02 — Sessão:** SE faltar verificação da inscrição ou o código estiver errado, ENTÃO o web deve negar a sessão.
- **E03-REQ-03 — Limite:** O limitador deve contabilizar tentativas separadamente por IP.
- **E03-REQ-04 — Autorização:** SE a requisição for anônima, ENTÃO a ação deve responder 401 sem gravação.
- **E03-REQ-05 — Auditoria:** QUANDO houver nova decisão válida, o histórico deve conservar a anterior com seus dados originais.
- **E03-REQ-06 — Validade:** SE a versão mudar entre leitura e envio, ENTÃO o web deve preservar o histórico sem acréscimo.
- **E03-REQ-07 — Pendência:** QUANDO o visitante abrir o perfil sem revisão, cada cartão deve trazer o rótulo “não verificado”.
- **E03-REQ-08 — Efeito imediato:** QUANDO o visitante recarregar antes da exportação, o perfil deve aplicar a última decisão da versão atual.
- **E03-REQ-09 — Apresentação:** O perfil deve distinguir confirmação humana de prova de crime.
- **E03-REQ-10 — Leitura pública:** SE o navegador desativar JavaScript, ENTÃO o visitante deve conseguir ler o estado de revisão.
- **E03-REQ-11 — Proteção:** QUANDO a rota retornar erro, o web deve incluir CSP com novo nonce.
- **E03-REQ-12 — Sigilo:** O servidor deve excluir dados privados inclusive do estado de hidratação.

## Invariants & Boundaries

- Binding invariants: INV-1 — origem, INV-2 — rótulo, INV-3 — sem culpa, INV-4 — sobrenome, INV-6 — minimização, INV-7 — credenciais, INV-9 — código aberto, INV-10 — independência, INV-11 — contratos, INV-12 — base legal, INV-13 — inglês
- Must not change: Usar o modelo local da publicação mínima com dados sintéticos. Não implementar outro leitor nem recalcular o id.

## Verification

| Caso / requisito | Entrada | Resultado observável | Verificação |
| --- | --- | --- | --- |
| P0-006 · 01–04 | Criar revisor de teste por CLI, tentar cadastro HTTP, senha isolada, inscrição pendente, TOTP errado, sessão expirada e POST anônimo | Cadastro 404, nenhum acesso de revisão nem escrita. POST anônimo 401. Só credenciais completas e código válido autorizam | Playwright API |
| P1-009 · 03 | Limiar de teste via RAPADURA_*, dois IPs | Excesso recebe 429 apenas no IP limitado | API com relógio controlado |
| 05–06 | Motivo em branco, id inexistente, versão trocada, depois duas decisões motivadas válidas | Só dois eventos privados com id, versão, ação, autor, motivo e instante corretos | API e Postgres |
| P0-011, P1-005 · 07–08 | Dois cartões pendentes. Confirmar um e descartar outro sem jobs | Ambos começam “não verificado”. GET anônimo seguinte mostra um como "confirmado" e o outro como "descartado" (D3) | HTML por API |
| P0-010, P1-006 · 09–12 | Marcadores privados, conteúdo hostil, sucesso, erro e redirecionamento | HTML inicial com evidência citada e linguagem sem culpa. Sem segredos, motivo ou revisor no HTML, JSON ou logs. CSP em todos, nonces distintos vinculados aos scripts autorizados | HTTP e inspeção dos logs |
| Invariantes transversais | Build isolado e diff | Código em inglês, dependências abertas, contratos versionados, dados sintéticos, sem credenciais ou imports entre serviços | CI e revisão |

Verify: Confirmar um cartão e descartar outro com a inteligência parada. Conferir o perfil anônimo antes de exportar. Rodar `just web::ci` e `just web::test-api`.

## References

- parent — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/epic-review-and-minimal-profile.md, Requirements e Notes
- architecture — _bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md, AD-10 e AD-12
- architecture — _bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-21, AD-22 e OQ-10
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-006, P0-010, P0-011, P1-005, P1-006, P1-009
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates

## Notes

- O setup chama `create-reviewer` por worker e fornece o segredo TOTP apenas à fixture. Conferir cookies e rotas na versão instalada do Better Auth. Ativar os testes de API hoje marcados como `fixme`. Usar `totp-code`, `review-confirm` e `review-discard` na área privada. A primeira leitura pública usa os seletores do handoff.

- Resolved (2026-12-22, Winston, com a delegação do autor): Validar com o autor a apresentação do descarte e os estados da revisão (D3). Ver as decisões D1 a D4 no épico.
- Assumption: risco alto. Acesso indevido permite falsificar decisões. Repetir com sessão revogada em outro navegador.
