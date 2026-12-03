import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import { LinkTo } from '@ember/routing';
import type { Contact } from '../../services/contacts';
import Button from '../ui/button';
import Card from '../ui/card';
import Fact from '../ui/fact';
import Tag from '../ui/tag';
import LandlordDocuments from './landlord-documents';
import LandlordPhoto from './landlord-photo';

type Method = Contact['methods'][number];

function methodsOf(landlord: Contact, kind: Method['kind']): Method[] {
  return landlord.methods.filter((each) => each.kind === kind);
}

/** Which one is used matters only when there are several. */
function isChosen(method: Method, methods: Method[]): boolean {
  return method.is_primary && methods.length > 1;
}

/** The landlord's phones, or their emails, each with its label. */
const Methods: TOC<{ Args: { label: string; methods: Method[] } }> = <template>
  {{#if @methods.length}}
    <div class="flex min-w-0 flex-col gap-0.5">
      <dt class="text-xs text-muted">{{@label}}</dt>
      {{#each @methods as |method|}}
        <dd
          class="flex flex-wrap items-center gap-x-2 text-[15px]"
          data-test-landlord-method={{method.kind}}
        >
          {{#if method.label}}
            <span class="text-xs text-muted">{{method.label}}</span>
          {{/if}}
          <span class="min-w-0 break-words tabular-nums">{{method.shown}}</span>
          {{#if (isChosen method @methods)}}
            <Tag @tone="teal">Primary</Tag>
          {{/if}}
        </dd>
      {{/each}}
    </div>
  {{else}}
    <Fact @label={{@label}} @value={{null}} />
  {{/if}}
</template>;

interface LandlordCardSignature {
  Args: {
    /** None until the owner adds them. */
    landlord: Contact | null;
    /** Shows Edit, or Add landlord: the owner only (FR-28). */
    onEdit?: () => void;
    /**
     * Their photo or documents changed, and are saved; without it they can
     * only be seen: the owner changes them (B107, B112).
     */
    onFilesChanged?: (landlord: Contact) => void;
  };
}

/**
 * "Landlord" on Home & landlord, as text, for the owner and managers (B102).
 * Members see only the name, with the home's facts.
 */
const LandlordCard: TOC<LandlordCardSignature> = <template>
  <Card
    class="flex min-w-0 flex-col gap-3 p-4"
    aria-labelledby="landlord-card-title"
    data-test-landlord-card
  >
    <div class="flex min-h-touch items-center justify-between gap-3">
      <h2
        id="landlord-card-title"
        class="font-sans text-[17px] font-semibold"
      >Landlord</h2>
      {{#if @onEdit}}
        <Button
          @variant="secondary"
          aria-label={{if @landlord "Edit the landlord"}}
          data-test-edit-landlord
          {{on "click" @onEdit}}
        >{{if @landlord "Edit" "Add landlord"}}</Button>
      {{/if}}
    </div>
    {{#if @landlord}}
      <LandlordPhoto @landlord={{@landlord}} @onChanged={{@onFilesChanged}} />
      <dl class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Fact @label="Landlord name" @value={{@landlord.name}} />
        <Methods @label="Phones" @methods={{methodsOf @landlord "phone"}} />
        <Methods @label="Emails" @methods={{methodsOf @landlord "email"}} />
      </dl>
      <LandlordDocuments
        @landlord={{@landlord}}
        @onChanged={{@onFilesChanged}}
      />
    {{else}}
      <p class="text-[15px] text-muted">Not added yet</p>
    {{/if}}
    <p class="text-[13px] leading-normal text-muted">Only the owner and managers
      see the landlord's details and documents. Documents are stored encrypted.
      The cook, internet and other providers are in
      <LinkTo
        @route="authenticated.contacts"
        class="text-primary underline"
      >Contacts</LinkTo>.</p>
  </Card>
</template>;

export default LandlordCard;
