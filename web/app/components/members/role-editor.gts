import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member } from '../../services/members';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import FormError from '../ui/form-error';

interface RoleEditorSignature {
  Args: { member: Member; onChanged: (member: Member) => void };
}

/**
 * The owner makes a member a manager, or a manager a member (FR-63); a
 * manager who still holds money stays one, and the API says why (B32).
 */
export default class RoleEditor extends Component<RoleEditorSignature> {
  @service declare members: MembersService;

  @tracked refusal: Refusal | null = null;

  get isManager(): boolean {
    return this.args.member.role === 'manager';
  }

  @action
  async toggle(): Promise<void> {
    this.refusal = null;
    let changed: Member;
    try {
      changed = await this.members.changeRole(
        this.args.member.id,
        this.isManager ? 'member' : 'manager',
      );
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onChanged(changed);
  }

  <template>
    <Button
      @variant="link"
      data-test-role-change={{@member.name}}
      {{on "click" this.toggle}}
    >{{if this.isManager "Remove manager" "Make manager"}}</Button>
    {{#if this.refusal.message}}
      <FormError data-test-role-error>{{this.refusal.message}}</FormError>
    {{/if}}
  </template>
}
