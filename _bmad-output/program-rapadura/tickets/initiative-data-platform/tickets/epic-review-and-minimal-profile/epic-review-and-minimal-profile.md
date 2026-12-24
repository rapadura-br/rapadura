---
type: epic
title: "O revisor decide e o perfil mostra"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13]
sources:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-uma-despesa-sintetica-vira-indicio-rastreavel.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-o-indicio-mantem-o-id-e-pede-nova-revisao.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
  - docs/testing.md
  - contracts/proto/rapadura/package/v1/manifest.proto
  - contracts/proto/rapadura/collections_ceap/v1/expense.proto
companions:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile.md
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-architecture.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
after: []
refined: false
risk: high
---

# O revisor decide e o perfil mostra

## Description

O web carrega `publication` no Postgres, recebe decisões humanas e exporta `review_decisions` para a inteligência. O perfil lê a revisão diretamente do web (AD-21).

## Outcome

O autor revisa um Indício da CEAP e vê o efeito no perfil assim que salva, antes de qualquer nova rodada.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | S1 a S4 (indireto) |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | S1 a S4 (indireto) |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | S1 a S4 (indireto) |

## Invariants

- **INV-1 — Origem:** Cada Indício deve conservar versão da Regra e registros-fonte.
- **INV-4 — Sobrenome:** O perfil deve excluir vínculos baseados só em sobrenome.
- **INV-7 — Credenciais:** O repositório deve permanecer sem credenciais.
- **INV-9 — Ferramentas:** O programa deve usar somente ferramentas abertas e fontes públicas gratuitas.
- **INV-2 — Rótulo não verificado:** SE um Indício não tem Decisão de revisão, ENTÃO o serviço de visualização deve mostrar o rótulo "não verificado".
- **INV-3 — Indício não é culpa:** O serviço de visualização deve apresentar cada Indício como algo a checar, nunca como prova de crime.
- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício nem identificação pública do mandato (nome parlamentar, partido e UF), ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-12 — Dentro da LGPD:** O programa deve tratar dado pessoal só com base legal prevista na LGPD.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Requirements

Proposta de 22/12/2026. As decisões D1 a D4 em Notes condicionam o aceite.

### Revisão e perfil (PRD, Shared nouns and seams, AD-10, AD-12, AD-21 e AD-22)

- **E03-REQ-01 — Conta:** O servidor deve criar revisores exclusivamente pelo comando `create-reviewer`.
- **E03-REQ-02 — Sessão:** O web deve exigir e-mail, senha e TOTP com inscrição verificada para conceder sessão de revisão.
- **E03-REQ-03 — Limite:** SE o IP exceder o limite configurado de login, ENTÃO o web deve responder 429.
- **E03-REQ-04 — Autorização:** SE faltar sessão válida de revisor, ENTÃO o web deve impedir qualquer decisão.
- **E03-REQ-05 — Auditoria:** QUANDO o revisor confirma ou descarta, o web deve preservar decisão, Indício, versão julgada, motivo, revisor e instante no histórico privado.
- **E03-REQ-06 — Validade:** SE faltar motivo ou o par Indício e versão estiver desatualizado, ENTÃO o web deve rejeitar a gravação.
- **E03-REQ-07 — Pendência:** SE faltar decisão aplicável, ENTÃO o perfil deve exibir “não verificado”.
- **E03-REQ-08 — Efeito imediato:** QUANDO o revisor salva, o perfil deve refletir a decisão do Postgres na primeira leitura após a gravação.
- **E03-REQ-09 — Apresentação:** O perfil público deve apresentar o Indício em português como algo a checar, inclusive após confirmação.
- **E03-REQ-10 — Leitura pública:** O web deve entregar o perfil anônimo somente para leitura em HTML renderizado no servidor.
- **E03-REQ-11 — Proteção:** O web deve enviar CSP restritiva com nonce próprio em toda resposta.
- **E03-REQ-12 — Sigilo:** O web deve manter motivo, identidade do revisor e segredos fora das respostas públicas, pacotes e logs.

### Exportação (AD-14, AD-15, AD-18, AD-21 e E02-REQ-27)

