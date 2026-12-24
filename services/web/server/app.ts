import type { Server } from 'node:http';
import * as build from 'virtual:react-router/server-build';
import { createRequestHandler } from '@react-router/express';
import express, { type Express } from 'express';
import { CLIENT_IP_HEADER } from '../app/server/auth/auth.ts';
import { loadConfig } from '../app/server/config.ts';
import { requestContext } from '../app/server/context.ts';
import { newNonce, securityHeaders } from '../app/server/http/security.ts';
import { createLogger, errorFields } from '../app/server/log.ts';
import { createServices, type Services } from '../app/server/services.ts';

/** The largest legitimate body is a decision with a 2,000 character reason. */
const MAX_BODY_BYTES = 64 * 1024;

export function createApp(services: Services, clientDirectory: string): Express {
  const { config, logger } = services;
  const app = express();
  app.disable('x-powered-by');
  app.set('trust proxy', config.trustedProxy === '' ? false : config.trustedProxy.split(','));

  app.use((request, response, next) => {
    const nonce = newNonce();
    response.locals.nonce = nonce;
    response.set(securityHeaders(nonce, config));
    // Overwritten here, so the value a client sends never reaches the rate limiter.
    request.headers[CLIENT_IP_HEADER] = request.ip ?? '';
    // Nothing downstream limits what it reads. A body of unknown length is refused too.
    const length = request.headers['content-length'];
    if (request.headers['transfer-encoding'] !== undefined) response.status(411).end();
    else if (length !== undefined && Number(length) > MAX_BODY_BYTES) response.status(413).end();
    else next();
  });
  app.use('/assets', express.static(`${clientDirectory}/assets`, { immutable: true, maxAge: '1y', index: false }));
  app.use((_request, response, next) => {
    // Pages change with every decision, and review pages are private.
    response.set('Cache-Control', 'no-store');
    next();
  });
  app.use(
    createRequestHandler({
      build,
      mode: 'production',
      getLoadContext: (_request, response) => requestContext(services, response.locals.nonce as string),
    }),
  );
  app.use((error: unknown, _request: express.Request, response: express.Response, _next: express.NextFunction) => {
    logger.error({ event: 'request_failed', ...errorFields(error) });
    if (response.headersSent) response.destroy();
    else response.status(500).type('text/plain').send('Erro interno');
  });
  return app;
}

/** Start the service from the environment. Resolves when it is listening. */
export async function start(env: NodeJS.ProcessEnv, clientDirectory: string): Promise<Server> {
  const logger = createLogger();
  const config = loadConfig(env);
  const services = createServices(config, logger);
  const server = createApp(services, clientDirectory).listen(config.port);
  await new Promise<void>((resolve, reject) => {
    server.once('listening', resolve);
    server.once('error', reject);
  });
  const address = server.address();
  logger.info({ event: 'server_started', port: typeof address === 'object' ? address?.port : config.port });
  for (const signal of ['SIGINT', 'SIGTERM'] as const) {
    process.once(signal, () => {
      server.close(() => void services.close());
      server.closeIdleConnections();
    });
  }
  return server;
}
