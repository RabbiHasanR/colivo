import { module, test } from 'qunit';
import { render, triggerEvent } from '@ember/test-helpers';
import { http, HttpResponse, type RequestHandler } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  pngFile,
  STORAGE_URL,
  uploadLog,
  uploadsApi,
} from 'colivo-web/tests/helpers/files';
import FilePicker, {
  type Uploaded,
} from 'colivo-web/components/files/file-picker';

module('Integration | Component | files/file-picker', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('uploads the chosen file in two requests, then reports it', async function (assert) {
    // GIVEN a picker for an ID document image
    // WHEN  front.png (1 KB) is chosen
    // THEN  its upload is started and it is sent to the storage, with no
    //       finish request (the record checks it, B66); the picker reports
    //       the attachment and the name
    const log = uploadLog();
    let finishRequests = 0;
    worker.use(
      http.post('*/api/v1/attachments/:id/finish', () => {
        finishRequests += 1;
        return HttpResponse.json({ success: true, message: 'ok', data: {} });
      }),
      ...uploadsApi(log),
    );
    let reported: Uploaded | null = null;
    const onUploaded = (uploaded: Uploaded) => (reported = uploaded);
    await render(
      <template>
        <FilePicker
          @purpose="id_document"
          @label="+ ID front"
          @onUploaded={{onUploaded}}
          data-test-picker
        />
      </template>,
    );

    await triggerEvent('[data-test-picker] input', 'change', {
      files: [pngFile('front.png')],
    });

    const id = log.started[0]?.id;
    assert.deepEqual(log.started, [
      {
        id: id!,
        purpose: 'id_document',
        content_type: 'image/png',
        size_bytes: 1024,
        filename: 'front.png',
      },
    ]);
    assert.deepEqual(log.stored, [`homes/home/${id}`]);
    assert.strictEqual(finishRequests, 0, 'no finish request');
    assert.deepEqual(reported, { id: id!, name: 'front.png' });
  });

  test('shows why a file is refused: before sending, by the API, or by the storage', async function (assert) {
    // GIVEN a picker for a profile photo
    // WHEN  a PDF is chosen; or a PNG the API refuses (400); or one the
    //       storage refuses (403)
    // THEN  the picker says why, and the PDF was never started
    const tooBig = 'That file is too big; the most is 5 MB.';
    const pdf = new File(['%PDF'], 'cv.pdf', { type: 'application/pdf' });
    const cases: Array<[string, File, RequestHandler[], string, number]> = [
      ['a PDF', pdf, [], 'Choose a JPEG, PNG or WebP image.', 0],
      [
        'the API',
        pngFile(),
        [
          http.post('*/api/v1/attachments', () =>
            HttpResponse.json(
              { success: false, message: tooBig, errors: [tooBig] },
              { status: 400 },
            ),
          ),
        ],
        tooBig,
        0,
      ],
      [
        'the storage',
        pngFile(),
        [http.post(STORAGE_URL, () => new HttpResponse(null, { status: 403 }))],
        "The file didn't upload. Try again.",
        1,
      ],
    ];

    for (const [name, file, handlers, message, started] of cases) {
      const log = uploadLog();
      worker.resetHandlers();
      worker.use(...handlers, ...uploadsApi(log));
      await render(
        <template>
          <FilePicker
            @purpose="profile_photo"
            @label="+ Add a photo"
            @onUploaded={{assert.notOk}}
            data-test-picker
          />
        </template>,
      );

      await triggerEvent('[data-test-picker] input', 'change', {
        files: [file],
      });

      assert.dom('[data-test-file-error]').hasText(message, name);
      assert.strictEqual(log.started.length, started, `${name}: started`);
    }
  });
});
