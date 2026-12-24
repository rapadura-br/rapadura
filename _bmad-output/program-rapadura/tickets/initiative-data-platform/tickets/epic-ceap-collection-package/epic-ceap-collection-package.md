---
type: epic
title: "Uma Coleta da CEAP vira pacote"
parent: initiative-data-platform
covers: [INIT-01]
okrs: [OKR-1, OKR-2, OKR-3]
invariants: [INV-6, INV-7, INV-8, INV-9, INV-10, INV-11, INV-13]
sources:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md
  - _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
  - _bmad-output/test-artifacts/test-design/rapadura-handoff.md
companions:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/test-artifacts/test-design/test-design-qa.md
after: []
refined: true
risk: high
---

# Uma Coleta da CEAP vira pacote

## Description

O repositório nasce com os três serviços, `contracts/` em proto3 com buf e CI por serviço, e o serviço de ingestão grava uma Coleta da CEAP como pacote `collections` versionado.

## Outcome

O autor roda o job de ingestão e vê a Coleta da CEAP gravada como pacote com raw imutável, manifesto e `_LATEST`.

## OKRs

Habilitador: a Onda 0 move todos os OKRs só indiretamente (PRD, INIT-01).

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Stories |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Denúncias protocoladas que abriram procedimento | 0 | 1 | 5 | 20 | Protocolo no órgão | habilitador |
| OKR-2 | Pessoas únicas que abriram um perfil na campanha | 0 | 10 mil | 100 mil | 1 milhão | OQ-8 | habilitador |
| OKR-3 | Matérias que citam um achado | 0 | 1 | 5 veículos | Pauta recorrente | Clipping manual | habilitador |

## Invariants

- **INV-6 — Dado pessoal só como evidência:** SE um dado pessoal não é evidência citada de um Indício nem identificação pública do mandato (nome parlamentar, partido e UF), ENTÃO o programa deve manter esse dado fora de toda superfície pública.
- **INV-7 — Sem credenciais:** O repositório público não deve conter credenciais.
- **INV-8 — Raw imutável:** O serviço de ingestão nunca deve sobrescrever uma Coleta já gravada.
- **INV-9 — Só open source:** O programa deve depender só de ferramentas open source e de fontes públicas gratuitas.
- **INV-10 — Serviços independentes:** Cada serviço deve ser implantável sem implantar os outros serviços.
- **INV-11 — Contratos entre serviços:** Cada serviço deve trocar dados com outro serviço só por um contrato versionado.
- **INV-13 — Código em inglês:** Todo código, identificador e mensagem de commit deve estar em inglês.

## Requirements

