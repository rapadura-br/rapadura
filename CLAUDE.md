@AGENTS.md

## Específico do Claude Code

- O hook `.claude/hooks/tea-enforce.cjs` (configurado em `.claude/settings.json` e `.tea/enforce-config.json`) bloqueia, na escrita, padrões proibidos em arquivos de teste. Quando ele bloquear, corrija o teste; não contorne o hook.
- As skills BMAD ficam em `.claude/skills/`. Para testes, use o Murat (`bmad-tea`); para arquitetura, o Winston (`bmad-agent-architect`).
