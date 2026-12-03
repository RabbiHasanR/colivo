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
import { member, type Member } from 'colivo-web/tests/helpers/members';
import { pngFile, uploadLog, uploadsApi } from 'colivo-web/tests/helpers/files';
import IdDocumentEditor from 'colivo-web/components/members/id-document-editor';

module(
  'Integration | Component | members/id-document-editor',
  function (hooks) {
    setupRenderingTest(hooks);
    setupMsw(hooks);

    test("saves a member's ID document, then tells the page", async function (assert) {
      // GIVEN Maruf has no ID document; the API takes uploads and saves IDs
      // WHEN  the owner chooses Passport, number A1234567, uploads its photo
      //       page and presses Save ID
      // THEN  the passport is sent for Maruf, with no back, and the page is
      //       told of him with a passport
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
              data: member({ id_document_type: 'passport' }),
            });
          },
        ),
      );
      const maruf = member();
      let saved: Member | null = null;
      const onSaved = (changed: Member) => (saved = changed);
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
            front_id: log.uploaded[0],
            back_id: null,
          },
        ],
      ]);
      assert.dom('[data-test-id-back]').doesNotExist('a passport has no back');
      assert.strictEqual(
        (saved as Member | null)?.id_document_type,
        'passport',
      );
    });
  },
);
