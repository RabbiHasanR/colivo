import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { isDestroying } from '@ember/destroyable';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { waitForPromise } from '@ember/test-waiters';
import { getPromiseState } from '@warp-drive/ember';
import Button from './button';
import Card from './card';

interface LoadingCardSignature<T> {
  Args: {
    /** The card's heading, while it loads or when it can't. */
    title: string;
    /** Reads what the card shows: when it opens, and on Try again. */
    load: () => Promise<T>;
    /** Puts what was read on screen; not called once the card is closed. */
    show?: (read: T) => void;
  };
  Blocks: {
    /** The card itself, once read. */
    default: [read: T];
    /** Its look while loading, instead of a heading with grey bars. */
    loading: [];
  };
}

/**
 * A card that reads its own data, so the page around it shows at once
 * (Phase 4, B63). When the read fails it says so, with Try again.
 *
 *   <LoadingCard @title="Needs you" @load={{this.readWaiting}}>
 *     <NeedsYou />
 *   </LoadingCard>
 */
export default class LoadingCard<T> extends Component<LoadingCardSignature<T>> {
  @tracked read = this.start();

  private start(): Promise<T> {
    const { load, show } = this.args;
    return waitForPromise(
      load().then((read) => {
        if (!isDestroying(this)) show?.(read);
        return read;
      }),
    );
  }

  @action tryAgain(): void {
    this.read = this.start();
  }

  <template>
    {{#let (getPromiseState this.read) as |state|}}
      {{#if state.isPending}}
        {{#if (has-block "loading")}}
          {{yield to="loading"}}
        {{else}}
          <Card
            class="flex min-w-0 flex-col gap-3 p-4"
            aria-busy="true"
            data-test-loading
          >
            <h2 class="font-sans text-base font-semibold">{{@title}}</h2>
            <div class="h-3.5 w-3/4 rounded-full bg-page"></div>
            <div class="h-3.5 w-1/2 rounded-full bg-page"></div>
          </Card>
        {{/if}}
      {{else if state.isError}}
        <Card
          class="flex min-w-0 flex-col items-start gap-1 p-4"
          data-test-load-error
        >
          <h2 class="font-sans text-base font-semibold">{{@title}}</h2>
          <p role="alert" class="text-sm text-muted">Couldn't load this.</p>
          <Button
            @variant="link"
            class="-mb-2 -ml-1"
            data-test-try-again
            {{on "click" this.tryAgain}}
          >Try again</Button>
        </Card>
      {{else}}
        {{yield state.value}}
      {{/if}}
    {{/let}}
  </template>
}
