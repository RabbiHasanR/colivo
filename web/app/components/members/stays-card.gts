import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member, Stay, Stays, StaysChanged } from '../../services/members';
import { mealsChangedText, stayRows } from '../../utils/stays';
import { eq } from '../../utils/template';
import Button from '../ui/button';
import Card from '../ui/card';
import ConfirmDialog from '../ui/confirm-dialog';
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
  @service declare members: MembersService;

  /** The stay whose dates are being changed, if any. */
  @tracked changing: Stay | null = null;
  /** The stay whose leaving is being undone, if any. */
  @tracked undoing: Stay | null = null;
  /** The last change's answer, and the stays it changed. */
  @tracked changed: StaysChanged | null = null;
  @tracked changedFrom: Stays | null = null;

  /** The last change's answer, unless the stays were read again since. */
  get answer(): StaysChanged | null {
    return this.changedFrom === this.args.stays ? this.changed : null;
  }

  get current(): Stays {
    return this.answer ?? this.args.stays;
  }

  @action change(stay: Stay): void {
    this.changing = stay;
  }

  /** Whether the leaving undone is their last: no later stay (B16). */
  get undoingLast(): boolean {
    return this.undoing === this.current.stays[0];
  }

  @action askToUndo(stay: Stay): void {
    this.undoing = stay;
  }

  @action close(): void {
    this.changing = null;
    this.undoing = null;
  }

  @action done(answer: StaysChanged): void {
    this.changed = answer;
    this.changedFrom = this.args.stays;
    this.close();
  }

  /** Undo the leaving asked about; a refusal stays in the dialog. */
  @action
  async undo(): Promise<void> {
    const stay = this.undoing!;
    this.done(
      await this.members.undoLeaving(this.args.member.id, stay.id, {
        meals: [],
      }),
    );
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
          {{#each (stayRows this.current.stays) as |row|}}
            <li
              class="flex min-h-touch flex-wrap items-center justify-between gap-x-3 gap-y-1 py-2"
              data-test-stay-row={{row.kind}}
            >
              <span class="flex min-w-0 flex-col">
                <span class="text-xs text-muted">{{row.label}}</span>
                {{#if (eq row.kind "stay")}}
                  <span class="text-sm" data-test-stay>{{row.dates}}</span>
                {{else}}
                  <span class="text-sm" data-test-away>{{row.dates}}</span>
                {{/if}}
              </span>
              {{#if this.current.editable}}
                {{#if (eq row.kind "stay")}}
                  <Button
                    @variant="link"
                    data-test-change-stay
                    {{on "click" (fn this.change row.stay)}}
                  >Change dates</Button>
                {{else}}
                  <Button
                    @variant="link"
                    data-test-undo-leaving
                    {{on "click" (fn this.askToUndo row.stay)}}
                  >Undo leaving</Button>
                {{/if}}
              {{/if}}
            </li>
          {{/each}}
        </ul>
      {{else}}
        <p class="text-sm text-muted" data-test-no-stays>No stays</p>
      {{/if}}
      {{#if this.current.editable}}
        <p class="text-xs leading-normal text-muted" data-test-stays-help>
          Change dates fixes when a stay started or ended. Undo leaving means
          they never left: the days away become days here, with their usual
          meals.
        </p>
      {{/if}}
      {{#if this.answer}}
        {{#let (mealsChangedText this.answer) as |result|}}
          {{#if result}}
            <p class="text-sm text-muted" role="status" data-test-stays-result>
              {{result}}
            </p>
          {{/if}}
        {{/let}}
      {{/if}}
    </Card>
    {{#if this.undoing}}
      <ConfirmDialog
        @title="Undo leaving?"
        @confirm="Undo leaving"
        @onConfirm={{this.undo}}
        @onCancel={{this.close}}
        data-test-undo-leaving-dialog
      >
        <p class="text-sm leading-normal text-muted">
          {{#if this.undoingLast}}
            {{@member.name}}
            is active again and can log in.
          {{else}}
            This stay and the next one become one. The days between come back.
          {{/if}}
        </p>
      </ConfirmDialog>
    {{/if}}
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
