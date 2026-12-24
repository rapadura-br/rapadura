import { type ActionFunctionArgs, data, redirect, useActionData } from 'react-router';
import { getServices } from '../server/context.ts';
import { formText, readForm, withCookies } from '../server/http/forms.ts';

export async function action({ context, request }: ActionFunctionArgs) {
  const form = await readForm(request);
  const response = await getServices(context).gateway.call(request, '/sign-in/email', {
    email: formText(form, 'email'),
    password: formText(form, 'password'),
  });
  if (response.ok) return redirect('/entrar/codigo', { status: 303, headers: withCookies(response) });
  return data({ limited: response.status === 429 }, { status: response.status });
}

export default function SignIn() {
  const failure = useActionData<typeof action>();
  return (
    <>
      <title>Entrar | Rapadura</title>
      <h1>Entrar na revisão</h1>
      {failure && (
        <p role="alert">{failure.limited ? 'Muitas tentativas. Espere um pouco.' : 'E-mail ou senha incorretos.'}</p>
      )}
      <form method="post">
        <label htmlFor="email">E-mail</label>
        <input id="email" name="email" type="email" autoComplete="username" required />
        <label htmlFor="password">Senha</label>
        <input id="password" name="password" type="password" autoComplete="current-password" required />
        <button type="submit">Continuar</button>
      </form>
      <p>
        <a href="/entrar/recuperar">Esqueci minha senha</a>
      </p>
    </>
  );
}
