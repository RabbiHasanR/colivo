import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me, meBody } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadLog, uploadsApi } from 'colivo-web/tests/helpers/files';
import FirstLogInCheck from 'colivo-web/components/auth/first-log-in-check';

module('Integration | Component | auth/first-log-in-check', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('adds a photo, if they want one', async function (assert) {
    // GIVEN Maruf's first log-in check; the API takes uploads and photos
    // WHEN  he presses "+ Add a photo (optional)" and chooses one
    // THEN  it is sent as his photo, before he goes on
    const log = uploadLog();
    const sent: unknown[] = [];
    worker.use(
      ...uploadsApi(log),
      http.put('*/api/v1/me/photo', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(meBody('member', { details_checked: false }));
      }),
    );
    const maruf = me('member', { details_checked: false });
    const onChecked = () => {};
    await render(
      <template>
        <FirstLogInCheck @me={{maruf}} @onChecked={{onChecked}} />
      </template>,
    );

    assert
      .dom('[data-test-first-log-in-photo]')
      .hasText('+ Add a photo (optional)');
    await triggerEvent('[data-test-first-log-in-photo] input', 'change', {
      files: [pngFile('maruf.png')],
    });

    assert.deepEqual(sent, [{ attachment_id: log.uploaded[0] }]);
  });

  test('shows where they were added, then sends their name', async function (assert) {
    // GIVEN Maruf was added to "Our Flat" as a member from 1 Sep 2026 by
    //       Rabbi Hasan, and hasn't checked his details
    // WHEN  his first log-in check is shown, he fixes his name and goes on
    // THEN  it shows the home, role, join date and who added him, sends his
    //       name, and tells the page he's done
    const sent: unknown[] = [];
    worker.use(
      http.patch('*/api/v1/me', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(meBody('member', { name: 'Maruf Hossain' }));
      }),
    );
    const maruf = me('member', { details_checked: false });
    let checked = false;
    const onChecked = () => (checked = true);
    await render(
      <template>
        <FirstLogInCheck @me={{maruf}} @onChecked={{onChecked}} />
      </template>,
    );

    assert
      .dom('[data-test-first-log-in-check]')
      .includesText('You were added to')
      .includesText('Our Flat')
      .includesText('Member')
      .includesText('From 1 Sep 2026')
      .includesText('Added by Rabbi Hasan');
    assert.dom('[data-test-first-log-in-name]').hasValue('Maruf');
    await fillIn('[data-test-first-log-in-name]', 'Maruf Hossain');
    await click('[data-test-go-to-my-home]');

    assert.deepEqual(sent, [{ name: 'Maruf Hossain' }]);
    assert.true(checked);
  });

  test('shows the room they were put in', async function (assert) {
    // GIVEN Maruf was added to Our Flat in Room B
    // WHEN  his first log-in check is shown
    // THEN  it shows Room B with his role
    const maruf = me('member', {
      details_checked: false,
      room: {
        id: '01a1fd00-0000-7000-8000-0000000000b2',
        name: 'Room B',
        since: '2026-11-01',
        leaves_on: null,
      },
    });
    const onChecked = () => {};
    await render(
      <template>
        <FirstLogInCheck @me={{maruf}} @onChecked={{onChecked}} />
      </template>,
    );

    assert.dom('[data-test-first-log-in-room]').hasText('Room B');
  });
});