- **E01-REQ-01 — Coleta dos últimos 4 anos:** QUANDO o job de ingestão roda, o serviço de ingestão deve baixar do portal da Câmara os arquivos da CEAP dos últimos 4 anos.
- **E01-REQ-02 — Raw por conteúdo:** O serviço de ingestão deve gravar cada arquivo original em `rapadura-raw/ceap/<sha256>.csv`, com o CSV extraído do zip; um ano com o mesmo conteúdo do último pacote reaproveita o arquivo já guardado (AD-16, AD-25).
- **E01-REQ-03 — Raw imutável:** SE a chave raw já existe, ENTÃO o serviço de ingestão deve manter os bytes originais, em `file://` e em S3 (AD-16, P0-004).
- **E01-REQ-04 — Pacote da Coleta:** QUANDO a Coleta termina, o serviço de ingestão deve gravar o pacote `collections_ceap/v1/<run_id>/` (AD-15).
- **E01-REQ-05 — Ordem de escrita:** O produtor deve gravar todos os Parquet, depois `_manifest.json`, depois `_LATEST` contendo só o run id (AD-15).
- **E01-REQ-06 — Run id:** A biblioteca de protocolo deve formar o run id com o início em UTC e 4 hex, por relógio e gerador injetáveis (AD-15, B-1).
- **E01-REQ-07 — Manifesto:** O produtor deve gravar `_manifest.json` como `rapadura.package.v1.Manifest`, com todos os campos do arch-epic, seção Story seam contracts (AD-15).
- **E01-REQ-08 — Origem:** O pacote `collections_ceap` deve listar as chaves raw e as URLs de origem da Coleta (AD-16, P1-012).
- **E01-REQ-09 — Dinheiro em centavos:** O serviço de ingestão deve converter em `int64` centavos, sem perda, valores com ponto decimal de até duas casas, negativos ou vazios, com o sinal da fonte (AD-28, P1-011).
- **E01-REQ-10 — Schema do contrato:** O produtor deve gravar cada Parquet com o schema Arrow derivado do descriptor set pelo mapa de tipos fixo (AD-14, P0-003).
- **E01-REQ-11 — Run sem manifesto:** SE uma pasta de run não tem `_manifest.json`, ENTÃO o leitor de pacote deve ignorar esse run (P0-001).
- **E01-REQ-12 — Falha antes do `_LATEST`:** SE o produtor falha antes de gravar `_LATEST`, ENTÃO o leitor de pacote deve continuar resolvendo o run anterior (P0-001).
- **E01-REQ-13 — Hash divergente:** SE o hash de um arquivo difere do manifesto, ENTÃO o leitor de pacote deve recusar o pacote (P0-001).
- **E01-REQ-14 — Nada mudou:** SE nenhum ano da fonte mudou de conteúdo desde o último manifesto, mesmo com as linhas em outra ordem, ENTÃO o job deve sair com código 0 sem gravar pacote (AD-18, P1-002).
- **E01-REQ-15 — Arquivo novo:** QUANDO um arquivo da fonte muda, o job deve gravar um run id novo sem alterar os runs anteriores (INV-8, P1-012).
- **E01-REQ-16 — Formato mudou:** SE o arquivo da CEAP muda de colunas, codificação ou sentido do valor líquido, ENTÃO o job deve registrar `schema_mismatch`, sair com 1 e manter o `_LATEST` (P1-008).
- **E01-REQ-17 — Leitura em duas linguagens:** As bibliotecas de protocolo em Python e TypeScript devem resolver o mesmo run dos mesmos pacotes de exemplo (P0-001).
- **E01-REQ-18 — Contrato quebrado no CI:** QUANDO um PR muda `contracts/`, o CI deve rodar os workflows de todos os serviços e falhar se `buf breaking` acusar incompatibilidade (B-4, P1-007).
- **E01-REQ-19 — Logs com run id:** O job de ingestão deve registrar logs JSON por linha com `run_id` (Consistency conventions).
- **E01-REQ-20 — Imagem da ingestão:** O CI deve construir a imagem `ghcr.io/rapadura-br/ingestion:<git-sha>` a cada mudança em `services/ingestion` (AD-23, AD-24).
- **E01-REQ-21 — Dinheiro fora do formato:** SE um valor de dinheiro da CEAP foge do formato aceito, ENTÃO o job deve registrar `schema_mismatch`, sair com 1 e manter o `_LATEST` (AD-28).
- **E01-REQ-22 — Dado pessoal fora do pacote:** O pacote `collections_ceap` não deve conter as colunas `cpf` e `txtPassageiro` da fonte (AD-27, INV-6).
- **E01-REQ-23 — Primeira rodada:** SE não existe pacote anterior, ENTÃO o job deve coletar e gravar o primeiro pacote (AD-18).

## Done when

- O job de ingestão grava um pacote `collections_ceap/v1/<run_id>/` dos últimos 4 anos da CEAP, com `_manifest.json` e `_LATEST` escrito por último (AD-15, AD-16).
- Rodar o job de novo sem arquivo novo sai com 0 e não grava pacote; um arquivo novo gera um run id novo e não altera a Coleta já gravada (AD-18, INV-8).
- O CI roda só o workflow da pasta alterada, exceto em `contracts/`, que roda os de todos os serviços; executa `buf breaking` e o scanner de segredos, e um PR de prova que quebra `contracts/` fica vermelho em todos os consumidores (AD-24, INV-7, B-4).
- O teste de contrato confirma que o Parquet gravado bate com a mensagem proto do `collections_ceap` (AD-14).
- P0-001, P0-003, P0-004, P0-008, P1-002, P1-007, P1-008, P1-011 e P1-012 do test design estão verdes, e B-1, B-2 e B-4 estão resolvidos.

## Boundaries

- Non-goal: regras de negócio sobre os dados; a ingestão só coleta (contrato `collections_ceap`).
- Non-goal: CEAPS do Senado e outras fontes (INIT-02 em diante).
- Non-goal: anos da CEAP anteriores aos últimos 4 (Parked, abaixo).
- Touch point: `contracts/` — define o primeiro contrato; os épicos 2 e 3 acrescentam os seus.

## References

