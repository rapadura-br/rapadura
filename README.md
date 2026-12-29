# Rapadura

![Rapadura é doce, mas não dá mole.](assets/brand/banner.svg)

[![CI](https://github.com/rapadura-br/rapadura/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rapadura-br/rapadura/actions/workflows/ci.yml)
[![Security](https://github.com/rapadura-br/rapadura/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/rapadura-br/rapadura/actions/workflows/security.yml)

## Sobre o projeto

O Rapadura é inspirado na [Operação Serenata de Amor](https://serenata.ai/). A proposta é que qualquer pessoa possa buscar um político pelo nome, de presidente a vereador, e consultar fatos e indícios com as fontes e o resultado da revisão humana. O projeto usa apenas ferramentas de código aberto e fontes públicas gratuitas.

**Um indício é algo a verificar.** Ele aparece como **não verificado** até que alguém o revise. Um indício, por si só, não comprova crime. Mesmo após a confirmação, uma denúncia exige aprovação humana.

## Estado atual

A **Onda 0 (fundação)** está em andamento. A primeira fonte é a Cota para o Exercício da Atividade Parlamentar (CEAP) da Câmara dos Deputados.

- A ingestão grava cada coleta em um pacote versionado no S3, sem sobrescrever coletas anteriores.
- Os contratos permitem ler os pacotes em Python e TypeScript.
- A inteligência gera um indício quando os dígitos verificadores do CPF ou CNPJ do fornecedor não conferem. Se uma nova execução falhar, a última publicação válida continua disponível.

- O site mostra o perfil público com os indícios publicados e tem a área de revisão.
- O `just run-pipeline` leva a coleta até o perfil, com um comando só.

Para concluir a onda, faltam a execução agendada do fluxo completo e o ensaio de implantação.

## Arquitetura

Cada indício identifica a versão da regra que o gerou e os registros de origem. No fluxo previsto, o perfil exibe o estado da revisão e permite consultar a evidência.

```mermaid
flowchart TD
    fontes["Fontes públicas"] --> coleta["Coleta"]
    coleta --> dados["Armazenamento imutável no S3"]
    dados --> inteligencia["Inteligência · aplicação das regras"]
    inteligencia --> indicios["Indícios com fontes e versão da regra"]
    indicios --> perfil["Perfil público"]
    indicios --> revisao["Revisão humana"]
    revisao -->|Decisão| perfil
    contratos["Contratos de dados"] -.-> coleta
    contratos -.-> inteligencia
    contratos -.-> perfil
```

## Stack

| Componente | Tecnologias | Função |
| --- | --- | --- |
| [Contratos](contracts/) | Protobuf, Buf, Python e TypeScript | Definir os formatos e o protocolo dos pacotes |
| [Ingestão](services/ingestion/) | Python 3.15 e S3 | Coletar e preservar os dados de origem |
| [Inteligência](services/intelligence/) | Python 3.14, dbt e DuckDB | Preparar os dados, aplicar regras e publicar indícios |
| [Web](services/web/) | Node.js 26, TypeScript, Vitest e Playwright | Perfil público e área de revisão |
| [Infraestrutura local](infra/) | Docker Compose, VersityGW e PostgreSQL 19 | Simular o S3 e fornecer um banco de dados para testes |

## Roadmap

| Onda | Objetivo |
| --- | --- |
| 0 · Fundação | Integrar coleta, geração de indícios, revisão e perfil público |
| 1 · Mandato federal | Cobrir todos os parlamentares federais e medir a precisão dos indícios |
| 2 · Eleitoral | Criar perfis de candidatos a todos os cargos |
| 3 · Dinheiro e empresas | Estimar a probabilidade de vínculos e aplicar regras a empresas |
| 4 · Responsabilização | Protocolar a primeira denúncia com aprovação humana |
| 5 · Estadual | Ampliar a cobertura para a esfera estadual |
| 6 · Municipal | Ampliar a cobertura para a esfera municipal |

O [planejamento completo](_bmad-output/program-rapadura/roadmap.md) detalha as iniciativas, os critérios para avançar e as etapas anteriores ao lançamento público.

## Desenvolvimento local

Instale [Node 26](https://nodejs.org/) (`nvm use`), [pnpm 12](https://pnpm.io/), [uv](https://docs.astral.sh/uv/), [just](https://just.systems/), Docker e [pre-commit](https://pre-commit.com/).

```sh
just setup          # dependências de todos os projetos + hooks de git
export RAPADURA_TEST_S3_ENDPOINT=http://localhost:7070  # habilita os testes de S3
just test           # sobe o S3 local e roda a suíte padrão
just lint           # verifica o código de todos os projetos
just services-down  # encerra os serviços de teste e remove os volumes
```

Para testar um projeto isoladamente, use o respectivo `justfile`. Por exemplo, `just contracts::test` executa os testes dos contratos e `just web::test-e2e` roda os testes de ponta a ponta da aplicação web.

### Rodar o fluxo local

O `just run-pipeline` roda a ingestão, a inteligência, a carga do perfil e o envio das decisões, nessa ordem, e para no primeiro erro. O `just run-pipeline-fixture` faz o mesmo com a [amostra da CEAP](fixtures/ceap/), sem acessar o site da Câmara. Os valores abaixo são só para uso local, no Postgres descartável dos testes:

```sh
just web::postgres
docker compose -f infra/compose.test.yaml exec postgres psql -U rapadura -d postgres \
  -c "create role rapadura_web login password 'rapadura-test-only'" \
  -c "create role rapadura_jobs login password 'rapadura-test-only'" \
  -c "create database rapadura_local"   # os papéis podem já existir, se você rodou os testes do web

export RAPADURA_STORAGE_URI=file://./.data
export RAPADURA_DATABASE_OWNER_URL=postgres://rapadura:rapadura-test-only@localhost:5433/rapadura_local
export RAPADURA_DATABASE_JOBS_URL=postgres://rapadura_jobs:rapadura-test-only@localhost:5433/rapadura_local
export RAPADURA_DATABASE_URL=postgres://rapadura_web:rapadura-test-only@localhost:5433/rapadura_local
export RAPADURA_PUBLIC_URL=http://localhost:3000
export RAPADURA_AUTH_SECRET="$(openssl rand -base64 32)"

just web::migrate
just run-pipeline-fixture
just web::start   # abra http://localhost:3000/politicos/camara:001
```

Para coletar os dados reais, use `just run-pipeline`, com outra pasta em `RAPADURA_STORAGE_URI`. Ele baixa quatro anos da CEAP. Como o banco de testes fica em memória, `just services-down` apaga tudo o que foi carregado; os pacotes continuam em `.data/`.

Consulte o [guia de testes](docs/testing.md), as [amostras de dados](fixtures/) e a [documentação de integração contínua](docs/ci.md).

## Como contribuir

Leia o [guia de contribuição](CONTRIBUTING.md). Escreva as mensagens de commit e os títulos de PR em inglês, seguindo o padrão [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/). O release-please gerencia a versão de cada componente.

Nunca versione credenciais, arquivos `.env` ou dados pessoais. O Gitleaks verifica segredos nos commits e na integração contínua.

## Documentos de referência

- [Identidade visual](assets/brand/README.md)
- [Programa e invariantes](_bmad-output/program-rapadura/program-rapadura.md)
- [PRD do programa](_bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md)
- [Arquitetura geral](_bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md)
- [Arquitetura da plataforma de dados (INIT-01)](_bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md)
