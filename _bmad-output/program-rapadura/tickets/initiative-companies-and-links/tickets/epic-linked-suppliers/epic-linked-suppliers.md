---
type: epic
title: "Fornecedores com vínculo que o cidadão precisa ver"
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

# Fornecedores com vínculo que o cidadão precisa ver

**Estado: aprovado pelo autor em 2026-12-28 ("podemos fazer as 3 regras e avaliá-las").** O autor ainda lê os casos reais antes de qualquer publicação.

## Description

Três Regras apontam fornecedores da cota que têm um vínculo relevante: com o gabinete do deputado, com outro fornecedor ou com a campanha. A ingestão passa a guardar três fontes públicas novas, sem CPF: sócios de empresas (Receita), equipe dos gabinetes (Câmara) e doações de campanha (TSE).

## Outcome

O revisor abre um Indício por vínculo, com todas as despesas, confere nas páginas oficiais e decide. O perfil mostra o caso como "não verificado" até a decisão.

## As três Regras, medidas

Medição de 2026-12-28 na CEAP de 2023 a 2026, com **todos** os fornecedores: 40.885 raízes de CNPJ, das quais 35.954 têm sócios no arquivo da Receita de dezembro de 2026. As outras são, na maioria, empresários individuais, que não têm quadro de sócios.

| Regra | Critério | Resultado |
| --- | --- | --- |
| 1. `ceap_office_staff_supplier` | O dono do fornecedor tem o mesmo nome completo de alguém que trabalha no gabinete do próprio deputado, ou que saiu há até 6 meses | 53 fornecedores, 47 deputados, 200 notas, R$ 1,5 milhão |
| 2. `ceap_linked_suppliers` | Duas empresas com sócio em comum cobram do mesmo deputado em pelo menos 2 meses iguais; cada uma recebeu R$ 10 mil ou mais e atende até 10 deputados | 23 pares, 21 deputados, R$ 6,3 milhões |
| 3. `ceap_donor_supplier` | O dono do fornecedor doou R$ 1.000 ou mais em dinheiro à campanha do deputado em 2022 ou 2026; o fornecedor recebeu R$ 10 mil ou mais dele e atende até 10 deputados | 15 pares, 13 deputados, R$ 3,4 milhões |

**A Regra 1 começa pequena.** Os números da tabela usam o histórico das páginas de gabinete, que não será coletado (LS-REQ-19). Com o arquivo aberto, que só traz a equipe do dia, a medição de 2026-12-29 acha 4 fornecedores, 4 deputados e 7 notas pela data de nomeação, ou 7, 7 e 15 pela data de início do histórico. A coleta diária passa a registrar as saídas, e a Regra cresce com o tempo.

**Por que confiar no nome na Regra 1.** A Câmara publica o nome do servidor, sem documento. Nas subcotas de serviço há 188 pares de fornecedor e pessoa do gabinete do próprio deputado, em qualquer período. O mesmo cruzamento com o gabinete de outro deputado dá em média 0,45 par. Homônimo existe, mas é exceção.

**Por que dinheiro na Regra 3.** Muitas doações são "estimadas": o próprio prestador doou serviço à campanha. Isso é comum e diz pouco. Sem esse filtro seriam 41 pares.

**Por que R$ 10 mil na Regra 2.** Sem valor mínimo, 24 dos 47 pares são pequenos, na maioria redes de rádio do mesmo dono.

### O que cada Indício diz, e o que não diz (INV-3)

- **Regra 1:** o Ato da Mesa nº 43/2009 (art. 4º, § 13, I, com a redação do Ato nº 102/2019) não admite pagar empresa de servidor da Câmara, em exercício ou até seis meses depois da saída. O Indício diz que os nomes coincidem e que as datas caem nesse período. Não diz que a regra foi violada: pode ser homônimo, e a Câmara pode ter analisado o caso.
- **Regra 2:** empresas do mesmo dono podem prestar serviços diferentes e legítimos.
- **Regra 3:** doar e depois vender ao gabinete **não é proibido**. O texto público precisa dizer isso.

## Requirements

### Fontes

