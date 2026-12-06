import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { mealSessionsApi } from 'colivo-web/tests/helpers/meals';
import {
  homeRulesApi,
  ourRules,
  roomB,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';

module('Acceptance | rent basis', function (hooks) {
  setupApplicationTest(hooks);
  // Home rules reads the meal sessions too (Phase 3).
  setupMsw(hooks, newHomeSetup, ...mealSessionsApi());

  test('acceptance: owner shares rent equally and sees each share on Rooms', async function (assert) {
    // GIVEN the owner of "Our Flat", whose rules share rent by room; 4
    //       members live there and the landlord's rent is ৳15,645
    // WHEN  they choose Everyone equally, save the rules and open Rooms
    // THEN  Everyone equally was sent, and Rooms shows the landlord's rent
    //       shared by the 4 members: ৳3,911.25 each
    const sent: unknown[] = [];
    worker.use(
      loggedInAs('owner'),
      http.put('*/api/v1/home/rules', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...homeRulesApi(ourRules),
      http.get('*/api/v1/rooms', () =>
        HttpResponse.json({
          success: true,
          message: 'Rooms',
          data: roomsBody([{ ...roomB, each_pays: '3911.25' }], {
            rent_basis: 'equal',
            members: 4,
            share: '3911.25',
            landlord_rent: '15645.00',
          }),
        }),
      ),
    );

    await visit('/settings');
    await click('[data-test-rule="rent_basis"] [data-test-choice="equal"]');
    await click('[data-test-save-rules]');
    await visit('/settings/rooms');

    assert.strictEqual(
      (sent[0] as { rent_basis?: string } | undefined)?.rent_basis,
      'equal',
    );
    assert
      .dom('[data-test-rooms-share]')
      .hasText('Landlord rent ৳15,645 shared by 4 members: ৳3,911.25 each');
  });
});
