---
type: epic
title: "Empresas ligadas cobram do mesmo deputado"
parent: initiative-companies-and-links
covers: [INIT-04]
okrs: [OKR-1, OKR-3]
invariants: [INV-1, INV-2, INV-3, INV-4, INV-6, INV-8, INV-9, INV-10, INV-11, INV-13]
sources:
  - _bmad-output/program-rapadura/tickets/initiative-companies-and-links/initiative-companies-and-links.md
  - _bmad-output/program-rapadura/tickets/initiative-mandate-spending/initiative-mandate-spending.md
companions:
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/arch-spine-data-platform/arch-spine-data-platform.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-ceap-collection-package/arch-epic-ceap-collection-package/arch-epic-ceap-collection-package.md
  - _bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile.md
after: []
refined: false
risk: high
---

# Empresas ligadas cobram do mesmo deputado

**Estado: proposta, à espera da aprovação do autor.** Nada foi construído.

## Description

A ingestão guarda o quadro de sócios, publicado pela Receita, só das empresas que aparecem na CEAP. A inteligência cruza os dois pacotes e aponta quando empresas diferentes, com um sócio em comum, cobram do mesmo deputado nos mesmos meses.

## Outcome

O revisor abre um único Indício por grupo de empresas, com todas as despesas do grupo, e decide. O perfil mostra o grupo como "não verificado" até a decisão.

## Por que esta Regra

Medida em 2026-12-28 na CEAP de 2023 a 2026, com o quadro de sócios de dezembro de 2026. A amostra tem os 2.515 fornecedores com R$ 50 mil ou mais em escritório, consultoria, divulgação, segurança, locação de veículos e cursos. A Regra vai olhar todos os fornecedores, então o número real pode ser maior.

| Critério | Pares de empresas | Deputados | Total pago |
| --- | ---: | ---: | ---: |
| Até 10 deputados por empresa, 1 mês em comum | 21 | 18 | R$ 6,4 milhões |
| **Até 10 deputados por empresa, 2 meses em comum (proposto)** | **14** | **12** | **R$ 4,7 milhões** |
| Até 10 deputados por empresa, 3 meses em comum | 12 | 10 | R$ 4,4 milhões |
| Sem limite de deputados, 2 meses em comum | 19 | 17 | R$ 5,7 milhões |

O limite de 10 deputados tira grupos comerciais que atendem muitos gabinetes. Exigir sócio, e não diretor, tira grandes locadoras com mais de um CNPJ. Endereço igual ficou de fora: une empresas que só dividem o mesmo prédio ou condomínio.

**O que o Indício não diz.** Duas empresas do mesmo dono podem prestar serviços diferentes e legítimos. O Indício é um ponto de partida para o revisor, nunca prova de irregularidade (INV-3).

## Requirements

### Entrada dos sócios

- **LS-REQ-01 — Fonte oficial:** O job deve ler os arquivos `Socios0.zip` a `Socios9.zip` do mês mais recente no compartilhamento público da Receita (`arquivos.receitafederal.gov.br`, pasta `Dados/Cadastros/CNPJ/<AAAA-MM>`).
- **LS-REQ-02 — Recorte:** O job deve guardar só as linhas cuja raiz de CNPJ (8 primeiros dígitos) aparece no `_LATEST` de `collections_ceap`.
- **LS-REQ-03 — Origem do recorte:** O job deve registrar, por arquivo original, URL, mês, tamanho, `ETag` e SHA-256, além da chave do recorte guardado.
- **LS-REQ-04 — Mês repetido:** SE o mês e as raízes da CEAP não mudaram, ENTÃO o job deve sair com 0 sem baixar nem gravar pacote.
- **LS-REQ-05 — Mês incompleto:** SE faltar um dos dez arquivos, ou um deles não corresponder ao tamanho publicado, ENTÃO o job deve sair com 1 e manter o último `_LATEST`.
- **LS-REQ-06 — Disco e memória:** O job deve processar um arquivo por vez, sem carregar um arquivo inteiro na memória, e apagar o original depois do recorte.
- **LS-REQ-07 — Minimização:** O pacote deve trazer raiz do CNPJ, qualificação, data de entrada e uma chave opaca do sócio. O pacote não deve trazer nome, documento mascarado, representante legal nem faixa etária.

