import {
  type ActionFunctionArgs,
  data,
  type LoaderFunctionArgs,
  redirect,
  useActionData,
  useLoaderData,
} from 'react-router';
import { getServices } from '../server/context.ts';
import { formText, readForm } from '../server/http/forms.ts';

export function loader({ context, request }: LoaderFunctionArgs) {
  if (getServices(context).config.smtp === null) throw data(null, { status: 404 });
  return { token: new URL(request.url).searchParams.get('token') ?? '' };
}

export async function action({ context, request }: ActionFunctionArgs) {
  const form = await readForm(request);
  const response = await getServices(context).gateway.call(request, '/reset-password', {
    token: formText(form, 'token'),
    newPassword: formText(form, 'password'),
  });
  if (response.ok) return redirect('/entrar', 303);
  if (response.status === 404) throw data(null, { status: 404 });
  return data({ limited: response.status === 429 }, { status: response.status });
}

export default function NewPassword() {
  const { token } = useLoaderData<typeof loader>();
  const failure = useActionData<typeof action>();
  return (
    <>
      <title>Nova senha | Rapadura</title>
      <h1>Nova senha</h1>
      {failure && (
        <p role="alert">
          {failure.limited
            ? 'Muitas tentativas. Espere um pouco.'
            : 'O link venceu ou já foi usado, ou a senha tem menos de 12 caracteres.'}
        </p>
      )}
      <form method="post">
        <input type="hidden" name="token" value={token} />
        <label htmlFor="password">Senha nova, com pelo menos 12 caracteres</label>
        <input id="password" name="password" type="password" autoComplete="new-password" minLength={12} required />
        <button type="submit">Trocar senha</button>
      </form>
    </>
  );
}
