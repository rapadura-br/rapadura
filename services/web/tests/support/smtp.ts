import { once } from 'node:events';
import { type AddressInfo, createServer } from 'node:net';
import { createInterface } from 'node:readline';

export type Mailbox = { url: string; messages: string[]; next(): Promise<string>; close(): Promise<void> };

/** Smallest SMTP server that accepts what nodemailer sends, so no message leaves the machine. */
export async function startMailbox(): Promise<Mailbox> {
  const messages: string[] = [];
  const waiting: ((message: string) => void)[] = [];
  const server = createServer((socket) => {
    const reply = (line: string) => socket.write(`${line}\r\n`);
    let body: string[] | null = null;
    socket.on('error', () => socket.destroy());
    reply('220 test');
    createInterface({ input: socket }).on('line', (line) => {
      if (body) {
        if (line !== '.') {
          body.push(line);
          return;
        }
        const message = decodeQuotedPrintable(body.join('\n'));
        body = null;
        reply('250 ok');
        const receiver = waiting.shift();
        if (receiver) receiver(message);
        else messages.push(message);
      } else if (line === 'DATA') {
        body = [];
        reply('354 go');
      } else if (line === 'QUIT') {
        reply('221 bye');
        socket.end();
      } else reply('250 ok');
    });
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  return {
    url: `smtp://127.0.0.1:${(server.address() as AddressInfo).port}`,
    messages,
    next: () => {
      const message = messages.shift();
      return message === undefined ? new Promise((resolve) => waiting.push(resolve)) : Promise.resolve(message);
    },
    close: async () => {
      server.close();
    },
  };
}

function decodeQuotedPrintable(text: string): string {
  const bytes = text
    .replace(/=\n/g, '')
    .replace(/=([0-9A-F]{2})/g, (_, hex: string) => String.fromCharCode(Number.parseInt(hex, 16)));
  return Buffer.from(bytes, 'latin1').toString('utf8');
}

export const resetToken = (message: string): string => {
  const token = /nova-senha\?token=([\w-]+)/.exec(message)?.[1];
  if (!token) throw new Error('the message has no reset link');
  return token;
};
