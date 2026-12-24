import { type Auth, createAuth } from './auth/auth.ts';
import { type AuthGateway, createAuthGateway } from './auth/gateway.ts';
import type { Config } from './config.ts';
import { connect, type Database } from './db/client.ts';
import { createLogger, errorFields, type Logger } from './log.ts';
import { smtpMailer } from './mail.ts';

export type Services = {
  readonly config: Config;
  readonly db: Database;
  readonly auth: Auth;
  readonly gateway: AuthGateway;
  readonly logger: Logger;
  close(): Promise<void>;
};

export function createServices(config: Config, logger: Logger = createLogger()): Services {
  const { db, close } = connect(config.databaseUrl, (error) =>
    logger.error({ event: 'database_connection_lost', ...errorFields(error) }),
  );
  const auth = createAuth({ config, db, logger, sendMail: config.smtp && smtpMailer(config.smtp) });
  const gateway = createAuthGateway({ auth, origin: config.origin, resetEnabled: config.smtp !== null });
  return { config, db, auth, gateway, logger, close };
}
