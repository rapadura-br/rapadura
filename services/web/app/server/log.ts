import pino, { type DestinationStream, type Logger } from 'pino';

export type { Logger };

/** JSON lines with the fields shared by every service: ts, level, service, event. */
export function createLogger(destination?: DestinationStream): Logger {
  return pino(
    {
      base: { service: 'web' },
      timestamp: () => `,"ts":"${new Date().toISOString()}"`,
      formatters: { level: (label) => ({ level: label }) },
    },
    destination ?? pino.destination({ sync: true }),
  );
}

/**
 * What may be logged about an error. Never the message: Drizzle puts the query parameters in it, and a parameter may
 * be a review reason, an email or a token (E03-REQ-12).
 */
export function errorFields(error: unknown): { error: string; code?: string } {
  if (!(error instanceof Error)) return { error: typeof error };
  const source = error.cause instanceof Error ? error.cause : error;
  const code = 'code' in source && typeof source.code === 'string' ? source.code : undefined;
  return code === undefined ? { error: error.name } : { error: error.name, code };
}
