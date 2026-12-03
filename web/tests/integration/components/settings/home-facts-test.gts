import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { publicHome } from 'colivo-web/tests/helpers/contacts';
import HomeFacts from 'colivo-web/components/settings/home-facts';

/** Each fact on the page, by its label. */
function facts(): Record<string, string> {
  const shown: Record<string, string> = {};
  for (const each of document.querySelectorAll('[data-test-fact]')) {
    shown[each.getAttribute('data-test-fact') ?? ''] =
      each.textContent?.trim() ?? '';
  }
  return shown;
}

module('Integration | Component | settings/home-facts', function (hooks) {
  setupRenderingTest(hooks);

  test("shows the home, the lease and the landlord's name as text", async function (assert) {
    // GIVEN "Our Flat" with everything set, as a member gets it
    // WHEN  Home & landlord is shown to the member
    // THEN  each fact is there as text, with no field, and no button but the
    //       photo, which opens full size
    const home = publicHome({
      photos: [{ id: 'photo', url: 'data:image/png;base64,' }],
    });

    await render(<template><HomeFacts @home={{home}} /></template>);

    assert.deepEqual(facts(), {
      'Home name': 'Our Flat',
      'Home ID': 'OF-4827',
      Address: 'House 12, Road 5, Mirpur',
      Landlord: 'Nurul Hossain',
      'Monthly rent': '৳15,645',
      'Lease started': '1 Jan 2025',
    });
    assert.dom('[data-test-home-photo]').exists({ count: 1 });
    assert.dom('input').doesNotExist();
    assert.dom('button').exists({ count: 1 });
    await click('[data-test-view-home-photo]');
    assert.dom('[data-test-photo-dialog] > img').exists();
  });

  test('says "Not added yet" for what the owner hasn\'t set', async function (assert) {
    // GIVEN a new home: only its name and Home ID
    // WHEN  Home & landlord is shown to the member
    // THEN  the address, landlord, rent and lease say "Not added yet"
    const home = publicHome({
      address: null,
      landlord_name: null,
      rent: null,
      lease_started_on: null,
    });

    await render(<template><HomeFacts @home={{home}} /></template>);

    const { Address, Landlord, ...others } = facts();
    assert.deepEqual(
      [Address, Landlord, others['Monthly rent'], others['Lease started']],
      Array(4).fill('Not added yet'),
    );
  });
});
