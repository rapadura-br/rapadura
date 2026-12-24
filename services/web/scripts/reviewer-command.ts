// Shared by `create-reviewer` and `reset-reviewer`: a terminal dialogue, or `--json` for the test setup (B-3).
import { createInterface } from 'node:readline/promises';
import { type Auth, createAuth } from '../app/server/auth/auth.ts';
import type { AskForCode, Credentials } from '../app/server/auth/enrollment.ts';
import { loadConfig } from '../app/server/config.ts';
import { connect, type Database } from '../app/server/db/client.ts';
import { createLogger, errorFields } from '../app/server/log.ts';

const write = (text: string) => process.stdout.write(`${text}\n`);

async function askInTerminal({ email, password, totpSecret, totpUri, backupCodes }: Credentials): Promise<string> {
  write(`Conta: ${email}`);
  write(`Senha: ${password}`);
  write(`Segredo TOTP, para digitar no aplicativo autenticador: ${totpSecret}`);
  write(`Endereço TOTP, para gerar um QR code sem sair desta máquina: ${totpUri}`);
  write('Códigos de reserva, um uso cada:');
  for (const code of backupCodes) write(`  ${code}`);
  write('Guarde tudo num gerenciador de senhas agora. Nada disso aparece de novo.');
  const terminal = createInterface({ input: process.stdin, output: process.stdout });
  try {
    return (await terminal.question('Código de 6 dígitos do aplicativo: ')).trim();
  } finally {
    terminal.close();
  }
}

export async function runReviewerCommand(
  event: string,
  run: (auth: Auth, db: Database, askForCode: AskForCode) => Promise<Credentials>,
  json: boolean,
): Promise<void> {
  // stdout belongs to the dialogue or to the JSON document.
  const logger = createLogger(process.stderr);
  let close = async () => {};
  try {
    const config = loadConfig(process.env);
    if (json && config.secure) throw new Error('--json prints the TOTP secret and is refused on an https site');
    const connection = connect(config.databaseUrl);
    close = connection.close;
    const auth = createAuth({ config, db: connection.db, logger, sendMail: null, enrollment: true });
    const askForCode: AskForCode = json
      ? async ({ totpSecret }) => {
          const { totpFromBase32 } = await import('../app/server/auth/totp.ts');
          return totpFromBase32(totpSecret);
        }
      : askInTerminal;
    const credentials = await run(auth, connection.db, askForCode);
    if (json) write(JSON.stringify(credentials));
    logger.info({ event: `${event}_finished` });
  } catch (error) {
    logger.error({ event: `${event}_failed`, ...errorFields(error) });
    if (!json && error instanceof Error && !('cause' in error && error.cause))
      process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
  } finally {
    await close();
  }
}
