import { module, test } from 'qunit';
import { checkFile, type FilePurpose } from 'colivo-web/utils/files';

const MB = 1024 * 1024;

module('Unit | Utils | files', function () {
  test('checkFile refuses a type or size its purpose does not allow, before any upload', function (assert) {
    // GIVEN a file chosen for a purpose
    // WHEN  it is checked before uploading
    // THEN  another type or a file over the limit is refused with the API's
    //       words; an allowed one passes
    const cases: Array<[FilePurpose, string, number, string | null]> = [
      [
        'profile_photo',
        'application/pdf',
        MB,
        'Choose a JPEG, PNG or WebP image.',
      ],
      [
        'profile_photo',
        'image/png',
        6 * MB,
        'That file is too big; the most is 5 MB.',
      ],
      ['id_document', 'image/jpeg', 5 * MB, null],
      ['contact_document', 'application/pdf', 10 * MB, null],
      [
        'contact_document',
        'application/x-msdownload',
        MB,
        'Choose a PDF, or a JPEG, PNG or WebP image.',
      ],
    ];

    for (const [purpose, type, size, refusal] of cases) {
      assert.strictEqual(
        checkFile(purpose, { type, size }),
        refusal,
        `${purpose} ${type} ${size}`,
      );
    }
  });
});
