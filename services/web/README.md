# Web

Perfil público do parlamentar e área de revisão. Um processo Node serve as duas coisas: Express na borda, React Router para as páginas e Postgres para os dados. O desenho está em [arch-epic-review-and-minimal-profile.md](../../_bmad-output/program-rapadura/tickets/initiative-data-platform/tickets/epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile/arch-epic-review-and-minimal-profile.md).

A carga dos pacotes de Indícios ainda não existe (E03, história 3). Até lá, só os testes gravam uma publicação, com dados sintéticos.

## Rodar

As variáveis estão em [`.env.example`](../../.env.example). O serviço valida todas ao subir e diz qual está errada, sem mostrar o valor.

1. Crie no Postgres os papéis `rapadura_web` e `rapadura_jobs`, com senhas diferentes. O dono do banco é um terceiro papel.
2. Rode `just web::migrate`.
3. Rode `just web::create-reviewer --name "Nome" --email pessoa@exemplo.org`. O comando mostra a senha, o segredo TOTP e os códigos de reserva uma única vez, e pede o primeiro código do aplicativo.
4. Rode `just web::start`.

`just web::export-decisions` manda as decisões vigentes para a inteligência, em `RAPADURA_STORAGE_URI`. Ele não grava nada quando nenhuma decisão mudou ou quando o último envio tem menos de 15 minutos; `--now` ignora essa janela. O motivo e o revisor nunca saem do banco. O comando usa o papel `rapadura_jobs`; o processo do site não recebe credencial de armazenamento.

Para quem perdeu o acesso: `just web::reset-reviewer --email pessoa@exemplo.org`.

## Rotas

| Rota                                                                 | Quem acessa                                                               |
| -------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| `GET /politicos/:id`                                                 | Todos                                                                     |
| `GET /review`, `GET /review/politicos/:id`, `POST /review/decisions` | Revisor com senha e segundo fator                                         |
| `/entrar`, `/entrar/codigo`, `POST /sair`                            | Todos                                                                     |
| `/entrar/recuperar`, `/entrar/nova-senha`                            | Todos, só com SMTP configurado                                            |
| `/api/auth/*`                                                        | Só os sete caminhos de `app/server/auth/gateway.ts`; o resto responde 404 |

## Regras de segurança ao mexer aqui

- Página pública lê o banco só por `app/server/db/publication.ts`, que nunca devolve motivo nem revisor.
- Toda rota nova de `/review` chama `requireReviewer` na primeira linha do loader e da action.
- Erro vai para o log por `errorFields`. A mensagem original pode conter o motivo, um e-mail ou um token.
- `review_decisions` só recebe inserção. O banco recusa alterar e apagar, inclusive para o dono.
- Atrás de um proxy, `RAPADURA_TRUSTED_PROXY` precisa cobrir só o endereço dele. Com um valor largo demais, qualquer pessoa escolhe o IP que o limite de login conta. Vazio atrás de um proxy com TLS, o login responde 400, porque o serviço acha que o site é `http`.
