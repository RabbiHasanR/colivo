import { module, test } from 'qunit';
import { click, render, triggerEvent } from '@ember/test-helpers';
import { http } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { room, roomsApi } from 'colivo-web/tests/helpers/rooms';
import {
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';
import RoomPhotos from 'colivo-web/components/settings/room-photos';

/** Room B with photos `1` to `count`. */
function roomWith(count: number) {
  const ids = Array.from({ length: count }, (_, at) => `photo-${at + 1}`);
  return room({ photos: ids.map((id) => ({ id, url: viewUrl(id) })) });
}

/** The photos shown, by their links. */
function shown(): Array<string | null> {
  return [...document.querySelectorAll('[data-test-photo]')].map((each) =>
    each.getAttribute('src'),
  );
}

module('Integration | Component | settings/room-photos', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('photos picked together are one save, and there is no "+" at the most', async function (assert) {
    // GIVEN Room B has 3 photos of at most 5
    // WHEN  the owner picks two more together
    // THEN  both go in one save, all 5 show, and the "+" tile is gone
    const uploads = uploadLog();
    const log = requestLog();
    const roomB = roomWith(3);
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      http.post('*/api/v1/rooms/:id/photos', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...uploadsApi(uploads),
      ...roomsApi([roomB]),
    );
    await render(
      <template>
        <RoomPhotos @room={{roomB}} @most={{5}} @canChange={{true}} />
      </template>,
    );
    assert.dom('[data-test-photos-count]').hasText('Room photos · 3 of 5');

    await triggerEvent('[data-test-add-photo] input', 'change', {
      files: [pngFile('bed.png'), pngFile('window.png')],
    });

    assert.deepEqual(sent, [{ attachment_ids: uploads.uploaded }]);
    assert.deepEqual(
      (await log.sent()).filter((each) => !each.includes('attachments')),
      [`POST rooms/${roomB.id}/photos`],
    );
    assert.deepEqual(shown(), [
      ...roomB.photos.map(({ url }) => url),
      ...uploads.uploaded.map(viewUrl),
    ]);
    assert.dom('[data-test-photos-count]').hasText('Room photos · 5 of 5');
    assert.dom('[data-test-add-photo]').doesNotExist();
  });

  test('× removes only that photo, after a confirm', async function (assert) {
    // GIVEN Room B has 2 photos
    // WHEN  the owner presses × on the first and then Cancel, and then × and
    //       Remove
    // THEN  both stay after Cancel; after Remove only the second is left
    const roomB = roomWith(2);
    worker.use(...roomsApi([roomB]));
    await render(
      <template>
        <RoomPhotos @room={{roomB}} @most={{5}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-remove-photo="photo-1"]');
    assert
      .dom('[data-test-remove-photo-dialog] img')
      .hasAttribute('src', viewUrl('photo-1'));
    await click('[data-test-confirm-cancel]');
    assert.strictEqual(shown().length, 2);

    await click('[data-test-remove-photo="photo-1"]');
    await click('[data-test-confirm]');

    assert.deepEqual(shown(), [viewUrl('photo-2')]);
    assert.dom('[data-test-remove-photo-dialog]').doesNotExist();
  });

  test('a member opens a photo full size, and changes nothing', async function (assert) {
    // GIVEN Room B has 2 photos
    // WHEN  a member clicks the second
    // THEN  that one opens full size; there is no × and no "+"
    const roomB = roomWith(2);
    await render(
      <template>
        <RoomPhotos @room={{roomB}} @most={{5}} @canChange={{false}} />
      </template>,
    );

    await click('[data-test-view-photo="photo-2"]');

    assert
      .dom('[data-test-photo-dialog] img')
      .hasAttribute('src', viewUrl('photo-2'));
    assert.dom('[data-test-remove-photo]').doesNotExist();
    assert.dom('[data-test-add-photo]').doesNotExist();
  });
});
