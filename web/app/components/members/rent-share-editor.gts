import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member } from '../../services/members';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Checkbox from '../ui/checkbox';
import FormError from '../ui/form-error';

interface RentShareEditorSignature {
  Element: HTMLDivElement;
  Args: { member: Member };
}

/**
 * Whether a member with no room shares the rent (B128), for the owner: saved
 * as it is ticked, from this month.
 */
export default class RentShareEditor extends Component<RentShareEditorSignature> {
  @service declare members: MembersService;

  /** As last ticked here; until then, as the member is. */
  @tracked ticked: boolean | null = null;
  @tracked refusal: Refusal | null = null;

  get sharesRent(): boolean {
    return this.ticked ?? this.args.member.shares_rent;
  }

  @action
  async set(sharesRent: boolean): Promise<void> {
    this.refusal = null;
    this.ticked = sharesRent;
    try {
      await this.members.setRentShare(this.args.member.id, sharesRent);
    } catch (error) {
      this.ticked = !sharesRent;
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
    }
  }

  <template>
    <div ...attributes>
      <Checkbox
        @checked={{this.sharesRent}}
        @onChange={{this.set}}
        data-test-shares-rent
      >Shares the rent</Checkbox>
      <p class="text-[13px] text-muted">With no room, they share no rent or
        bills unless you include them. It counts from this month.</p>
      {{#if this.refusal.message}}
        <FormError
          data-test-shares-rent-error
        >{{this.refusal.message}}</FormError>
      {{/if}}
    </div>
  </template>
}