- **E03-REQ-13 — Snapshot:** QUANDO houver lote salvo, o web deve exportar todas as decisões vigentes em `web/review_decisions/v1`, no máximo uma vez a cada 15 minutos.
- **E03-REQ-14 — Linha:** O exportador deve produzir uma linha por `indicio_id` decidido segundo o contrato proposto em Notes.
- **E03-REQ-15 — Rejeição:** SE houver duplicata, versão futura ou linha inválida, ENTÃO o produtor deve recusar o snapshot inteiro.
- **E03-REQ-16 — Publicação:** O exportador deve disponibilizar o novo run somente após concluir Parquet e manifesto íntegros.
- **E03-REQ-17 — Recuperação:** SE a exportação falhar, ENTÃO o web deve manter o ponteiro anterior e o lote pendente.
- **E03-REQ-18 — Repetição:** SE nenhuma decisão mudou desde o último sucesso, ENTÃO o exportador deve sair com 0 sem escrever pacote.

### Carga e evidência (AD-17, AD-19, AD-21 e E02 S1)

- **E03-REQ-19 — Entrada:** O carregador deve fixar um único run de `intelligence/publication/v1` por execução pelo protocolo compartilhado.
- **E03-REQ-20 — Integridade:** SE faltar arquivo obrigatório ou divergir manifesto, hash ou schema, ENTÃO o carregador deve recusar o pacote.
- **E03-REQ-21 — Atomicidade:** O carregador deve ativar no Postgres somente uma publicação completa em uma transação.
- **E03-REQ-22 — Falha:** SE a carga falhar, ENTÃO o perfil deve preservar a última publicação íntegra.
- **E03-REQ-23 — Idempotência:** SE o run íntegro já estiver ativo, ENTÃO a carga deve terminar com 0 sem regravar dados.
- **E03-REQ-24 — Rastreabilidade:** O perfil deve associar cada Indício ao cadastro direto, à Regra versionada e às evidências citadas na publicação.
- **E03-REQ-25 — Exibição:** O produtor de `publication` deve fornecer os campos opcionais de evidência aprovados em Notes apenas a partir da despesa citada, e a identificação do mandato a partir do cadastro direto na Coleta.
- **E03-REQ-26 — Minimização:** SE um dado pessoal não é evidência citada nem identificação do mandato (INV-6), ENTÃO o perfil deve omitir esse dado.

### Rodada integrada (AD-20, AD-24 e P0-012)

- **E03-REQ-27 — Retorno:** QUANDO a inteligência consumir o snapshot, a nova carga deve preservar a decisão local da mesma versão.
- **E03-REQ-28 — Nova revisão:** SE a versão publicada superar a decidida, ENTÃO o web deve exigir nova revisão sem apagar o histórico.
- **E03-REQ-29 — Integração:** O CI deve demonstrar a passagem da fixture CEAP pelos três serviços até o perfil sem transferência manual.

## Story Coverage Matrix

| História | Resultado observável | Requisitos | Invariantes | OKRs |
| --- | --- | --- | --- | --- |
| S1 | O revisor decide e o perfil muda na hora | E03-REQ-01, E03-REQ-02, E03-REQ-03, E03-REQ-04, E03-REQ-05, E03-REQ-06, E03-REQ-07, E03-REQ-08, E03-REQ-09, E03-REQ-10, E03-REQ-11, E03-REQ-12 | INV-1, INV-2, INV-3, INV-4, INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13 | Indiretos (Parked) |
| S2 | A inteligência pode ler o lote de decisões | E03-REQ-13, E03-REQ-14, E03-REQ-15, E03-REQ-16, E03-REQ-17, E03-REQ-18 | INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13 | Indiretos (Parked) |
| S3 | O perfil mostra a publicação completa da CEAP | E03-REQ-19, E03-REQ-20, E03-REQ-21, E03-REQ-22, E03-REQ-23, E03-REQ-24, E03-REQ-25, E03-REQ-26 | INV-1, INV-2, INV-3, INV-4, INV-6, INV-9, INV-10, INV-11, INV-12, INV-13 | Indiretos (Parked) |
| S4 | A revisão sobrevive à rodada seguinte | E03-REQ-27, E03-REQ-28, E03-REQ-29 | INV-1, INV-2, INV-3, INV-4, INV-6, INV-7, INV-9, INV-10, INV-11, INV-12, INV-13 | Indiretos (Parked) |

