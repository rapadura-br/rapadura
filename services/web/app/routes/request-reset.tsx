import { type ActionFunctionArgs, data, type LoaderFunctionArgs, useActionData } from 'react-router';
import { getServices } from '../server/context.ts';
import { formText, readForm } from '../server/http/forms.ts';

export function loader({ context }: LoaderFunctionArgs) {
  if (getServices(context).config.smtp === null) throw data(null, { status: 404 });
  return null;
}

export async function action({ context, request }: ActionFunctionArgs) {
  const form = await readForm(request);
  const response = await getServices(context).gateway.call(request, '/request-password-reset', {
    email: formText(form, 'email'),
  });
  if (response.status === 404) throw data(null, { status: 404 });
  return data({ sent: response.ok, limited: response.status === 429 }, { status: response.status });
}

export default function RequestReset() {
  const result = useActionData<typeof action>();
  return (
    <>
      <title>Recuperar senha | Rapadura</title>
      <h1>Recuperar senha</h1>
      {result && (
        <p role="status">
          {result.sent
            ? 'Se o e-mail for de um revisor, o link chega em instantes e vale por 30 minutos.'
            : result.limited
              ? 'Muitas tentativas. Espere um pouco.'
              : 'Não foi possível pedir o link.'}
        </p>
      )}
      <form method="post">
        <label htmlFor="email">E-mail</label>
        <input id="email" name="email" type="email" autoComplete="username" required />
        <button type="submit">Enviar link</button>
      </form>
    </>
  );
}