- **LS-REQ-01 — Sócios:** O job deve ler `Socios0.zip` a `Socios9.zip` do mês mais recente no compartilhamento público da Receita (`arquivos.receitafederal.gov.br`, pasta `Dados/Cadastros/CNPJ/<AAAA-MM>`).
- **LS-REQ-02 — Recorte:** O job deve guardar só as linhas cuja raiz de CNPJ aparece no `_LATEST` de `collections_ceap`.
- **LS-REQ-03 — Origem:** O job deve registrar, por arquivo original, URL, mês, tamanho, `ETag` e SHA-256.
- **LS-REQ-25 — Arquivos baixados por uma pessoa:** QUANDO o operador informa a pasta e o mês, o job deve ler dela os dez arquivos, sem nenhum acesso ao servidor da Receita e sem alterar a pasta. O pacote deve registrar o endereço oficial e o SHA-256, com o `ETag` vazio. SE o mês for mais antigo que o do último pacote, ENTÃO o job deve sair com 1.
- **LS-REQ-04 — Nada mudou:** SE a fonte e as raízes da CEAP não mudaram, ENTÃO o job deve sair com 0 sem gravar pacote.
- **LS-REQ-05 — Fonte incompleta:** SE faltar um arquivo, ou o tamanho não corresponder ao publicado, ENTÃO o job deve sair com 1 e manter o último `_LATEST`.
- **LS-REQ-06 — Disco e memória:** O job deve processar um arquivo por vez, sem carregar um arquivo inteiro na memória, e apagar o original depois do recorte.
- **LS-REQ-07 — Minimização:** Nenhum pacote destas fontes deve trazer CPF, documento mascarado, representante legal nem faixa etária. Nome de sócio, assessor e doador entra como a fonte publica; o cruzamento usa chave opaca.
- **LS-REQ-19 — Equipe do gabinete:** O job deve ler o arquivo de funcionários dos Dados Abertos da Câmara e guardar, para quem está no gabinete de um deputado, o deputado, o nome, a chave do nome, as datas de nomeação e de início do histórico e a primeira e a última data em que a pessoa apareceu no arquivo. O job não deve ler páginas que o `robots.txt` do site recusa.
- **LS-REQ-20 — Formato mudou:** SE o arquivo não tiver as colunas esperadas ou ninguém em gabinete, ENTÃO o job deve sair com 1 e manter o último `_LATEST`.
- **LS-REQ-21 — Doações:** O job deve ler as receitas de candidatos publicadas pelo TSE e guardar só as doações de pessoa física, em dinheiro, a deputados da coleta: deputado, eleição, nome e chave do doador, valor e data.
- **LS-REQ-22 — Candidato certo:** O job deve ligar candidato e deputado por nome civil, UF e cargo. O nome civil vem da lista de deputados dos Dados Abertos da Câmara, e a UF, da CEAP. O cargo fica no pacote para a conferência e não filtra, porque o deputado pode ter disputado outro. SE houver mais de um candidato possível, ENTÃO o deputado deve ficar fora da Regra 3 naquela eleição e o log deve contar o caso. Candidaturas com o mesmo CPF são da mesma pessoa.

### Regras

- **LS-REQ-08 — Dono:** "Dono" é o sócio com qualificação de sócio ou titular, o empresário individual ou a pessoa física que emite o recibo. Diretor, administrador e conselheiro não contam.
- **LS-REQ-09 — Datas:** Só contam as despesas a partir da entrada do dono na empresa. Na Regra 1, só as emitidas entre o início do exercício e 6 meses depois do fim.
- **LS-REQ-10 — Limites:** Os valores mínimos, meses e número de deputados da tabela acima ficam na versão da Regra.
- **LS-REQ-23 — Subcotas:** As Regras 2 e 3 devem olhar só escritório, consultoria, divulgação, segurança, locação (veículo, aeronave e embarcação) e cursos. A Regra 1 deve olhar todas, menos telefonia, em que a conta sai no nome de assessores.
- **LS-REQ-11 — Um Indício por vínculo:** A Regra 1 gera um Indício por deputado e fornecedor, que cita todas as pessoas do vínculo. A Regra 2, um por deputado e grupo de empresas. A Regra 3, um por deputado, fornecedor e doador.
- **LS-REQ-12 — Evidência:** O Indício deve citar todas as despesas do vínculo e os registros das fontes que o sustentam (INV-1).
- **LS-REQ-13 — Identidade estável:** QUANDO chega uma nota nova do mesmo vínculo, o id do Indício deve permanecer igual. QUANDO entra uma empresa nova no grupo, o id deve mudar e pedir outra revisão.
- **LS-REQ-14 — Várias Regras:** A publicação deve unir as Regras por nome e conferir a versão de cada uma.

### Revisão e perfil

