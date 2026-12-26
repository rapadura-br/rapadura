---
title: 'O perfil mostra a publicação completa da CEAP'
type: feature
ticket: '3'
created: '2026-12-26'
status: built
baseline_revision: '44a1627'
route: full
risk: high
---

# Plano: o perfil mostra a publicação completa da CEAP

**Requisitos:** E03-REQ-19 a E03-REQ-26. **Desenho:** AD-32 a AD-36 e AD-39 a AD-41 do E03; AD-14, AD-15 e AD-30 da fundação.

A história saiu em dois PRs, como pede a AD-36. O primeiro (#55, contracts 0.4.0 e intelligence 0.3.1) fez o leitor Python aceitar campos novos dentro de `Evidence`. O segundo traz os campos e a carga.

## Tarefas

- [x] `contracts/proto/rapadura/publication/v1/` -- campos `optional` da D1 -- E03-REQ-25
- [x] `services/intelligence/dbt/` -- todo deputado com cadastro, citação montada na própria despesa, filtros de dado pessoal -- E03-REQ-24, 25, 26
- [x] `contracts/ts/` -- leitor confere mensagens, caminhos, tamanho e a regra aditiva dentro de structs -- E03-REQ-20, 25
- [x] `services/web/drizzle/`, `app/server/db/`, `app/server/jobs/`, `scripts/load-publication.ts` -- carga em uma transação -- E03-REQ-19 a 24
- [x] `services/web/app/` -- nome, partido, UF e dados da despesa citada -- E03-REQ-25, 26
- [x] `contracts/testdata/publications/` -- publicações do lado Python lidas pelo web -- P0-001, P0-003, P0-010

## Decisões de implementação

- **Microempreendedor individual.** O CNPJ de MEI costuma trazer o CPF do dono na razão social. Um nome com 11 dígitos seguidos, com ou sem separador, é omitido inteiro. Isso completa a D1 e a INV-6.
- **Citação sem junção.** Os dados da despesa entram na evidência a partir da mesma linha que a Regra avaliou, nunca por uma busca posterior. O teste `evidence_fields` compara de novo com a Coleta.
- **Partido e UF.** Valor vazio não conta como valor. Dois valores diferentes omitem só aquele campo.
- **O que a carga recusa e o que ela retém.** Linha que quebra o contrato (id repetido ou inválido, deputado desconhecido, versão menor que 1) recusa o pacote. Indício ligado só pelo sobrenome ou sem origem completa é válido no contrato, mas fica fora do banco e entra na contagem `withheld`.
- **Filtros em três pontos.** O produtor, a carga e a resposta filtram nome de pessoa e link. O banco ainda recusa nome sem CNPJ e link de outro endereço.
- **Schema no TypeScript.** As mensagens vêm do descriptor set, como no Python, porque o Node não carrega o `enum` do código gerado. O DuckDB lê o rodapé do Parquet, e `contracts/ts` continua sem dependência de Parquet.
- **Valor do documento** é `bigint` do banco até a tela, sem passar por ponto flutuante.
- **CI.** Os testes de API passam a rodar o comando real de carga, e por isso os jobs do Playwright geram os contratos antes.

## Verificação

- `just contracts::ci`, `just intelligence::ci`, `just web::ci`, `just web::test-api`, `just web::test-e2e`
- Cadeia completa com a fixture sintética: ingestão, inteligência, carga e página.
- Ainda não rodado com a CEAP real completa.
