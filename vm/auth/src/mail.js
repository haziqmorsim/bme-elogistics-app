'use strict';
// Invitations through the company's internal mail relay.
const nodemailer = require('nodemailer');
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

function createMail(config, log, waits = [0, 30000, 300000]) {
  const relay = config.SMTP_HOST ? nodemailer.createTransport({ host: config.SMTP_HOST, port: config.SMTP_PORT, secure: false, ignoreTLS: false, tls: { rejectUnauthorized: false }, connectionTimeout: 15000, greetingTimeout: 15000, socketTimeout: 30000 }) : null;
  function words(kind, d) {
    const who = d.by ? `${d.by} has` : 'You have been', invited = d.by ? 'invited you' : 'invited';
    const first = kind === 'reset' ? `A new password was asked for your account for ${d.title}. Your old password no longer works.` : `${who} ${invited} to use ${d.title}.`;
    const button = kind === 'reset' ? 'Set a new password' : 'Set your password';
    const last = `The link works once, for ${d.hours} hours, and only on the company network. Nobody will ever ask you for your password.`;
    return {
      subject: kind === 'reset' ? `${d.title}: set a new password` : `${d.title}: your invitation`,
      text: `Hello ${d.name},\n\n${first}\n\n${button}:\n${d.url}\n\n${last}\n`,
      html: `<div style="font:15px/1.5 Segoe UI,Arial,sans-serif;color:#1c2434;max-width:560px"><p>Hello ${esc(d.name)},</p><p>${esc(first)}</p><p><a href="${esc(d.url)}" style="display:inline-block;background:#1f4fbf;color:#ffffff;padding:10px 18px;border-radius:6px;text-decoration:none">${button}</a></p><p style="font-size:13px;color:#4b566b">${esc(last)}</p></div>`,
    };
  }
  return {
    ready: Boolean(relay),
    words,
    async send(kind, d) {
      if (!relay) { log.warn('no mail relay in the .env (SMTP_HOST): nothing was sent'); return false; }
      const m = words(kind, d);
      for (const wait of waits) {
        if (wait) await new Promise((r) => { setTimeout(r, wait).unref(); });
        try {
          await relay.sendMail({ from: { name: 'BoilerMech AutoPro', address: config.SMTP_FROM }, to: { name: d.name, address: d.email }, ...m });
          return true;
        } catch (e) { log.warn({ err: e.code || e.name, reply: e.responseCode }, 'the mail relay did not take a message'); }
      }
      return false;
    },
  };
}
module.exports = { createMail };