## Done when

- Com os jobs parados, o autor lê “não verificado”, confirma um Indício e descarta outro. A primeira leitura anônima reflete ambas as ações (P1-005 obrigatório).
- Cadastro público, TOTP inválido e escrita anônima falham. O perfil SSR cita as evidências sem atribuir culpa. Toda resposta traz CSP com nonce.
- A carga interrompida preserva o perfil. A exportação interrompida preserva o último pacote. A retomada entrega o snapshot completo.
- A fixture local atravessa os três serviços. A inteligência lê as decisões, preserva o id e pede nova revisão apenas para versão anterior.
- Passam todos os P0 aplicáveis, inclusive P0-012, e pelo menos 95% dos P1 com falhas restantes triadas e aceitas. Cobertura de linha mínima de 80% no núcleo do servidor. Nenhum risco de pontuação ≥6 sem mitigação.

## Boundaries

- Non-goal: busca por nome, fila completa, priorização e modelo B (INIT-06), identidade visual, lançamento público, outras Regras e denúncias.
- Touch point: E01 mantém Manifest e protocolo comum. E03 acrescenta a escrita TypeScript em contracts e responde pelo contrato de decisões, banco e web.
- Touch point: E02 mantém publication, cálculo do id e leitura dbt. Coordenar a extensão da publicação com seu dono. Só pacotes cruzam serviços.
- Touch point: E04 assume timers, Caddy, TLS, backups e deploy. Apenas web na rede pública, jobs e Postgres internos (AD-23).

## Risks

- **R-011 e R-020** — Acesso indevido ou exposição de terceiros. Testar autorização no servidor e conferir campos permitidos no pacote e HTML.
- **R-010 e R-018** — Carga parcial ou decisão atrasada. Interromper a transação e observar o perfil sem executar jobs.
- **R-003, R-006 e R-004** — Snapshot parcial, incompatível ou obsoleto. Ler nos dois lados, adulterar arquivos e comparar versões.

## References

- parent — _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md, Outcome
- prd-program — _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md, INIT-01 e INIT-06
- arch-enterprise — _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md, AD-9 a AD-12
- arch-spine — _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-14 a AD-24 e OQ-10
- epic — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/epic-ceap-indicio-publication.md, Notes
- story — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-uma-despesa-sintetica-vira-indicio-rastreavel.md, Notes
- story — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-indicio-publication/tickets/story-o-indicio-mantem-o-id-e-pede-nova-revisao.md, Requirements
- test-design — _bmad-output/test-artifacts/test-design/test-design-architecture.md, Risk Assessment
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-006 a P0-012 e P1-001 a P1-010
- test-design — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- testing — docs/testing.md, TypeScript
- contract — contracts/proto/rapadura/package/v1/manifest.proto, Manifest
- contract — contracts/proto/rapadura/collections_ceap/v1/expense.proto, Expense

## Notes