- **LS-REQ-15 — Texto público:** O perfil deve dizer qual é o vínculo em uma frase por Regra, quanto o fornecedor cobrou e o que o Indício não prova, com o selo "não verificado" até a decisão.
- **LS-REQ-16 — Nome só para o revisor:** Nome de sócio, assessor ou doador deve aparecer na tela de revisão, que pede login, e não deve aparecer em página pública, em resposta sem sessão de revisor nem nos logs (INV-6).
- **LS-REQ-17 — Conferência:** A tela de revisão deve mostrar o nome da pessoa do vínculo, o CNPJ e o link da página oficial de cada fonte (Receita, equipe do gabinete na Câmara, contas de campanha no TSE).
- **LS-REQ-18 — Muitas despesas:** A revisão e o perfil devem continuar legíveis com pelo menos 100 despesas no mesmo Indício.
- **LS-REQ-24 — Empresário individual:** SE o nome da empresa é o nome da pessoa, ENTÃO o perfil deve mostrar "empresa individual" no lugar do nome.

## Decisões de arquitetura

- **Recorte no lugar do arquivo inteiro (exceção ao AD-16).** Os arquivos trazem milhões de pessoas sem relação com a CEAP. Vale para sócios e doações. **Custo:** se a fonte apagar o arquivo, ficam só o hash e o recorte.
- **O recorte guarda o nome, nunca o documento.** O próprio pacote é o recorte, com o nome, as chaves opacas e o arquivo e a linha de origem de cada registro. Nada destas fontes entra em `rapadura-raw/`. **Custo:** o nome passa a existir no S3 e no Postgres do web. Os dois são privados, e a rota pública não lê esse campo.
- **Duas chaves opacas.** O segredo e a versão da normalização do nome formam um identificador (`key_id`). `name_key` é o HMAC-SHA-256 do nome normalizado e liga dono e assessor. `person_key` é o HMAC do nome com os seis dígitos visíveis do CPF e liga sócios entre si e com doadores. O segredo fica no ambiente da ingestão. Hash simples não serve: quem tem a base pública descobriria por tentativa os seis dígitos do CPF. **Custo:** trocar o segredo exige refazer os três pacotes juntos; cada pacote registra o `key_id`, e a Regra para se eles diferirem.
- **Identidade separada da evidência (muda o AD-19).** Hoje o id usa todas as evidências, então cada nota mensal criaria outro Indício e a decisão se perderia. A Regra passa a informar as chaves de identidade: a despesa mais antiga de cada fornecedor do vínculo. Na Regra atual nenhum id muda.
- **Fornecedor sem quadro de sócios.** O pacote de sócios traz também a chave do nome do fornecedor na CEAP quando ele é pessoa física ou não aparece nos arquivos de sócios. É assim que empresários individuais entram nas Regras. Só casa quando o nome do fornecedor é o nome da pessoa; nome fantasia junto do nome fica de fora.
- **Sem Splink.** Nome completo igual basta na Regra 1; nome mais seis dígitos, nas outras. Nenhuma ligação usa só sobrenome (INV-4).
- **Valor do documento.** O total soma `document_value_cents` menos a glosa, uma vez por `document_id`. O líquido continua fora (AD-28).
- **Contratos aditivos.** Pacotes novos `company_partners`, `office_staff` e `campaign_donations`. `Indicio` ganha a lista opcional de fornecedores do vínculo (nome, CNPJ, total) e o nome da pessoa do vínculo, marcado como restrito à revisão. O leitor sai antes do escritor (AD-36).

## Histórias

| História | Resultado observável | Requisitos | Depende de |
| --- | --- | --- | --- |
| S1 — Os donos dos fornecedores viram pacote | O job grava `company_partners` com origem e sai com 0 na repetição | 01 a 08 | — |
| S2 — Várias Regras publicam juntas | A Regra atual segue com os mesmos ids e outra entra sem mexer nela | 13, 14 | — |
| S3 — A equipe dos gabinetes vira pacote | O job grava `office_staff` e falha se o formato mudar | 07, 19, 20 | S1 |
| S4 — Regra 1 vira Indício | Dados sintéticos: acha o vínculo e ignora cada coincidência conhecida | 08 a 12, 16, 23 | S2, S3 |
| S5 — Regra 2 vira Indício | Idem, com grupo de empresas | 08 a 12, 23 | S2 |
| S6 — As doações viram pacote | O job grava `campaign_donations` só com deputados da coleta | 02 a 07, 21, 22 | S1 |
| S7 — Regra 3 vira Indício | Idem, sem doação estimada | 08 a 12, 23 | S2, S6 |
| S8 — O revisor confere e o perfil mostra | O autor decide um caso de cada Regra e o perfil muda na hora | 15 a 18, 24 | S4, S5, S7 |

