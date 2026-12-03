import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member, MemberChanges } from '../../services/members';
import type SessionService from '../../services/session';
import { changedFields } from '../../utils/changes';
import { checkFields, required } from '../../utils/form-checks';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Fact from '../ui/fact';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface EditMemberFormSignature {
  Args: { member: Member; onSaved: (member: Member) => void };
}

/**
 * A member's name, join date, phone and email, in one save (B132, B133), for
 * the owner and managers. A phone or email needs no code here; your own does,
 * on My profile.
 */
export default class EditMemberForm extends Component<EditMemberFormSignature> {
  @service declare members: MembersService;
  @service declare session: SessionService;

  // The page makes a new form each time, so these are always this member's.
  @tracked typedName: string | null = null;
  @tracked joinedOn = this.args.member.joined_on ?? '';
  @tracked phone = this.args.member.phone ?? '';
  @tracked email = this.args.member.email ?? '';
  @tracked refusal: Refusal | null = null;

  get name(): string {
    return this.typedName ?? this.args.member.name;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setName(value: string): void {
    this.typedName = value;
  }

  @action setJoinedOn(value: string): void {
    this.joinedOn = value;
  }

  @action setPhone(value: string): void {
    this.phone = value;
  }

  @action setEmail(value: string): void {
    this.email = value;
  }

  /** What differs from their details now: only this is sent (B95, B106). */
  get changes(): MemberChanges {
    const { member } = this.args;
    const changed = changedFields(
      {
        name: member.name,
        joined_on: member.joined_on ?? '',
        phone: { kind: 'phone', value: member.phone ?? '' },
        email: member.email ?? '',
      },
      {
        name: this.name,
        joined_on: this.joinedOn,
        phone: { kind: 'phone', value: this.phone },
        email: this.email,
      },
    );
    // An emptied phone or email is removed.
    return {
      ...(changed.name === undefined ? {} : { name: changed.name }),
      ...(changed.joined_on ? { joined_on: changed.joined_on } : {}),
      ...(changed.phone ? { phone: this.phone.trim() || null } : {}),
      ...(changed.email === undefined
        ? {}
        : { email: this.email.trim() || null }),
    };
  }

  /** Save is on once something changed (B95). */
  get changed(): boolean {
    return Object.keys(this.changes).length > 0;
  }

  /** Why their phone and email can't be changed here (B134). */
  get contactNote(): string {
    const { member } = this.args;
    if (member.id === this.session.me?.membership.id) {
      return 'Change yours on My profile.';
    }
    return member.status === 'active'
      ? 'Only they can change their log-in, from My profile.'
      : 'Reactivate them to change their log-in.';
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const noLogIn = !this.phone.trim() && !this.email.trim();
    this.refusal = checksRefusal(
      checkFields({
        name: required(this.name, 'Name'),
        phone: noLogIn ? 'They need a phone or an email to log in.' : null,
      }),
    );
    if (this.refusal) return;
    let saved: Member;
    try {
      saved = await this.members.update(this.args.member.id, this.changes);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form data-test-edit-member-form {{on "submit" this.submit}}>
      <Stack>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Field
            @label="Name"
            @errors={{get this.fieldErrors "name"}}
            data-test-field="name"
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.name}}
              @onInput={{this.setName}}
              data-test-edit-member-name
            />
          </Field>
          {{! An owner who only runs the home has no join date. }}
          {{#if @member.joined_on}}
            <Field
              @label="Joined on"
              @errors={{get this.fieldErrors "joined_on"}}
              data-test-field="joined_on"
              as |id|
            >
              <DateInput
                id={{id}}
                @value={{this.joinedOn}}
                @onInput={{this.setJoinedOn}}
                data-test-edit-member-joined-on
              />
            </Field>
          {{/if}}
          {{#if @member.contact_editable}}
            <Field
              @label="Phone"
              @errors={{get this.fieldErrors "phone"}}
              data-test-field="phone"
              as |id|
            >
              <TextInput
                id={{id}}
                type="tel"
                placeholder="01XXXXXXXXX"
                @value={{this.phone}}
                @onInput={{this.setPhone}}
                data-test-edit-member-phone
              />
            </Field>
            <Field
              @label="Email"
              @errors={{get this.fieldErrors "email"}}
              data-test-field="email"
              as |id|
            >
              <TextInput
                id={{id}}
                inputmode="email"
                placeholder="name@email.com"
                @value={{this.email}}
                @onInput={{this.setEmail}}
                data-test-edit-member-email
              />
            </Field>
          {{/if}}
        </div>
        {{#unless @member.contact_editable}}
          <dl class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Fact @label="Phone" @value={{@member.phone}} />
            <Fact @label="Email" @value={{@member.email}} />
          </dl>
          <p
            class="text-[13px] text-muted"
            data-test-contact-note
          >{{this.contactNote}}</p>
        {{/unless}}
        {{#if this.refusal.message}}
          <FormError data-test-edit-member-error>
            {{this.refusal.message}}
          </FormError>
        {{/if}}
        <Button
          type="submit"
          class="self-start"
          disabled={{unless this.changed true}}
          data-test-edit-member-submit
        >Save</Button>
      </Stack>
    </form>
  </template>
}