- Source conflict: o épico original e a descrição da iniciativa adiam o efeito até a rodada seguinte. Isso contraria AD-21 e P1-005 (B-5).
- Decision (2026-12-18): vale OQ-10 do autor. O Postgres do web mostra a decisão imediatamente. A rodada seguinte verifica a versão. Corrigir também a descrição na iniciativa quando permitido.
- Decision (2026-12-22): por instrução do autor, registrar propostas sem aprovação, só neste diretório. A grafia física é `review_decisions` conforme AD-14, em lugar de `review-decisions` da arquitetura enterprise.
- Decision (2026-12-22, Winston, com a delegação do autor): D1 aprovado com um corte. O perfil recebe, como campos `optional` novos de `publication.v1` em S3: `Politician.deputy_name`, `party` e `state`, e por evidência `issue_date`, `document_value_cents` e `document_url` (só HTTPS da Câmara). `supplier_name` fica fora na Onda 0: com documento inválido não dá para saber se o fornecedor é pessoa física (INV-6). Volta com uma regra que identifique pessoa jurídica.
- Decision (2026-12-22, autor): D1, fornecedor. Documento com 14 dígitos é CNPJ, de empresa, mesmo com o dígito verificador errado: o perfil mostra o nome do fornecedor. Com 11 dígitos é CPF: o perfil mostra só "pessoa física", nunca o nome nem o CPF (INV-6). Um CPF inválido continua sendo Indício: há despesa legítima com pessoa física (aluguel de escritório, por exemplo), e o Indício aponta o documento errado, não a pessoa.
- Parked (2026-12-22, autor): perfil do deputado. Ideia a levar ao desenho do banco, antes da S3: uma `dim_politician` no dbt com nome, partido e UF tirados das despesas, uma linha por deputado e legislatura, porque partido e UF mudam. O Indício mostra os dados da época da despesa. O web só carrega o que a publicação traz. Discutir com o Winston junto com o modelo do Postgres.
- Decision (2026-12-22, Winston, com a delegação do autor): D2 aprovado como está abaixo: uma decisão vigente por `indicio_id`, `rule_version` inteira, `decision` confirmada ou descartada, `decided_at` em UTC; recusa de duplicata e de versão futura. O proto e a fixture saem no início de S2, para o E02 S3 não esperar o exportador.
- Decision (2026-12-22, autor): D3. O Indício descartado continua no perfil público, com o status "descartado". A decisão muda só o status: confirmado, descartado ou não verificado. Quando a Regra sobe de versão, o status volta a "não verificado" até nova revisão. Substitui a proposta anterior de retirar o cartão.
- Decision (2026-12-22, Winston, com a delegação do autor): D4 aprovado: S1 → S2 → S3 → S4. S1 e S2 podem começar antes do merge do E02 S1.
- Decision (2026-12-24, autor): o site público mostra também os deputados sem Indício, com o texto "nenhum Indício nas Regras atuais". A INV-6 passa a admitir nome parlamentar, partido e UF. A tela de revisão lista todos os deputados da publicação.
- Decision (2026-12-24, autor): partido, D1. A CEAP repete um só valor de partido, UF e legislatura por deputado em todos os anos. O perfil mostra "partido informado pela Câmara", nunca o da época da despesa. A `dim_politician` por legislatura fica descartada, e o histórico virá de outra fonte no INIT-02. Substitui a ideia estacionada em 2026-12-22.
- Decision (2026-12-24, autor): segurança é prioridade deste épico. Ameaças e defesas estão no desenho técnico (AD-37 e AD-39 a AD-41).
- Decision (2026-12-24, autor): o site oferece recuperação de acesso. Códigos de reserva cobrem a perda do celular, e um link por e-mail cobre a senha esquecida, sem dispensar o segundo fator (AD-37). Sessão de 12 horas e uma gravação de decisão por vez foram aceitas.
- Assumption: S2 entrega o escritor e usa leitor Python de teste independente. S3 espera E01 S3 pelo leitor TypeScript. Essa dependência direta falta no quadro pai, que só declara E02. Acrescentá-la na próxima revisão da iniciativa.
- Assumption: risco alto. Conferir com segundo leitor uma sequência de confirmação, descarte e mudança de versão com dois cadastros sintéticos.
- Parked: OKR-1, OKR-2, OKR-3 são indiretos em todas as histórias. Telemetria aguarda OQ-8. Limiares de login em produção ficam para o ensaio com E04.

### D1 · Campos propostos e teste da INV-6

Acrescentar campos `optional` com números novos. Projetar somente a despesa que resolve a tripla `dataset, raw_key, record_key` no mesmo cadastro. Omitir valores ausentes, sem inferência nem consulta ao raw. Se o conjunto visível não sustentar o cabeçalho, usar só o identificador público. Manter um valor de cabeçalho apenas se todas as evidências desse cadastro sustentarem o mesmo valor. A citação não substitui a validação da base legal (INV-12, OQ-2 antes do lançamento).

