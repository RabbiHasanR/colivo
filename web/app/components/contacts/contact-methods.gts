import type { TOC } from '@ember/component/template-only';
import type { Contact } from '../../services/contacts';
import Fact from '../ui/fact';
import Tag from '../ui/tag';

type Method = Contact['methods'][number];

function ofKind(methods: Method[], kind: Method['kind']): Method[] {
  return methods.filter((each) => each.kind === kind);
}

/** Which one is used matters only when there are several. */
function isChosen(method: Method, methods: Method[]): boolean {
  return method.is_primary && methods.length > 1;
}

/** The phones, or the emails, each with its label. */
const OneKind: TOC<{ Args: { label: string; methods: Method[] } }> = <template>
  {{#if @methods.length}}
    <div class="flex min-w-0 flex-col gap-0.5">
      <dt class="text-xs text-muted">{{@label}}</dt>
      {{#each @methods as |method|}}
        <dd
          class="flex flex-wrap items-center gap-x-2 text-[15px]"
          data-test-method={{method.kind}}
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

interface ContactMethodsSignature {
  Args: {
    methods: Method[];
    /** Members see a contact's phones only (FR-112). */
    phonesOnly?: boolean;
  };
}

/** A contact's or the landlord's phones and emails, as text in a `<dl>`. */
const ContactMethods: TOC<ContactMethodsSignature> = <template>
  <OneKind @label="Phones" @methods={{ofKind @methods "phone"}} />
  {{#unless @phonesOnly}}
    <OneKind @label="Emails" @methods={{ofKind @methods "email"}} />
  {{/unless}}
</template>;

export default ContactMethods;
