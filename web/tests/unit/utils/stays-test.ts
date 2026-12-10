import { module, test } from 'qunit';
import { stayText } from 'colivo-web/utils/stays';

module('Unit | Utils | stays', function () {
  test('stayText writes a stay as the Stays card shows it', function (assert) {
    // GIVEN an open stay and one that ended when they left
    // WHEN  each is written for the card
    // THEN  the open one runs to "now"; the ended one names the day they left
    assert.strictEqual(
      stayText({ starts_on: '2026-12-03', ends_on: null }),
      '3 Dec 2026 – now',
    );
    assert.strictEqual(
      stayText({ starts_on: '2026-09-01', ends_on: '2026-12-02' }),
      '1 Sep 2026 – left 2 Dec 2026',
    );
  });
});
