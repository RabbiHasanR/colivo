import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member, type Member } from 'colivo-web/tests/helpers/members';
import RoleEditor from 'colivo-web/components/members/role-editor';

module('Integration | Component | members/role-editor', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("Remove manager shows the API's refusal next to the button", async function (assert) {
    // GIVEN Hijam, a manager who still holds ৳500, so the API refuses to
    //       make them a member
    // WHEN  the owner presses Remove manager
    // THEN  the API's words show next to the button, and the page is told
    //       nothing changed
    const words = 'Hijam still holds ৳500. They hand it over first.';
    worker.use(
      http.put('*/api/v1/members/:id/role', () =>
        HttpResponse.json(
          { success: false, message: words, errors: [words] },
          { status: 400 },
        ),
      ),
    );
    const hijam = member({ name: 'Hijam', role: 'manager' });
    const changed: Member[] = [];
    const onChanged = (each: Member) => changed.push(each);
    await render(
      <template>
        <RoleEditor @member={{hijam}} @onChanged={{onChanged}} />
      </template>,
    );

    await click('[data-test-role-change="Hijam"]');

    assert.dom('[data-test-role-error]').hasText(words);
    assert.deepEqual(changed, []);
  });
});