### Regra

- **LS-REQ-08 — Sócio em comum:** A Regra `ceap_linked_suppliers` deve ligar duas empresas de raízes diferentes QUANDO as duas têm a mesma chave de sócio com qualificação de sócio.
- **LS-REQ-09 — Mesmo período:** A Regra deve exigir pelo menos 2 meses em que as duas cobraram do mesmo deputado, contados a partir da entrada do sócio em ambas.
- **LS-REQ-10 — Grupo comercial:** SE uma das empresas atende mais de 10 deputados, ENTÃO a Regra deve ignorar o par.
- **LS-REQ-11 — Um Indício por grupo:** QUANDO vários pares se encostam, a Regra deve gerar um só Indício por deputado e grupo de empresas.
- **LS-REQ-12 — Evidência:** O Indício deve citar todas as despesas do grupo com o deputado e os registros de sócio que ligam as empresas (INV-1).
- **LS-REQ-13 — Identidade estável:** QUANDO chega uma nota nova de uma empresa que já está no grupo, o id do Indício deve permanecer igual. QUANDO entra uma empresa nova, o id deve mudar e pedir outra revisão.
- **LS-REQ-14 — Duas Regras:** A publicação deve unir as Regras por nome e conferir a versão de cada uma.

### Revisão e perfil

- **LS-REQ-15 — Texto público:** O perfil deve dizer quais empresas do grupo cobraram, quanto cada uma cobrou e que elas "têm sócio em comum", com o selo "não verificado" até a decisão.
- **LS-REQ-16 — Sem nome de sócio:** O nome do sócio não deve entrar na publicação, no Postgres do web, no HTML nem nos logs (INV-6).
- **LS-REQ-17 — Conferência:** A tela de revisão deve mostrar o CNPJ de cada empresa e o link da consulta oficial da Receita, onde o revisor vê os sócios.
- **LS-REQ-18 — Grupo grande:** A revisão e o perfil devem continuar legíveis com pelo menos 100 despesas no mesmo Indício.

## Decisões de arquitetura propostas

- **Recorte no lugar do arquivo inteiro (exceção ao AD-16).** Os dez arquivos de sócios somam 703 MB por mês, com pessoas que não têm relação com a CEAP. Guardar só o recorte evita manter esses dados. **Custo:** se a Receita apagar o mês, o original não pode ser baixado de novo; ficam o hash e o recorte.
- **Chave opaca do sócio.** HMAC-SHA-256 de nome mais documento mascarado, com um segredo do ambiente. Hash simples não serve: quem tem a base pública descobriria o nome por tentativa. **Custo:** trocar o segredo muda as chaves, mas não muda o id do Indício, que não depende delas.
- **Identidade separada da evidência (muda o AD-19).** Hoje o id usa todas as evidências, então cada nota mensal criaria outro Indício e a decisão se perderia. A Regra passa a informar as chaves de identidade: a despesa mais antiga de cada empresa do grupo. Na Regra atual, identidade e evidência continuam iguais e nenhum id muda.
- **Sem Splink.** O nome completo mais os seis dígitos visíveis do documento bastam para ligar os sócios. Nenhuma ligação usa só sobrenome (INV-4).
- **Valor do documento.** O total soma `document_value_cents` menos a glosa, uma vez por `document_id`. O líquido continua fora (AD-28).
- **Contrato aditivo.** O pacote novo é `company_partners`. `Indicio` ganha a lista opcional de empresas do grupo (nome, CNPJ, total). O leitor sai antes do escritor (AD-36).

