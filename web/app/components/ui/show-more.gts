import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { on } from '@ember/modifier';
import { action } from '@ember/object';
import { modifier } from 'ember-modifier';
import { ApiError } from '../../utils/api-error';
import Button from './button';
import FormError from './form-error';

/** Calls back once the element is on screen, or will be a little further down. */
const whenNear = modifier((element: Element, [onNear]: [() => unknown]) => {
  const observer = new IntersectionObserver(
    ([seen]) => {
      if (seen?.isIntersecting) onNear();
    },
    { rootMargin: '400px 0px' },
  );
  observer.observe(element);
  return () => observer.disconnect();
});

interface ShowMoreSignature {
  Args: {
    /** Reads the next page and puts it on screen. */
    onMore: () => Promise<void>;
    /** Said when it can't be read. */
    error: string;
  };
}

/**
 * The end of a list that comes in pages, shown while there are more: the next
 * page loads as it comes near (Phase 5, B98). The button is for the keyboard,
 * and to try again: after a failed read nothing loads until it is pressed.
 */
export default class ShowMore extends Component<ShowMoreSignature> {
  @tracked reading = false;
  @tracked failed = false;

  /** Asked for again after each page: the end may still be near. */
  get loadsItself(): boolean {
    return !this.reading && !this.failed;
  }

  @action async more(): Promise<void> {
    if (this.reading) return;
    this.reading = true;
    this.failed = false;
    try {
      await this.args.onMore();
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      this.failed = true;
    } finally {
      this.reading = false;
    }
  }

  <template>
    <div class="flex flex-col items-center gap-2">
      {{#if this.loadsItself}}
        <span aria-hidden="true" {{whenNear this.more}}></span>
      {{/if}}
      <Button
        @variant="secondary"
        disabled={{this.reading}}
        {{on "click" this.more}}
        data-test-show-more
      >{{if this.reading "Loading…" "Show more"}}</Button>
      {{#if this.failed}}
        <FormError data-test-couldnt-read>{{@error}}</FormError>
      {{/if}}
    </div>
  </template>
}
