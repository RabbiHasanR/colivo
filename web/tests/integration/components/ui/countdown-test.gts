import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { codeTimerReads, setupClock } from 'colivo-web/tests/helpers/clock';
import { endsAt } from 'colivo-web/utils/countdown';
import Countdown from 'colivo-web/components/ui/countdown';

module('Integration | Component | ui/countdown', function (hooks) {
  setupRenderingTest(hooks);
  const clock = setupClock(hooks);

  test('is right after the tab was in the background', async function (assert) {
    // GIVEN a countdown from 5:00
    // WHEN  three minutes pass with no tick (browsers slow a hidden tab's
    //       timers down), and then one comes
    // THEN  it shows 2:00, not 4:59
    const until = endsAt(300);
    await render(
      <template>
        <Countdown @until={{until}} as |left|>
          <span data-test-code-timer>{{left}}</span>
        </Countdown>
      </template>,
    );
    assert.dom('[data-test-code-timer]').hasText('5:00');

    clock.forward(3);

    await codeTimerReads(/^(2:00|1:59)$/);
  });
});
