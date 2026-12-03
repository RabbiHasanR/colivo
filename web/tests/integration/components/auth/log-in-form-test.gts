import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { codeTimerReads, setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  codeSentBody,
  logInBody,
  me,
  ourFlat,
} from 'colivo-web/tests/helpers/accounts';
import LogInForm from 'colivo-web/components/auth/log-in-form';

/** Ask for a code for 01712 345678 and type `code`. */
async function sendCodeAndType(code: string): Promise<void> {
  await fillIn('[data-test-log-in-contact]', '01712 345678');
  await click('[data-test-log-in-send-code]');
  await fillIn('[data-test-code-field]', code);
}

module('Integration | Component | auth/log-in-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);
  const clock = setupClock(hooks);

  test('sends a code, then logs in with it', async function (assert) {
    // GIVEN the API sends a code and accepts it
    // WHEN  someone enters their phone, sends the code, types it and logs in
    // THEN  the code step says where it went, the contact and code are sent,
    //       and the page is told they are logged in
    const sent: unknown[] = [];
    worker.use(
      http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
      http.post('*/api/v1/auth/log-in', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(logInBody([ourFlat], me('owner')));
      }),
    );
    let loggedIn = false;
    const onLoggedIn = () => (loggedIn = true);
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await sendCodeAndType('123456');
    assert.dom('[data-test-code-sent-to]').hasText('Sent to 01712 345678');
    await click('[data-test-log-in-submit]');

    assert.deepEqual(sent, [{ contact: '01712 345678', code: '123456' }]);
    assert.true(loggedIn);
  });

  test('starts with only Phone or email and Send code', async function (assert) {
    // GIVEN nobody has asked for a code yet
    // WHEN  the log-in form opens
    // THEN  it shows Phone or email and Send code; no code box, Log in or
    //       Resend code yet
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    assert.dom('[data-test-log-in-contact]').exists();
    assert.dom('[data-test-log-in-send-code]').hasText('Send code');
    assert.dom('[data-test-code-field]').doesNotExist();
    assert.dom('[data-test-log-in-submit]').doesNotExist();
    assert.dom('[data-test-resend]').doesNotExist();
  });

  test('after Send code, shows the code step; Change goes back to the first step', async function (assert) {
    // GIVEN the API sends a code
    // WHEN  someone sends a code to 01712 345678, types 12, then presses Change
    // THEN  "Sent to 01712 345678" shows with Change, the code box, Log in
    //       and Resend code, and the phone is locked; Change brings back
    //       Phone or email and Send code, with the code cleared
    worker.use(
      http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await sendCodeAndType('12');
    assert.dom('[data-test-code-sent-to]').hasText('Sent to 01712 345678');
    assert.dom('[data-test-change-contact]').hasText('Change');
    assert.dom('[data-test-log-in-contact]').hasAttribute('readonly');
    assert.dom('[data-test-log-in-submit]').hasText('Log in');
    assert.dom('[data-test-resend]').exists();
    assert.dom('[data-test-log-in-send-code]').doesNotExist();
    await click('[data-test-change-contact]');

    assert.dom('[data-test-log-in-contact]').hasValue('01712 345678');
    assert.dom('[data-test-log-in-contact]').doesNotHaveAttribute('readonly');
    assert.dom('[data-test-log-in-send-code]').exists();
    assert.dom('[data-test-code-field]').doesNotExist();
    await click('[data-test-log-in-send-code]');
    assert.dom('[data-test-code-field]').hasValue('');
  });

  test('a refused code marks the code box as invalid', async function (assert) {
    // GIVEN the API refuses the code: once as wrong, once as expired
    // WHEN  someone sends a code, types it and logs in
    // THEN  the code box is marked invalid (brown border, read out as invalid)
    for (const reason of ['wrong', 'expired']) {
      worker.use(
        http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
        http.post('*/api/v1/auth/log-in', () =>
          HttpResponse.json(
            {
              success: false,
              message: 'That code was refused.',
              errors: ['That code was refused.'],
              data: { reason, tries_left: 3 },
            },
            { status: 400 },
          ),
        ),
      );
      const onLoggedIn = () => {};
      await render(
        <template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>,
      );
      await sendCodeAndType('111111');
      assert.dom('[data-test-code-field]').doesNotHaveAria('invalid', reason);
      await click('[data-test-log-in-submit]');

      assert.dom('[data-test-code-field]').hasAria('invalid', 'true', reason);
    }
  });

  test('asking for codes too often does not mark the code box invalid', async function (assert) {
    // GIVEN the API refuses to send a code: 5 were sent this hour
    // WHEN  someone enters their phone and presses "Send code"
    // THEN  the reason shows, but the code box is not marked invalid
    worker.use(
      http.post('*/api/v1/auth/codes', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Too many codes. Try again later.',
            errors: ['Too many codes. Try again later.'],
            data: { reason: 'hourly_limit', retry_in_seconds: 42 },
          },
          { status: 429 },
        ),
      ),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await fillIn('[data-test-log-in-contact]', '01712 345678');
    await click('[data-test-log-in-send-code]');

    assert.dom('[data-test-code-error]').exists();
    // Still on the first step: no code box to mark.
    assert.dom('[data-test-code-field]').doesNotExist();
  });

  test('an expired code says so and offers a new one', async function (assert) {
    // GIVEN the API says the typed code expired
    // WHEN  someone tries to log in with it, then presses Resend code
    // THEN  the form says the code expired, with no second button for a new
    //       one, and a new code is asked for
    let codeRequests = 0;
    worker.use(
      http.post('*/api/v1/auth/codes', () => {
        codeRequests += 1;
        return HttpResponse.json(codeSentBody);
      }),
      http.post('*/api/v1/auth/log-in', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'This code expired. Codes work for 5 minutes.',
            errors: ['This code expired. Codes work for 5 minutes.'],
            data: { reason: 'expired' },
          },
          { status: 400 },
        ),
      ),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await sendCodeAndType('123456');
    await click('[data-test-log-in-submit]');
    assert
      .dom('[data-test-code-error]')
      .hasText('This code expired. Codes work for 5 minutes.');
    assert.dom('[data-test-send-new-code]').doesNotExist();
    await click('[data-test-resend]');

    assert.strictEqual(codeRequests, 2, 'a new code was asked for');
  });

  test('a wrong code says how many tries are left', async function (assert) {
    // GIVEN the API refuses the typed code with 3 tries left
    // WHEN  someone tries to log in with it
    // THEN  the form says the code isn't right and how many tries are left
    worker.use(
      http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
      http.post('*/api/v1/auth/log-in', () =>
        HttpResponse.json(
          {
            success: false,
            message: "That code isn't right.",
            errors: ["That code isn't right."],
            data: { reason: 'wrong', tries_left: 3 },
          },
          { status: 400 },
        ),
      ),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await sendCodeAndType('111111');
    await click('[data-test-log-in-submit]');

    assert
      .dom('[data-test-code-error]')
      .hasText("That code isn't right. 3 tries left.");
  });

  test('a locked phone shows the wait and offers another phone or email', async function (assert) {
    // GIVEN the API says the phone is locked for 14:52 after 5 wrong codes
    // WHEN  someone tries to log in, then presses "Use a different phone or email"
    // THEN  the form says so with the wait, then goes back to the first step
    worker.use(
      http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
      http.post('*/api/v1/auth/log-in', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Too many wrong codes. Try again later.',
            errors: ['Too many wrong codes. Try again later.'],
            data: { reason: 'locked', retry_in_seconds: 892 },
          },
          { status: 429 },
        ),
      ),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await sendCodeAndType('111111');
    await click('[data-test-log-in-submit]');
    assert.dom('[data-test-code-error]').includesText('Too many wrong codes');
    assert.dom('[data-test-code-error]').includesText('try again in 14:52');
    await click('[data-test-use-different-contact]');

    assert.dom('[data-test-log-in-contact]').hasValue('');
    assert.dom('[data-test-code-field]').doesNotExist();
    assert.dom('[data-test-log-in-send-code]').exists();
  });

  test('Resend code sends a new code at once and says the old one is gone', async function (assert) {
    // GIVEN a code was just sent to 01712 345678
    // WHEN  "Resend code" is pressed at once
    // THEN  there was no wait to show; a second code is asked for, and the
    //       page says the old one no longer works
    let codeRequests = 0;
    worker.use(
      http.post('*/api/v1/auth/codes', () => {
        codeRequests += 1;
        return HttpResponse.json(codeSentBody);
      }),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await sendCodeAndType('');
    assert.dom('[data-test-resend-wait]').doesNotExist();
    await click('[data-test-resend]');

    assert.strictEqual(codeRequests, 2, 'two codes were asked for');
    assert.dom('[data-test-resend]').hasText('Resend code');
    assert
      .dom('[data-test-code-resent]')
      .hasText('New code sent to 01712 345678. The old one no longer works.');
  });

  test('counts down how long the code works; Resend code starts again, Change removes it', async function (assert) {
    // GIVEN the API sends codes that work for 5 minutes
    // WHEN  someone sends one, waits, resends it a minute later, then
    //       presses Change
    // THEN  it counts down from 5:00, starts again from 5:00, then is gone
    worker.use(
      http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);

    await sendCodeAndType('');
    assert.dom('[data-test-code-timer]').hasText('Code expires in 5:00');
    await codeTimerReads(/Code expires in 4:59/);
    clock.forward(1);
    await codeTimerReads(/Code expires in 3:5/);
    await click('[data-test-resend]');
    assert.dom('[data-test-code-timer]').hasText('Code expires in 5:00');
    await click('[data-test-change-contact]');

    assert.dom('[data-test-code-timer]').doesNotExist();
  });

  test('at 0:00 the code has expired, and Log in is off until a new one is sent', async function (assert) {
    // GIVEN a code was sent to 01712 345678
    // WHEN  five minutes pass, and then Resend code is pressed
    // THEN  it says the code expired, with Log in off; the new code turns it
    //       on again, from 5:00
    worker.use(
      http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
    );
    const onLoggedIn = () => {};
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);
    await sendCodeAndType('123456');
    assert.dom('[data-test-log-in-submit]').isEnabled();

    clock.forward(5);
    await codeTimerReads(/expired/);
    assert
      .dom('[data-test-code-timer]')
      .hasText('This code expired. Send a new one.');
    assert.dom('[data-test-log-in-submit]').isDisabled();
    await click('[data-test-resend]');

    assert.dom('[data-test-code-timer]').hasText('Code expires in 5:00');
    assert.dom('[data-test-log-in-submit]').isEnabled();
  });

  test('the old code after a resend: the newer one still counts down, and logs in', async function (assert) {
    // GIVEN a second code was sent, so the first (111111) is refused as
    //       expired and the second (222222) works
    // WHEN  someone types the first, then the second
    // THEN  it says the code expired, the countdown of the newer one stays,
    //       and the second logs in
    worker.use(
      http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
      http.post('*/api/v1/auth/log-in', async ({ request }) => {
        const { code } = (await request.json()) as { code: string };
        return code === '222222'
          ? HttpResponse.json(logInBody([ourFlat], me('owner')))
          : HttpResponse.json(
              {
                success: false,
                message: 'This code expired. Codes work for 5 minutes.',
                errors: ['This code expired. Codes work for 5 minutes.'],
                data: { reason: 'expired' },
              },
              { status: 400 },
            );
      }),
    );
    let loggedIn = false;
    const onLoggedIn = () => (loggedIn = true);
    await render(<template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>);
    await sendCodeAndType('');
    await click('[data-test-resend]');

    await fillIn('[data-test-code-field]', '111111');
    await click('[data-test-log-in-submit]');
    assert.dom('[data-test-code-error]').includesText('This code expired.');
    assert.dom('[data-test-code-timer]').includesText('Code expires in');
    await fillIn('[data-test-code-field]', '222222');
    await click('[data-test-log-in-submit]');

    assert.true(loggedIn);
  });

  for (const [reason, status, shown] of [
    ['locked', 429, false],
    ['hourly_limit', 429, true],
  ] as const) {
    test(`a refused code (${reason}) ${shown ? 'leaves' : 'removes'} the countdown`, async function (assert) {
      // GIVEN a code was sent; the API then refuses the log-in as locked, or
      //       the next code as over the hourly limit
      // WHEN  that answer comes
      // THEN  the countdown goes when the code can't be used any more, and
      //       stays when only a new one was refused
      const refuse = () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Refused.',
            errors: ['Refused.'],
            data: { reason, retry_in_seconds: 600 },
          },
          { status },
        );
      worker.use(
        http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
        http.post('*/api/v1/auth/log-in', refuse),
      );
      const onLoggedIn = () => {};
      await render(
        <template><LogInForm @onLoggedIn={{onLoggedIn}} /></template>,
      );
      await sendCodeAndType('123456');
      assert.dom('[data-test-code-timer]').exists('before the refusal');
      worker.use(http.post('*/api/v1/auth/codes', refuse));

      await click(
        reason === 'hourly_limit'
          ? '[data-test-resend]'
          : '[data-test-log-in-submit]',
      );

      assert.dom('[data-test-code-error]').exists();
      assert.dom('[data-test-code-timer]').exists({ count: shown ? 1 : 0 });
    });
  }
});