| Destino e tipo | Por que aparece | Quando omitir |
| --- | --- | --- |
| Politician.deputy_name · string | Identifica o parlamentar da despesa por cadastro direto | Nome sem citação ou divergente entre fontes do perfil |
| Politician.party · string | Contextualiza o mandato registrado na despesa, sem afirmar filiação atual | Sem justificativa para exposição ou divergência entre registros. Não escolher o partido mais recente |
| Politician.state · string | Identifica a UF de representação da despesa | UF ausente ou divergente. Não inferir domicílio |
| Evidence.issue_date · string | Data de emissão do documento citado, YYYY-MM-DD | Data ausente ou inválida |
| Evidence.document_value_cents · int64 | Valor do documento citado em centavos com sinal, rotulado como valor do documento | Sem fonte. Não substituir por valor líquido nem confundir com reembolso |
| Evidence.document_url · string | Permite conferir o comprovante citado | Fora de HTTPS oficial da Câmara, com identificador pessoal, destino incerto ou exposição de terceiros sem autorização |

Aplicar os filtros no produtor e novamente na resposta. Nunca copiar CPF, CNPJ, passageiro, documento do fornecedor ou texto livre. Validar com Winston a compatibilidade Parquet nos dois sentidos, inclusive structs aninhadas. Um resultado verde de `buf breaking` sozinho não prova a leitura dos dois schemas.

### D2 · Contrato proposto para o E02

`rapadura.review_decisions.v1.ReviewDecision` em `review_decisions.parquet`, schema derivado do descriptor, quatro campos obrigatórios (AD-14).

| Campo | Proto → Arrow | Regra |
| --- | --- | --- |
| indicio_id | string → utf8 | id opaco recebido de publication, 64 hex minúsculos, chave única |
| rule_version | int32 → int32 | versão julgada ≥1, nunca superior à versão corrente da Regra do Indício |
| decision | enum → utf8 | somente REVIEW_DECISION_CONFIRMED ou REVIEW_DECISION_DISCARDED. Recusar REVIEW_DECISION_UNSPECIFIED |
| decided_at | string → utf8 | instante da decisão em ISO 8601 UTC com Z, preservado entre exportações |

Exportar a última decisão por ordem de gravação confirmada, inclusive descarte ou versão antiga. Sem decisão, nenhuma linha. Histórico e motivo ficam no web. Rejeitar duplicatas mesmo idênticas e versões futuras no produtor e no consumidor para ids conhecidos. Id sem correspondência na rodada não afeta outro Indício. Versão inferior aciona `needs_rereview`. Igual ou sem decisão deixa o sinal falso. O consumidor substitui integralmente a fonte, inclusive com snapshot vazio válido.

Publicar em `web/review_decisions/v1/<run_id>/` pelo protocolo comum, Parquet → `_manifest.json` → `_LATEST`. Proponho `inputs=[]` quando a única origem for o Postgres. O consumidor cita run e hash dos bytes do manifesto. Disparar após lote salvo, agrupando alterações da janela de 15 minutos, com comando imediato para testes. Sem lote inicial, manter o ponteiro ausente. A ausência após consumo é falha no E02.

### D3 · Estado local e prova de aceite

Proposta para Winston validar com AD-21. Postgres 19 via Drizzle em `app/server/db`, migrações Drizzle Kit. Separar publicações por run, políticos por run e cadastro, Indícios por run e id, evidências por Indício e posição. Trocar `current_publication_run` ao final da transação. Manter histórico independente por id estável com sequência, versão, decisão, instante, motivo e revisor. Comparar versão local e publicada antes de aplicar a decisão. Uma nova decisão local da versão atual prevalece sobre um sinal antigo da inteligência.

S1 usa React Router 8 sobre Vite, Better Auth com TOTP, limite por IP configurável e segredo de teste só no setup via CLI (B-3). S3 lê com DuckDB para Node. Os jobs registram JSON com ts, level, service, run_id e event. Nos testes usar banco migrado por worker, armazenamento isolado, relógio controlado e apenas dados sintéticos. Importar test e expect de `tests/support/merged-fixtures.ts`. Usar `indicio-card`, `indicio-review-label`, `indicio-evidence-list`, `review-confirm`, `review-discard` e `totp-code` conforme o handoff, sem espera fixa.
