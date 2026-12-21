# Rapadura

![Rapadura é doce, mas não dá mole.](assets/brand/banner.svg)

Qualquer brasileiro digita o nome de um político, de presidente a vereador, e vê os fatos e indícios que os dados públicos mostram, **com fonte** e com o rótulo de revisão humana. Indício não é culpa: é algo a checar. Indícios confirmados só viram denúncia depois de aprovação humana.

Rapadura é a segunda versão da [Serenata de Amor](https://serenata.ai/), construída só com ferramentas open source e fontes públicas gratuitas.

> **Estado:** Onda 0 (fundação). O repositório tem o esqueleto, o framework de testes e o CI; ainda não há código de produto. Veja o [roadmap](_bmad-output/program-serenata-v2/roadmap.md).

## Como funciona

```
fontes públicas ──► ingestion ──► raw imutável (S3) ──► intelligence (dbt + DuckDB) ──► web
                    (coleta)                            (regras → indícios)          (perfil + revisão)
```

| Pasta | O que é |
| --- | --- |
| `contracts/` | Schemas em proto (buf) e o protocolo de pacotes compartilhado, em Python e TypeScript |
| `services/ingestion/` | Coleta das fontes públicas para o armazenamento raw, que nunca é sobrescrito |
| `services/intelligence/` | Modelos dbt sobre DuckDB: trusted, regras e refined; cada indício carrega fonte e versão da regra |
| `services/web/` | Perfil público e fila de revisão humana |
| `infra/` | Serviços locais de teste (S3 compatível e Postgres) |
| `fixtures/` | Recortes pequenos de dados reais para os testes |
| `docs/` | Guias de testes e CI |
| `assets/brand/` | [Identidade visual](assets/brand/README.md): logo, mascote, favicon e paleta |
| `_bmad-output/` | Planejamento: PRD, arquitetura, tickets e test design |

## Começando

Pré-requisitos: [Node 26](https://nodejs.org/) (`nvm use`), [pnpm 12](https://pnpm.io/), [uv](https://docs.astral.sh/uv/), [just](https://just.systems/), Docker, [pre-commit](https://pre-commit.com/).

```sh
just setup          # dependências de todos os projetos + hooks de git
just test           # sobe o S3 local e roda todas as suítes
just lint
just services-down  # derruba os serviços locais de teste
```

Cada projeto tem o próprio `justfile` (`just contracts::test`, `just web::test-e2e` e assim por diante). Os detalhes estão em [docs/testing.md](docs/testing.md) e [docs/ci.md](docs/ci.md).

## Contribuindo

Commits seguem o [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/) em inglês, e cada componente tem versão própria via release-please. Leia o [CONTRIBUTING.md](CONTRIBUTING.md).

Nunca versione credenciais, `.env` ou dados: o gitleaks bloqueia no commit e no CI.

## Documentos de referência

- [Programa e invariantes](_bmad-output/program-serenata-v2/program-serenata-v2.md)
- [PRD do programa](_bmad-output/program-serenata-v2/prd-program-serenata-v2/prd-program-serenata-v2.md)
- [Arquitetura enterprise](_bmad-output/program-serenata-v2/arch-enterprise-serenata-v2/arch-enterprise-serenata-v2.md)
- [Arquitetura da plataforma de dados (INIT-01)](_bmad-output/program-serenata-v2/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md)
