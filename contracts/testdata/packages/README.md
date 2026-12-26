# contracts/testdata/packages

Pacotes-exemplo compartilhados pelas bibliotecas de protocolo Python e TypeScript (AD-15, R-003, P0-001). As duas linguagens leem os mesmos pacotes e precisam resolver o mesmo run.

Cada diretório é uma raiz de armazenamento com o dataset `ingestion/collections_ceap/v1`. Todo caso tem um run antigo e bom (`…-a1b2`) e um run mais novo (`…-c3d4`). As linhas são fictícias.

| Caso | O que há nele | O leitor deve |
| --- | --- | --- |
| `valid/` | `_LATEST` aponta para o run novo, completo | Resolver o run novo |
| `run-without-manifest/` | O run novo não tem `_manifest.json`; `_LATEST` aponta para o antigo | Ignorar o run novo |
| `failed-before-latest/` | O run novo está completo, mas `_LATEST` ainda aponta para o antigo | Resolver o run antigo |
| `bad-hash/` | `_LATEST` aponta para o run novo, com um Parquet legível, do mesmo tamanho e número de linhas, mas de hash diferente do manifesto | Recusar, sem voltar ao antigo |
| `latest-without-manifest/` | `_LATEST` aponta para o run novo, sem `_manifest.json` | Recusar, sem voltar ao antigo |

`expected.json` traz o mesmo resultado em forma legível por máquina: `runId` e `manifestSha256` do run resolvido, ou `error: "integrity"`. Os testes das duas linguagens leem esse arquivo.

Os pacotes de decisões que o web grava ficam em `../web_review_decisions/`. O teste do web confere que ainda grava igual, e o de `contracts/python` confere que o leitor Python os aceita. Para refazer, a partir de `services/web`: `node tests/support/decision-samples.ts`.

As publicações que o carregador do web lê ficam em `../publications/`: pacotes bons, vazios, antigos, com campos futuros, com dados que não podem aparecer e com defeitos. O teste de `contracts/python` confere que o contrato atual e o anterior leem o que devem, e o do web, que a carga aceita ou recusa cada um. Para refazer, a partir de `contracts/python`: `uv run python -m rapadura_testing.sample_publications ../testdata/publications`.

Os arquivos são comparados por hash, byte a byte: não edite à mão. Para refazer, a partir de `contracts/python`:

```sh
uv run python -m rapadura_testing.sample_packages ../testdata/packages
```
