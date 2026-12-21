# Serenata v2 — Roadmap

Companion do [programa](program-serenata-v2.md). Ondas e gates vêm do [PRD do programa](prd-program-serenata-v2/prd-program-serenata-v2.md#rollout-and-integration-strategy); as etapas fora do código foram combinadas com o autor em 2026-12-15.

## Ondas e gates

| Onda | Iniciativas | Gate para avançar |
|---|---|---|
| 0 — Fundação | INIT-01 | Coleta → Indício → revisão → perfil sem passo manual, rodando local e com deploy ensaiado |
| 1 — Mandato federal | INIT-06 (modelo B), INIT-02 | Todos os parlamentares com perfil; precisão dos 🟡 medida |
| 2 — Eleitoral | INIT-03 | Perfis de candidatos de todos os cargos |
| 3 — Dinheiro e empresas | INIT-04, INIT-05 | Vínculos com probabilidade; regras de empresa rodando |
| 4 — Responsabilização | INIT-07, perfil modelo C | Primeira Denúncia protocolada (OKR-1 Passable) |
| 5 — Estadual | INIT-08 | — |
| 6 — Municipal | INIT-09 | — |

Lançamento público entra entre as ondas, só depois das etapas da última linha da tabela abaixo.

## Etapas fora do código

| Quando | Etapa | Quem | Habilita |
|---|---|---|---|
| ✅ Feito em 2026-12-18: **Rapadura** | Nome do projeto (OQ-1) com checagem no INPI, domínios e GitHub; depois o repositório remoto | Autor com Clio (`bmad-creative-agent-director`) e `bmad-deep-recon` | Nomes de pacote, imagem, bucket e repositório |
| ✅ Feito em 2026-12-18 | `arch-spine` do INIT-01: layout dos serviços, agendador, Node, gerenciador de pacotes, biblioteca de estilo, versão do buf | Winston (`bmad-agent-architect`) | Épicos do INIT-01 |
| Onda 0, antes da 1ª história | Test design e framework/CI de testes | Murat (`bmad-tea`) | Primeira história |
| Onda 0, antes do gate | Provedor e armazenamento (OQ-4); revisão de segurança e de prontidão para produção | Autor com Winston | Deploy ensaiado (gate da Onda 0) |
| Fim de cada épico | Retrospectiva | `bmad-retrospective` | Fechar o épico |
| Antes da Onda 1 | Identidade visual e `ux-system` do web | Sally (`bmad-agent-ux-designer`) | INIT-06 |
| Fim da Onda 1 | Limite de descarte dos 🟡 (OQ-6) | Autor | Gatilho de rollback |
| Fim da Onda 2 | Data de lançamento (OQ-5) | Autor | Lançamento público |
| Antes de tornar o repositório público (obrigatório) | Tirar do histórico do git o CPF real de um fornecedor, que entrou como exemplo de formato pelo PR #4 (INV-6). Duas saídas: publicar a partir de um repositório novo, mantendo o antigo privado ou removendo-o, ou reescrever todos os refs públicos (incluindo a `main`, branches-base e refs de PR) e pedir ao suporte do GitHub a remoção dos objetos dos PRs antigos; validar depois com varredura do histórico | Autor | Repositório público |
| Antes do lançamento público | Consulta jurídica (OQ-2), conversa com órgãos (OQ-3), medição de acesso (OQ-8) | Autor | Lançamento público |
