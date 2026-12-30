import { module, test } from 'qunit';
import { whoHoldsText } from 'colivo-web/utils/funds';
import {
  HIJAM,
  MARUF,
  holder,
  newSofa,
  shopper,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';

module('Unit | Utility | funds', function () {
  const noCash = holder(owner, '0.00', 'owner');
  const cases = [
    {
      who: 'me first, whoever else has some',
      fund: { holders: [holder(MARUF, '1000.00'), holder(owner, '3000.00')] },
      words: 'you hold ৳3,000',
    },
    {
      who: 'one other person',
      fund: { holders: [noCash, holder(MARUF, '1200.00')] },
      words: 'Maruf holds it',
    },
    {
      who: 'two others',
      fund: { holders: [holder(HIJAM, '500.00'), holder(MARUF, '700.00')] },
      words: 'Hijam and Maruf hold it',
    },
    {
      who: 'someone given all of it',
      fund: { holders: [noCash], with_shoppers: [shopper(MARUF, '600.00')] },
      words: 'Maruf holds it',
    },
    {
      who: 'someone who holds some and was given some, once',
      fund: {
        holders: [holder(MARUF, '100.00')],
        with_shoppers: [shopper(MARUF, '600.00')],
      },
      words: 'Maruf holds it',
    },
    {
      who: 'me, given some',
      fund: { with_shoppers: [shopper(owner, '600.00')] },
      words: 'you hold ৳600',
    },
    { who: 'nobody', fund: { holders: [noCash] }, words: '' },
  ];
  for (const { who, fund, words } of cases) {
    test(`a new fund's line says who holds it: ${who}`, function (assert) {
      // GIVEN a fund whose cash is with: ${who}
      // WHEN  Rabbi (owner) reads its line
      // THEN  it says so in a few words, or nothing at ৳0
      assert.strictEqual(whoHoldsText(newSofa(fund), owner.id), words);
    });
  }
});
