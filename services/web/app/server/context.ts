import { createContext, data, RouterContextProvider } from 'react-router';
import { findReviewer, type Reviewer } from './auth/reviewer.ts';
import type { Services } from './services.ts';

const servicesContext = createContext<Services>();
const nonceContext = createContext<string>();

export function requestContext(services: Services, nonce: string): RouterContextProvider {
  const context = new RouterContextProvider();
  context.set(servicesContext, services);
  context.set(nonceContext, nonce);
  return context;
}

type Context = Readonly<RouterContextProvider>;

export const getServices = (context: Context): Services => context.get(servicesContext);
export const getNonce = (context: Context): string => context.get(nonceContext);

/** The guard of every review loader and action (AD-37). */
export async function requireReviewer(context: Context, request: Request): Promise<Reviewer> {
  const { auth, db } = getServices(context);
  const reviewer = await findReviewer(auth, db, request.headers);
  if (!reviewer) throw data({ code: 'UNAUTHENTICATED' }, { status: 401 });
  return reviewer;
}
