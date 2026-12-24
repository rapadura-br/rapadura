# AGENTS.md

Instruções para agentes de código (Claude Code, Codex, Cursor e afins) neste repositório. O que vale para pessoas está no [README](README.md) e no [CONTRIBUTING](CONTRIBUTING.md).

## Idioma

- Conversa, documentação e planejamento: **português do Brasil**, com acentuação completa.
- Código, identificadores, comentários no código, mensagens de commit e títulos de PR: **inglês** (INV-13).

## Invariantes que nenhuma mudança pode quebrar

Lista completa em [program-rapadura.md](_bmad-output/program-rapadura/program-rapadura.md#invariants). As que mais aparecem no código:

- **INV-1:** todo Indício carrega a versão da Regra e os registros-fonte.
- **INV-2/INV-3:** Indício sem Decisão de revisão aparece como "não verificado", e nunca como prova de crime.
- **INV-4:** vínculo só por sobrenome igual fica fora do perfil público.
- **INV-6:** dado pessoal só aparece em superfície pública quando é evidência citada ou identificação do mandato (nome parlamentar, partido e UF).
- **INV-7:** nenhuma credencial no repositório. Nunca leia nem versione `.env*`; use `.env.example`.
- **INV-8:** a ingestão nunca sobrescreve uma Coleta gravada (gravação condicional no S3).
- **INV-9:** só ferramentas open source e fontes públicas gratuitas.

## Layout e stack

- Monorepo (AD-13): `contracts/{proto,python,ts}`, `services/{ingestion,intelligence,web}`. Um `uv.lock` por projeto Python; workspace pnpm para o TypeScript.
- Node 26, pnpm 12, Python 3.15 (o `intelligence` fica no 3.14 até o dbt suportar o 3.15), dbt-duckdb, Postgres 19.
- Contratos mudam primeiro em `contracts/proto`; `buf breaking` contra `main` precisa passar.

## Comandos

Sempre pelo `just`, que é o que o CI roda:

```sh
just setup              # tudo + hooks de git
just test               # sobe o S3 local (VersityGW) e roda tudo
just lint
just <projeto>::ci      # exatamente o job de CI de um projeto: contracts, ingestion, intelligence, web
```

Antes de dizer que terminou, rode o `just <projeto>::ci` do que você mexeu e mostre o resultado.

## Testes

Guia completo em [docs/testing.md](docs/testing.md). O essencial:

- Python: use as fixtures do plugin `rapadura` (`contracts/python/rapadura_testing/`): `rng`, `fixed_clock`, `hex_source`, `s3_bucket` e as demais. Nada de `datetime.now()`, `uuid4()` ou aleatoriedade sem semente nos testes.
- Web: importe `test` e `expect` de `tests/support/merged-fixtures.ts` (playwright-utils), nunca direto de `@playwright/test`.
- Proibido: `.only`, espera fixa (`waitForTimeout`, `sleep`), asserção tautológica, pular teste sem motivo e dono (`TODO(E0x)`).
- Cobertura mínima de 80% de linha; não baixe o gate para passar.
- Toda história traz o teste que prova o critério de aceite.

## Git

- Conventional Commits em inglês: `feat(ingestion): …`, `fix(web)!: …`. Tipos e escopos em [docs/ci.md](docs/ci.md#commits-semânticos).
- Trabalhe em branch; o merge é squash e o título do PR vira o commit.
- Nunca edite à mão versão, `CHANGELOG.md` ou `.release-please-manifest.json`: quem cuida disso é o release-please.
- Não mexa em conteúdo vendorizado (`.agents/`, `.claude/skills/`, `_bmad/`) fora de uma atualização do BMAD.

## Planejamento (BMAD)

O planejamento vive em `_bmad-output/` e segue o método BMAD (skills em `.claude/skills/`). Antes de implementar uma história, leia o ticket e a arquitetura da iniciativa. Divergência entre código e arquitetura se registra no ticket, não se resolve em silêncio.
