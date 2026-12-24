'use strict';
// The shared login service of this server (VM-REQUIREMENTS.md 6.4). The password never comes here.
const { z } = require('zod');

const person = z.object({ id: z.union([z.string(), z.number()]).transform(String).pipe(z.string().min(1).max(100)), name: z.string().max(200).optional().default('') });

function createLoginService(config) {
  return {
    /** Swaps the one-time code for the person. Throws an Error whose message has neither the code nor the token. */
    async exchange(code) {
      let res;
      try {
        res = await fetch(config.AUTH_SERVICE_URL + '/internal/exchange', {
          method: 'POST', redirect: 'error', signal: AbortSignal.timeout(15000),
          headers: { Authorization: 'Bearer ' + config.AUTH_SERVICE_TOKEN, 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({ code, app: config.app }),
        });
      } catch { throw new Error('the login service does not answer'); }
      if (res.status !== 200) throw new Error({ 400: 'the code is wrong, used, expired or for another app', 401: 'the service token is wrong' }[res.status] || 'the login service answered ' + res.status);
      const got = person.safeParse(await res.json().catch(() => null));
      if (!got.success) throw new Error('the login service answered without a person');
      return got.data;
    },
  };
}
module.exports = { createLoginService };