Um PR por história, sempre contra a `main`. Uma história só abre PR depois do merge das que ela precisa.

## Done when

- As fixtures sintéticas atravessam ingestão, inteligência, revisão e perfil. Diretor, filial, condomínio, sócio que entrou depois, grupo comercial, conta de telefone, doação estimada e assessor de outro gabinete não geram Indício.
- Uma nota nova do mesmo vínculo mantém o id e a decisão.
- Uma busca pelos nomes sintéticos de sócio, assessor e doador nas páginas públicas, nas respostas sem sessão e nos logs não encontra nada. Na tela de revisão, eles aparecem.
- O ensaio com os dados reais roda na máquina do autor. **O autor lê todos os casos, com as notas abertas, antes de qualquer publicação.**

## Riscos

- **Acusar quem não deve.** Homônimo é raro, mas possível. Defesas: nome completo, mesmo gabinete, conferência nas páginas oficiais e selo "não verificado".
- **Sócios só do presente.** O arquivo traz os sócios atuais. SE o sócio sair, o Indício some na rodada seguinte, mesmo com despesas antigas. Os pacotes passam a guardar o histórico a partir da primeira rodada.
- **Dia sem coleta.** O arquivo de funcionários só mostra o presente. SE o job ficar dias sem rodar, ENTÃO a saída de alguém fica registrada na última coleta em que a pessoa apareceu, antes da data real. O histórico só existe no nosso pacote; perder o armazenamento perde o histórico.
- **`robots.txt` da Receita.** O servidor `arquivos.receitafederal.gov.br` recusa todos os robôs (`Disallow: /`), e a S1 baixa dele o arquivo que a própria Receita publica para download. O autor decide antes da primeira rodada em produção se mantém, pede confirmação à Receita ou usa outra via.
- **CPF do candidato.** O TSE deixou de publicar o CPF do candidato em 2026. Dois deputados têm homônimo entre os candidatos de 2022; sem UF e cargo a ligação erraria.
- **Capacidade.** Cerca de 0,7 GB por mês da Receita, em disco temporário. Do TSE, cerca de 65 MB por rodada, sem disco: os zips das duas eleições somam 0,9 GB, e o job lê só o arquivo de receitas dentro de cada um. O E04 precisa contar isso.

## Boundaries

- Non-goal: abertura, situação, atividade e endereço da empresa. Pedem os arquivos de estabelecimentos, com 5,5 GB por mês.
- Non-goal: parente do deputado, sócio que trabalha em outro gabinete, CEIS/CNEP e Splink.
- Non-goal: gravidade diferente de `LOW`. A prioridade fica com o INIT-06.

## Notes

