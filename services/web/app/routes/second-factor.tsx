import { type ActionFunctionArgs, data, redirect, useActionData } from 'react-router';
import { getServices } from '../server/context.ts';
import { formText, readForm, withCookies } from '../server/http/forms.ts';

export async function action({ context, request }: ActionFunctionArgs) {
  const form = await readForm(request);
  const path = form.get('kind') === 'backup' ? '/two-factor/verify-backup-code' : '/two-factor/verify-totp';
  const response = await getServices(context).gateway.call(request, path, { code: formText(form, 'code').trim() });
  if (response.ok) return redirect('/review', { status: 303, headers: withCookies(response) });
  return data({ limited: response.status === 429 }, { status: response.status });
}

export default function SecondFactor() {
  const failure = useActionData<typeof action>();
  return (
    <>
      <title>Segundo fator | Rapadura</title>
      <h1>Segundo fator</h1>
      {failure && (
        <p role="alert">
          {failure.limited ? 'Muitas tentativas. Espere um pouco.' : 'Código incorreto ou login vencido.'}{' '}
          <a href="/entrar">Entrar de novo</a>
        </p>
      )}
      <form method="post">
        <label htmlFor="totp-code">Código do aplicativo</label>
        <input
          id="totp-code"
          data-testid="totp-code"
          name="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          required
        />
        <button type="submit">Entrar</button>
      </form>
      <details>
        <summary>Perdi o celular</summary>
        <form method="post">
          <input type="hidden" name="kind" value="backup" />
          <label htmlFor="backup-code">Código de reserva</label>
          <input id="backup-code" name="code" autoComplete="off" required />
          <button type="submit">Entrar com código de reserva</button>
        </form>
      </details>
    </>
  );
}