- arch-epic — _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md, AD-25 a AD-30, Story seam contracts
- parent — _bmad-output/program-rapadura/tickets/initiative-data-platform/initiative-data-platform.md
- arch-spine — _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md, AD-13 a AD-16, AD-18, AD-23, AD-24
- test-design — _bmad-output/test-artifacts/test-design/test-design-qa.md, P0-001, P0-003, P0-004, P0-008, P1-002, P1-007, P1-008, P1-011, P1-012
- test-handoff — _bmad-output/test-artifacts/test-design/rapadura-handoff.md, Quality Gates
- arch-enterprise — _bmad-output/program-rapadura/arch-enterprise-rapadura/arch-enterprise-rapadura.md
- prd-program — _bmad-output/program-rapadura/prd-program-rapadura/prd-program-rapadura.md, section Rollout and integration strategy

## Notes

- Decision (2026-12-18): a Coleta da Onda 0 baixa os últimos 4 anos da CEAP; os demais anos vêm depois (autor).
- Assumption: "últimos 4 anos" conta o ano corrente, ou seja, 2023 a 2026 em 2026-12-18.
- Parked: OKR-1, OKR-2, OKR-3 não têm medida neste épico, que é habilitador da Onda 0 (PRD, INIT-01); nenhuma história os mede.
- Parked: anos da CEAP anteriores aos últimos 4 (desde 2008); voltam depois da Onda 0.
- Decision (2026-12-18): o "pronto" segue a AD-18: sem arquivo novo o job não grava pacote. Substitui o "pronto" anterior, que pedia um run id novo a cada rodada (autor).
- Decision (2026-12-18): o projeto usa as versões estáveis mais novas: Python 3.15 (o `intelligence` fica no 3.14 até o dbt suportar o 3.15), Node 26, pnpm 12, Postgres 19, dbt-duckdb 1.12 (autor).
- Source conflict: a Stack do arch-spine fixa Python 3.14, Postgres 18 e dbt-duckdb 1.9, e a AD-23 usa `python:3.14-slim`; o código segue a decisão acima. Correção: Winston atualiza o arch-spine.
- Decision (2026-12-18): os campos do `collections_ceap` e do `Manifest` se fecham com o Winston (`arch-epic`) antes de fatiar as histórias (autor).
- Decision (2026-12-18): o `arch-epic` do Winston fechou os campos do `collections_ceap` e do `Manifest`; o REQ-09 segue a AD-28, e o REQ-21 e o REQ-22 vêm da AD-28 e da AD-27 (autor).
- Source conflict: o P1-011 do test design ainda pede vírgula decimal e milhar, que a AD-28 recusa. Correção: Murat troca os casos pelo formato real.
- Decision (2026-12-18): o Murat trocou os casos do P1-011 pelo formato real e pela recusa da AD-28; o conflito acima está resolvido.
- Decision (2026-12-21): a chave de registro (AD-26) deixa `cpf` e `txtPassageiro` fora do hash, para que ninguém descubra o CPF por tentativa (autor).
- Decision (2026-12-21): a fixture da CEAP troca CPFs e nomes de pessoas físicas por valores fictícios (autor).
- Decision (2026-12-22): a Câmara mudou o formato do dinheiro, o sinal do líquido e a ordem das linhas, e deixou legislaturas vazias. O autor aprovou a nova redação das AD-25, AD-26, AD-28, AD-29 e AD-30: chave de 11 colunas, hash de conteúdo, checagem do sinal por subcota e legislatura anulável.
- Decision (2026-12-21): na virada do ano, o job segue sozinho com os 4 anos já publicados enquanto a Câmara não publica o ano novo (AD-31, autor). É a exceção ao `download_failed` da história 2.
- Source conflict: o test design (arquitetura) chama de `nothing_to_do` o evento que o arch-epic e o código chamam de `nothing_changed`; vale `nothing_changed`. Correção: Murat ajusta o test design.
- Decision (2026-12-22): o Murat trocou `nothing_to_do` por `nothing_changed` no test design; o conflito acima está resolvido.
- Decision (2026-12-21): os pacotes de exemplo passam a ser cinco, com `latest-without-manifest/` (autor).
- Decision (2026-12-18): três histórias em ordem 1→2→3, todas no mesmo caminho de código (`contracts/python` e `services/ingestion`): (1) a Coleta da CEAP vira pacote; (2) a Coleta resiste a falha, repetição e mudança de formato; (3) o TypeScript lê o mesmo pacote e o CI barra contrato quebrado. Escolha da Sofia, aceita pelo autor ao delegar a cadeia de agentes.
- Decision (2026-12-18): a história 1 leva `plan_checkpoint` porque cria o contrato, a biblioteca de protocolo e o job ao mesmo tempo (Sofia).