## Histórias propostas

| História | Resultado observável | Requisitos | Depende de |
| --- | --- | --- | --- |
| S1 — Os sócios dos fornecedores viram pacote | O job grava o pacote de sócios com origem e sai com 0 na repetição | LS-REQ-01 a LS-REQ-07 | — |
| S2 — Duas Regras publicam juntas | A Regra atual segue com os mesmos ids e uma segunda entra sem mexer nela | LS-REQ-13, LS-REQ-14 | — |
| S3 — Empresas ligadas viram Indício | Com dados sintéticos, a Regra acha o grupo e ignora cada coincidência conhecida | LS-REQ-08 a LS-REQ-12, LS-REQ-16 | S1, S2 |
| S4 — O revisor confere e o perfil mostra o grupo | O autor decide sobre um grupo e o perfil muda na hora | LS-REQ-15 a LS-REQ-18 | S3 |

Um PR por história, sempre contra a `main` e só depois do merge do anterior.

## Done when

- A fixture sintética atravessa ingestão, inteligência, revisão e perfil. Os casos de diretor, filial, condomínio, sócio que entrou depois e grupo comercial não geram Indício.
- Uma nota nova do mesmo grupo mantém o id e a decisão. Uma empresa nova no grupo pede outra revisão.
- Uma busca pelo nome sintético do sócio nos pacotes, no Postgres, no HTML e nos logs não encontra nada.
- O ensaio com a CEAP e os sócios reais roda na máquina do autor. **O autor lê todos os grupos encontrados, com as notas abertas, antes de qualquer publicação.**

## Riscos

- **Acusar quem não deve.** Homônimo com os mesmos seis dígitos visíveis é improvável, mas possível. Defesas: documento mascarado na chave, conferência na Receita e selo "não verificado".
- **Quadro de sócios só do presente.** O arquivo traz os sócios atuais. SE o sócio sair, o Indício some na rodada seguinte, mesmo com despesas antigas. Os pacotes mensais passam a guardar o histórico a partir da primeira rodada.
- **Endereço da fonte.** O caminho antigo da base já responde 404. O endereço fica em configuração, e a falha não troca a última publicação.
- **Capacidade.** O download mensal é cerca de 0,7 GB. O E04 precisa contar esse disco temporário no servidor.

## Boundaries

- Non-goal: abertura, situação, atividade e endereço da empresa. Pedem os arquivos de estabelecimentos, com 5,5 GB por mês. Entram depois, como reforço do mesmo Indício.
- Non-goal: comparar sócio com assessor, doador ou parente do deputado; CEIS/CNEP; Splink.
- Non-goal: gravidade diferente de `LOW`. A prioridade fica com o INIT-06.

## Notes

- Decision (2026-12-28, autor): a Regra "mesma nota paga mais de uma vez" foi rejeitada, porque aponta erro de controle e não algo suspeito. O autor pediu sinais mais relevantes e autorizou os experimentos e este plano.
- Open question: o autor confirma que o nome do sócio não entra nem na tela de revisão (LS-REQ-16 e LS-REQ-17)? A proposta anterior mostrava o nome ao revisor.
- Open question: o autor confirma a guarda só do recorte, como exceção ao AD-16?
- Parked: sinais medidos no mesmo dia, para reforçar o Indício depois. Empresa aberta até 60 dias antes da primeira nota, com um só deputado e R$ 50 mil ou mais: 125 empresas. Notas quase em sequência para um só deputado: 54 empresas. Sozinhos, descrevem também profissionais que atendem um só gabinete.
- Parked: descartados na medição. Refeições no mesmo dia em estados diferentes: com cerca de 80% dos restaurantes consultados, 680 dias, quase todos entre Brasília e outro estado, e só 5 com três estados, em rota de viagem. Refeição cara, muitos abastecimentos no dia, aluguel que sobe com o teto e nota após a baixa da empresa também não sustentam uma Regra.
