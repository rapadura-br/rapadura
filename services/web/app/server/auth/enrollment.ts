// Reviewer accounts are created and recovered only by commands on the server (AD-37).
import { randomBytes } from 'node:crypto';
import { eq } from 'drizzle-orm';
import type { Database } from '../db/client.ts';
import { account, session, twoFactor, user, verification } from '../db/schema.ts';
import type { Auth } from './auth.ts';

export type Credentials = {
  email: string;
  password: string;
  totpSecret: string;
  totpUri: string;
  backupCodes: string[];
};

/** Shows the secret and returns the code the reviewer's app gives for it. */
export type AskForCode = (enrollment: Credentials) => Promise<string>;

const newPassword = () => randomBytes(18).toString('base64url');

const cookieHeader = (headers: Headers): Headers =>
  new Headers({
    cookie: headers
      .getSetCookie()
      .map((cookie) => cookie.split(';', 1)[0])
      .join('; '),
  });

async function enroll(auth: Auth, email: string, password: string, askForCode: AskForCode): Promise<Credentials> {
  const signIn = await auth.api.signInEmail({ body: { email, password }, returnHeaders: true });
  const headers = cookieHeader(signIn.headers);
  const enabled = await auth.api.enableTwoFactor({ body: { password, method: 'totp' }, headers });
  if (!('totpURI' in enabled)) throw new Error('two-factor enrollment did not return a TOTP secret');
  const totpSecret = new URL(enabled.totpURI).searchParams.get('secret');
  if (!totpSecret) throw new Error('two-factor enrollment did not return a TOTP secret');
  const credentials = {
    email,
    password,
    totpSecret,
    totpUri: enabled.totpURI,
    backupCodes: enabled.backupCodes,
  };
  await auth.api.verifyTOTP({ body: { code: await askForCode(credentials) }, headers });
  return credentials;
}

/** The enrollment signs in; no session of the command may outlive it. */
async function closeSessions(db: Database, email: string): Promise<void> {
  const [found] = await db.select({ id: user.id }).from(user).where(eq(user.email, email));
  if (found) await db.delete(session).where(eq(session.userId, found.id));
}

export async function createReviewer(
  auth: Auth,
  db: Database,
  input: { name: string; email: string },
  askForCode: AskForCode,
): Promise<Credentials> {
  const email = input.email.toLowerCase();
  const password = newPassword();
  await auth.api.signUpEmail({ body: { name: input.name, email, password } });
  try {
    return await enroll(auth, email, password, askForCode);
  } finally {
    await closeSessions(db, email);
  }
}

export async function resetReviewer(
  auth: Auth,
  db: Database,
  input: { email: string },
  askForCode: AskForCode,
): Promise<Credentials> {
  const email = input.email.toLowerCase();
  const password = newPassword();
  const context = await auth.$context;
  const passwordHash = await context.password.hash(password);
  await db.transaction(async (tx) => {
    const [found] = await tx.select({ id: user.id }).from(user).where(eq(user.email, email));
    if (!found) throw new Error('no reviewer with this email');
    // Until the new enrollment is verified, the account cannot sign in on the web.
    await tx.update(user).set({ twoFactorEnabled: false, updatedAt: new Date() }).where(eq(user.id, found.id));
    await tx.delete(twoFactor).where(eq(twoFactor.userId, found.id));
    await tx.delete(session).where(eq(session.userId, found.id));
    // A reset link already sent, or a login waiting for the second factor.
    await tx.delete(verification).where(eq(verification.value, found.id));
    await tx.update(account).set({ password: passwordHash, updatedAt: new Date() }).where(eq(account.userId, found.id));
  });
  try {
    return await enroll(auth, email, password, askForCode);
  } finally {
    await closeSessions(db, email);
  }
}
