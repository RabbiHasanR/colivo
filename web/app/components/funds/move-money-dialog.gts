import Component from '@glimmer/component';
import { service } from '@ember/service';
import type { Entry } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import { heldBy, homeFirst } from '../../utils/funds';
import FormDialog from '../ui/form-dialog';
import LoadingCard from '../ui/loading-card';
import PutInForm from './put-in-form';

/** What the forms choose from. */
interface Choices {
  /** The current members; none for someone who holds no fund. */
  members: Array<{ id: string; name: string }>;
}

interface MoveMoneyDialogSignature {
  Args: {
    /** The fund it opens on, by its kind. */
    fund?: string | null;
    onClose: () => void;
    /** Called once the money is saved. */
    onSaved: (saved: Entry) => void;
  };
}

/**
 * Move money (Phase 5, B64): the one form for money that stays with someone
 * at home. It reads what it chooses from as it opens.
 */
export default class MoveMoneyDialog extends Component<MoveMoneyDialogSignature> {
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  get shown(): Fund[] {
    return homeFirst(this.funds.shown);
  }

  /** The owner, managers and fund keepers take other people's money (B65). */
  get holdsFund(): boolean {
    const myId = this.session.me?.membership.id ?? '';
    return this.shown.some((fund) => heldBy(fund, myId));
  }

  readChoices = async (): Promise<Choices> => ({
    members: this.holdsFund ? await this.members.current() : [],
  });

  <template>
    <FormDialog
      @title="Move money"
      @onClose={{@onClose}}
      data-test-move-money-dialog
    >
      <div class="flex flex-col gap-3">
        <p class="-mt-3 text-[13px] text-muted">Money that stays with someone at
          home.</p>
        <LoadingCard
          @title="Move money"
          @load={{this.readChoices}}
          as |choices|
        >
          <PutInForm
            @funds={{this.shown}}
            @fund={{@fund}}
            @members={{choices.members}}
            @onSaved={{@onSaved}}
          />
        </LoadingCard>
      </div>
    </FormDialog>
  </template>
}
