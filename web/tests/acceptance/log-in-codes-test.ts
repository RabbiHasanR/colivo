import { module, test } from 'qunit';
import { click, currentURL, fillIn, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  codeSentBody,
  logInBody,
  loggedInAs,
  me,
  newHomeSetup,
  notLoggedIn,
  ourFlat,
} from 'colivo-web/tests/helpers/accounts';

module('Acceptance | log-in codes', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, notLoggedIn, newHomeSetup);

  test.todo(
    'acceptance: member sends a code, resends it at once and logs in with the new one',
    async function (assert) {
      // GIVEN the owner of "Our Flat" is logged out; each code sent replaces
      //       the last, so only the newest logs in
      // WHEN  they enter their phone and press Send code, press Resend code at
      //       once, and log in with the newest code
      // THEN  the code box appeared only after Send code, and they land on
      //       their home
      let sent = 0;
      worker.use(
        http.post('*/api/v1/auth/codes', () => {
          sent += 1;
          return HttpResponse.json(codeSentBody);
        }),
        http.post('*/api/v1/auth/log-in', async ({ request }) => {
          const { code } = (await request.json()) as { code: string };
          if (code !== `${sent}${sent}${sent}${sent}${sent}${sent}`) {
            return HttpResponse.json(
              {
                success: false,
                message: 'That code has expired.',
                errors: ['That code has expired.'],
                data: { reason: 'expired' },
              },
              { status: 400 },
            );
          }
          worker.use(loggedInAs('owner'));
          return HttpResponse.json(logInBody([ourFlat], me('owner')));
        }),
      );

      await visit('/log-in');
      assert.dom('[data-test-code-field]').doesNotExist();
      await fillIn('[data-test-log-in-contact]', '01712 345678');
      await click('[data-test-log-in-send-code]');
      await click('[data-test-resend]');
      await fillIn('[data-test-code-field]', '222222');
      await click('[data-test-log-in-submit]');

      assert.strictEqual(currentURL(), '/');
    },
  );
});
