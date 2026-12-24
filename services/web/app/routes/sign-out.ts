import { type ActionFunctionArgs, data, redirect } from 'react-router';
import { getServices } from '../server/context.ts';
import { withCookies } from '../server/http/forms.ts';

export function loader() {
  throw data(null, { status: 404 });
}

export async function action({ context, request }: ActionFunctionArgs) {
  const response = await getServices(context).gateway.call(request, '/sign-out', {});
  if (!response.ok) throw data(null, { status: response.status });
  return redirect('/entrar', { status: 303, headers: withCookies(response) });
}
