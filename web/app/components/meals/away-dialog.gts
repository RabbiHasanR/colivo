import Component from '@glimmer/component';
import type Owner from '@ember/owner';
import { tracked } from '@glimmer/tracking';
import { service } from '@ember/service';
import { waitForPromise } from '@ember/test-waiters';
import type MealsService from '../../services/meals';
import type { AwayDay } from '../../services/meals';
import { daysText } from '../../utils/meals';
import Button from '../ui/button';
import FormDialog from '../ui/form-dialog';

interface AwayDialogSignature {
  Args: {
    /** Today in the home: `2026-11-21`. */
    today: string;
    onClose: () => void;
  };
}

/** Away days as their line reads: "21–23 Nov · Visiting family". */
function awayText(away: AwayDay): string {
  const days = daysText(away.first_day, away.last_day);
  return away.note ? `${days} · ${away.note}` : days;
}

/** I'm away (B1): my away days, and adding them. */
export default class AwayDialog extends Component<AwayDialogSignature> {
  @service declare meals: MealsService;

  /** My away days; none until read. */
  @tracked list: AwayDay[] = [];

  constructor(owner: Owner, args: AwayDialogSignature['Args']) {
    super(owner, args);
    void this.readList();
  }

  /** Read my away days: from the cache while fresh. */
  async readList(): Promise<void> {
    // Tests wait for the read, as they wait for a request.
    this.list = await waitForPromise(this.meals.readAway());
  }

  <template>
    <FormDialog @title="I'm away" @onClose={{@onClose}} data-test-away-dialog>
      {{#each this.list as |away|}}
        <div
          class="flex flex-wrap items-center justify-between gap-x-3 text-sm"
          data-test-away-row={{away.id}}
        >
          <span>{{awayText away}}</span>
          <span class="flex gap-3">
            <Button
              @variant="link"
              data-test-away-change={{away.id}}
            >Change</Button>
            <Button
              @variant="link"
              data-test-away-cancel={{away.id}}
            >Cancel</Button>
          </span>
        </div>
      {{/each}}
    </FormDialog>
  </template>
}
