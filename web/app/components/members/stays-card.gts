import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import type { Member, Stay, Stays, StaysChanged } from '../../services/members';
import { mealsChangedText, stayText } from '../../utils/stays';
import Button from '../ui/button';
import Card from '../ui/card';
import ChangeStayDialog from './change-stay-dialog';

interface StaysCardSignature {
  Args: { member: Member; stays: Stays };
}

/**
 * A member's stays, latest first, for the owner and managers (B4), each
 * with Change dates for whoever may change them (B6, B9). Not in colivo-design: it sits below the Member
 * card and follows its look.
 */
export default class StaysCard extends Component<StaysCardSignature> {
  /** The stay whose dates are being changed, if any. */
  @tracked changing: Stay | null = null;
  /** The last change's answer: the stays as they are now. */
  @tracked changed: StaysChanged | null = null;

  get current(): Stays {
    return this.changed ?? this.args.stays;
  }

  @action change(stay: Stay): void {
    this.changing = stay;
  }

  @action close(): void {
    this.changing = null;
  }

  @action done(answer: StaysChanged): void {
    this.changed = answer;
    this.changing = null;
  }

  <template>
    <Card
      class="flex min-w-0 flex-col gap-3 p-4"
      aria-labelledby="stays-card-title"
      data-test-stays-card
    >
      <h2 id="stays-card-title" class="font-sans text-[17px] font-semibold">
        Stays
      </h2>
      {{#if this.current.stays.length}}
        <ul class="flex flex-col divide-y divide-line">
          {{#each this.current.stays as |stay|}}
            <li class="flex min-h-touch items-center justify-between gap-3">
              <span class="text-sm" data-test-stay>{{stayText stay}}</span>
              {{#if this.current.editable}}
                <Button
                  @variant="link"
                  data-test-change-stay
                  {{on "click" (fn this.change stay)}}
                >Change dates</Button>
              {{/if}}
            </li>
          {{/each}}
        </ul>
      {{else}}
        <p class="text-sm text-muted" data-test-no-stays>No stays</p>
      {{/if}}
      {{#if this.changed}}
        {{#let (mealsChangedText this.changed) as |result|}}
          {{#if result}}
            <p class="text-sm text-muted" role="status" data-test-stays-result>
              {{result}}
            </p>
          {{/if}}
        {{/let}}
      {{/if}}
    </Card>
    {{#if this.changing}}
      <ChangeStayDialog
        @member={{@member}}
        @stay={{this.changing}}
        @onDone={{this.done}}
        @onCancel={{this.close}}
      />
    {{/if}}
  </template>
}
