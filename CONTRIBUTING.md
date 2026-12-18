# Contribuindo com o Rapadura

1. **Setup:** `just setup` instala as dependências e os hooks de `pre-commit` e `commit-msg`. Detalhes em [docs/testing.md](docs/testing.md).
2. **Testes:** `just test` antes de abrir o PR. O CI roda os mesmos comandos.
3. **Commits:** [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/) em inglês, por exemplo `feat(ingestion): write the collections_ceap package`. O hook `commit-msg` e o check do título do PR conferem.
4. **PR:** squash merge; o título do PR vira o commit em `main` e decide a próxima versão do componente.
5. **Releases:** automáticos pelo release-please, um por componente (`contracts`, `ingestion`, `intelligence`, `web`). Veja [docs/ci.md](docs/ci.md).

Nunca versione `.env`, dados ou credenciais (INV-7). O gitleaks bloqueia no commit e no CI.
