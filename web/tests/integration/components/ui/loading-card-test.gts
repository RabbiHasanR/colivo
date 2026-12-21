import { module, test } from 'qunit';
import { tracked } from '@glimmer/tracking';
import { click, render, rerender, settled, waitFor } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import LoadingCard from 'colivo-web/components/ui/loading-card';

/** Reads the test answers or fails when it wants, one per call. */
function heldReads() {
  const reads: PromiseWithResolvers<string>[] = [];
  const load = () => {
    const read = Promise.withResolvers<string>();
    reads.push(read);
    return read.promise;
  };
  return { reads, load };
}

module('Integration | Component | ui/loading-card', function (hooks) {
  setupRenderingTest(hooks);

  test('it shows its title with a placeholder, then its content', async function (assert) {
    // GIVEN a card "Needs you" whose read has not been answered
    // WHEN  it renders, then the read answers "2 waiting"
    // THEN  it shows its title and a placeholder, then only its content
    const { reads, load } = heldReads();
    void render(
      <template>
        <LoadingCard @title="Needs you" @load={{load}} as |read|>
          <p data-test-content>{{read}}</p>
        </LoadingCard>
      </template>,
    );
    await waitFor('[data-test-loading]');

    assert.dom('[data-test-loading] h2').hasText('Needs you');
    assert.dom('[data-test-content]').doesNotExist();

    reads[0]!.resolve('2 waiting');
    await settled();

    assert.dom('[data-test-content]').hasText('2 waiting');
    assert.dom('[data-test-loading]').doesNotExist();
  });

  test('a read that fails says so under its title, and Try again reads once more', async function (assert) {
    // GIVEN a card "Needs you" whose read fails
    // WHEN  it renders, then I press Try again and the read answers
    // THEN  it says "Couldn't load this."; then it shows its content
    const { reads, load } = heldReads();
    void render(
      <template>
        <LoadingCard @title="Needs you" @load={{load}} as |read|>
          <p data-test-content>{{read}}</p>
        </LoadingCard>
      </template>,
    );
    await waitFor('[data-test-loading]');
    reads[0]!.reject(new Error('No answer'));
    await settled();

    assert.dom('[data-test-load-error] h2').hasText('Needs you');
    assert
      .dom('[data-test-load-error] [role="alert"]')
      .hasText("Couldn't load this.");

    void click('[data-test-try-again]');
    await waitFor('[data-test-loading]');
    reads[1]!.resolve('2 waiting');
    await settled();

    assert.dom('[data-test-content]').hasText('2 waiting');
    assert.dom('[data-test-load-error]').doesNotExist();
  });

  test('a card with its own loading look shows that, and still says when it fails', async function (assert) {
    // GIVEN a card that is often empty, "Your entries": while loading it
    //       shows nothing
    // WHEN  it renders, then its read fails
    // THEN  no placeholder shows; then it says "Couldn't load this."
    const { reads, load } = heldReads();
    void render(
      <template>
        <div data-test-page>
          <LoadingCard @title="Your entries" @load={{load}}>
            <:loading></:loading>
            <:default as |read|>{{read}}</:default>
          </LoadingCard>
        </div>
      </template>,
    );
    await waitFor('[data-test-page]');

    assert.dom('[data-test-page]').hasText('');
    assert.dom('[data-test-loading]').doesNotExist();

    reads[0]!.reject(new Error('No answer'));
    await settled();

    assert.dom('[data-test-load-error]').includesText("Couldn't load this.");
  });

  test('an answer that arrives after the card closed is not shown', async function (assert) {
    // GIVEN two cards with the same read; one closed before its answer
    // WHEN  both reads answer
    // THEN  only the open card puts its answer on screen
    class Page {
      @tracked open = true;
    }
    const page = new Page();
    const closing = heldReads();
    const staying = heldReads();
    const shown: string[] = [];
    const show = (read: string) => void shown.push(read);
    void render(
      <template>
        <LoadingCard @title="Stays" @load={{staying.load}} @show={{show}} />
        {{#if page.open}}
          <LoadingCard @title="Closes" @load={{closing.load}} @show={{show}} />
        {{/if}}
      </template>,
    );
    await waitFor('[data-test-loading]');
    page.open = false;
    await rerender();
    staying.reads[0]?.resolve('stays');
    closing.reads[0]?.resolve('closed');
    await settled();

    assert.deepEqual(shown, ['stays']);
  });
});
