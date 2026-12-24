import { createTransport } from 'nodemailer';

export type SendMail = (mail: { to: string; subject: string; text: string }) => Promise<void>;

export function smtpMailer(smtp: { url: string; from: string }): SendMail {
  const transport = createTransport(smtp.url);
  return async (mail) => {
    await transport.sendMail({ from: smtp.from, ...mail });
  };
}
