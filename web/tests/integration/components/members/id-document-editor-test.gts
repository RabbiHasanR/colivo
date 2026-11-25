import { module, test } from 'qunit';
import {
  click,
  fillIn,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member } from 'colivo-web/tests/helpers/members';
import { pngFile, uploadLog, uploadsApi } from 'colivo-web/tests/helpers/files';
import IdDocumentEditor from 'colivo-web/components/members/id-document-editor';

module(
  'Integration | Component | members/id-document-editor',
  function (hooks) {
    setupRenderingTest(hooks);
    setupMsw(hooks);

    test("saves a member's ID document from the Edit tab, then tells the page", async function (assert) {
      // GIVEN Maruf has no ID document; the API takes uploads and saves IDs
      // WHEN  the owner chooses Passport, number A1234567, uploads its photo
      //       page and presses Save ID
      // THEN  the passport is sent for Maruf, with no back, and the page is told
      const log = uploadLog();
      const sent: unknown[] = [];
      worker.use(
        ...uploadsApi(log),
        http.put(
          '*/api/v1/members/:id/id-document',
          async ({ params, request }) => {
            sent.push([params['id'], await request.json()]);
            return HttpResponse.json({
              success: true,
              message: 'ID document saved',
              data: {
                id: 'doc',
                doc_type: 'passport',
                number: 'A1234567',
                front_id: log.finished[0]!,
                back_id: null,
                created_at: '2026-11-21T10:00:00Z',
              },
            });
          },
        ),
      );
      const maruf = member();
      let saved = 0;
      const onSaved = () => (saved += 1);
      await render(
        <template>
          <IdDocumentEditor @member={{maruf}} @onSaved={{onSaved}} />
        </template>,
      );

      await select('[data-test-id-type]', 'passport');
      await fillIn('[data-test-id-number]', 'A1234567');
      await triggerEvent('[data-test-id-front] input', 'change', {
        files: [pngFile('passport.png')],
      });
      await click('[data-test-id-document-save]');

      assert.deepEqual(sent, [
        [
          maruf.id,
          {
            doc_type: 'passport',
            number: 'A1234567',
            front_id: log.finished[0],
            back_id: null,
          },
        ],
      ]);
      assert.dom('[data-test-id-back]').doesNotExist('a passport has no back');
      assert.strictEqual(saved, 1);
    });
  },
);
