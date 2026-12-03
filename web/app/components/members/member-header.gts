import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import PhotoDialog from '../files/photo-dialog';
import Avatar from '../ui/avatar';

interface MemberHeaderSignature {
  Args: {
    name: string;
    photoUrl: string | null;
    /** Someone who no longer lives in the home (grey). */
    faded?: boolean;
  };
}

/** The top of a member's page: back to Members, their photo and name (B130). */
export default class MemberHeader extends Component<MemberHeaderSignature> {
  @service declare members: MembersService;

  /** Whether the photo is open full size. */
  @tracked viewing = false;

  @action
  async view(): Promise<void> {
    await this.members.renewPhotoLinks();
    this.viewing = true;
  }

  @action close(): void {
    this.viewing = false;
  }

  <template>
    <header class="flex flex-col gap-2">
      <p class="text-[13px]">
        <LinkTo
          @route="authenticated.members"
          class="-my-3 inline-flex min-h-touch items-center text-primary hover:text-primary-hover"
          data-test-back-to-members
        >‹ Members</LinkTo>
      </p>
      <div class="flex min-w-0 items-center gap-3.5">
        {{#if @photoUrl}}
          <button
            type="button"
            aria-label="See {{@name}}'s photo full size"
            class="cursor-pointer rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            data-test-view-member-photo
            {{on "click" this.view}}
          ><Avatar
              @name={{@name}}
              @photoUrl={{@photoUrl}}
              @size="lg"
              @faded={{@faded}}
            /></button>
        {{else}}
          <Avatar @name={{@name}} @size="lg" @faded={{@faded}} />
        {{/if}}
        <h1 class="min-w-0 text-3xl font-semibold break-words">{{@name}}</h1>
      </div>
    </header>
    {{#if this.viewing}}
      {{#if @photoUrl}}
        <PhotoDialog
          @title={{@name}}
          @url={{@photoUrl}}
          @onClose={{this.close}}
        />
      {{/if}}
    {{/if}}
  </template>
}
