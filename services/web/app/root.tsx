import type { ReactNode } from 'react';
import type { LoaderFunctionArgs } from 'react-router';
import { isRouteErrorResponse, Links, Meta, Outlet, Scripts, useRouteError, useRouteLoaderData } from 'react-router';
import { getNonce } from './server/context.ts';
import './styles.css';

export function loader({ context }: LoaderFunctionArgs) {
  return { nonce: getNonce(context) };
}

export function Layout({ children }: { children: ReactNode }) {
  const nonce = useRouteLoaderData<typeof loader>('root')?.nonce;
  return (
    <html lang="pt-BR">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <Meta />
        <Links nonce={nonce} />
      </head>
      <body>
        <header>
          <a href="/">Rapadura</a>
        </header>
        <main>{children}</main>
        <Scripts nonce={nonce} />
      </body>
    </html>
  );
}

export default function App() {
  return <Outlet />;
}

export function ErrorBoundary() {
  const error = useRouteError();
  const status = isRouteErrorResponse(error) ? error.status : 500;
  if (status === 401) {
    return (
      <>
        <title>Entrar | Rapadura</title>
        <h1>Área de revisão</h1>
        <p>
          Esta página é só para revisores. <a href="/entrar">Entrar</a>
        </p>
      </>
    );
  }
  const heading = status === 404 ? 'Página não encontrada' : 'Algo deu errado';
  return (
    <>
      <title>{`${heading} | Rapadura`}</title>
      <h1>{heading}</h1>
    </>
  );
}