- Decision (2026-12-28, autor): a Regra "mesma nota paga mais de uma vez" foi rejeitada, porque aponta erro de controle e não algo suspeito.
- Decision (2026-12-28, autor): fazer as três Regras e avaliá-las.
- Finding (2026-12-29, S3): o `robots.txt` de `www.camara.leg.br` recusa `/deputados/*/*` para todos os robôs, e a página de equipe do gabinete está lá. O plano previa ler cerca de 2.500 dessas páginas, e a medição de 2026-12-28 as leu antes dessa checagem. A S3 trocou a fonte pelo arquivo dos Dados Abertos, que traz com o mesmo deputado 11.247 das 11.268 pessoas em exercício nas páginas. As páginas continuam servindo de link para o revisor conferir.
- Open question (2026-12-29): pedir à Câmara, pela Lei de Acesso à Informação, o histórico da equipe dos gabinetes desde 2023 ou autorização para ler as páginas. Dono: autor.
- Decision (2026-12-29, autor): na Regra 1, um Indício por fornecedor, que cita todas as pessoas ligadas a ele.
- Finding (2026-12-29): estabilidade da despesa mais antiga. Entre as Coletas de 27 e 29 de dezembro, ela mudou em 1 de 119.066 pares de deputado e fornecedor, e em nenhum dos 10.974 com R$ 10 mil ou mais. No histórico todo, 259 de 10.953 pares desse porte (2,4%) têm como nota mais antiga uma que foi lançada em mês posterior ao da primeira lançada; é uma estimativa de quantos poderiam mudar de id ao longo do tempo.
- Decision (2026-12-29, autor): aceito o risco de a despesa mais antiga mudar. Quando acontecer, o Indício ganha outro id e pede outra revisão.
- Decision (2026-12-28, proposta no plano e não contestada pelo autor): só o recorte das fontes é guardado.
- Decision (2026-12-29, autor): nome de sócio, assessor e doador aparece na tela de revisão, porque os dados são públicos na origem. Substitui a proposta de escondê-los até do revisor. O perfil público continua sem esses nomes; o autor quer mostrá-los lá numa versão futura (ver Notes do INIT-06).
- Implementation note (2026-12-29, S6): o TSE reescreve os arquivos a cada poucos dias, com a data da geração em cada linha. "Nada mudou" compara as doações guardadas, não o hash do arquivo. O servidor não tem `robots.txt` e aceita leitura por partes; cada parte tem as próprias tentativas, porque ele trava com frequência.
- Finding (2026-12-29, S6): ensaio real com 861 deputados da CEAP. Em 2022, 790 ligados a um candidato e 10.644 doações; em 2026, 665 ligados, 1 fora por ter duas candidaturas e 8.737 doações. Nome igual em outra UF aparece em 1 deputado em 2022 e em 3 em 2026, então homônimo na mesma UF é possível, mas raro. Os pacotes de sócios e doações juntos reencontram 15 pares na Regra 3.
- Finding (2026-12-28): foram abertas as notas de uma versão anterior da Regra 1, com 140 casos. Nas que têm texto legível, o serviço é quase sempre redes sociais, vídeo ou foto do deputado.
- Implementation (2026-12-29, S2): a decisão de revisão não diz a Regra. Com Indício atual, o limite da versão é o da Regra dele; sem Indício atual, é a maior versão entre todas as Regras.
- Risk (2026-12-29, achado na S2): na Regra 1, duas pessoas ligadas ao mesmo fornecedor e deputado teriam a mesma chave de identidade, e a rodada pararia por id repetido. A S4 precisa resolver, por exemplo com um Indício por fornecedor que cite as duas.
- Risk (2026-12-29, achado na S2): a despesa mais antiga pode mudar se a Câmara incluir depois uma nota com data anterior, ou retirar a primeira. O id mudaria e pediria outra revisão. Medir com duas Coletas reais antes da S4.
- Implementation (2026-12-29, S4): o vínculo sai no campo opcional `link` do Indício, com os fornecedores, as pessoas e a linha de cada arquivo-fonte. É só para a tela de revisão. O leitor do site aceita o campo e não o guarda até a S8.
- Implementation (2026-12-29, S4): o fim do exercício é a data do último arquivo em que a pessoa aparece no gabinete, e o começo é a nomeação. O histórico da pessoa na Câmara não serve de começo, porque pode ser de outro lugar.
- Implementation (2026-12-29, S4): a comparação é pelo nome completo, porque a Câmara não publica o CPF dos assessores. Pode ser um homônimo; por isso o Indício pede revisão.
- Finding (2026-12-29, S4): com os dados reais, a Regra 1 achou 4 fornecedores de 4 deputados, com 7 notas e R$ 71.727. É igual a uma medição feita por outro caminho. O número cresce conforme a coleta guarda quem sai dos gabinetes.
- Parked: página de "números da cota", só com fatos, no estilo do Serenata de Amor. Usa os dados que já existem e não precisa de revisão.
- Decision (2026-12-29, autor): os sócios continuam vindo da Receita, e a coleta automática só roda em produção depois de pedir a confirmação dela, porque o `robots.txt` do servidor recusa robôs. O download manual (LS-REQ-25) é a via proposta enquanto isso.
- Parked: divulgação nos 120 dias antes da eleição, que o mesmo Ato proíbe a candidatos. Pela data da nota seriam 49, quase todas de serviço anterior faturado depois. Pelo mês do serviço sobra um deputado com volume.
- Parked: reforços. Empresa aberta até 60 dias antes da primeira nota, com um só deputado e R$ 50 mil ou mais: 125. Notas quase em sequência para um só deputado: 54.
- Parked: descartados na medição. Refeição cara (16 acima de R$ 500 em 39 mil), muitas refeições no dia (máximo de 6), refeições em estados diferentes (compatíveis com viagem), teto mensal (a Câmara corta o excesso) e itens da nota eletrônica (a Câmara só dá o link do portal do estado; alguns pedem captcha).
