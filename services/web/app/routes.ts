import { index, prefix, type RouteConfig, route } from '@react-router/dev/routes';

export default [
  index('routes/home.tsx'),
  route('politicos/:politicianId', 'routes/politician.tsx'),
  route('entrar', 'routes/sign-in.tsx'),
  route('entrar/codigo', 'routes/second-factor.tsx'),
  route('entrar/recuperar', 'routes/request-reset.tsx'),
  route('entrar/nova-senha', 'routes/new-password.tsx'),
  route('sair', 'routes/sign-out.ts'),
  route('api/auth/*', 'routes/auth-api.ts'),
  ...prefix('review', [
    index('routes/review/politicians.tsx'),
    route('politicos/:politicianId', 'routes/review/politician.tsx'),
    route('decisions', 'routes/review/decisions.ts'),
  ]),
  route('*', 'routes/not-found.tsx'),
] satisfies RouteConfig;
