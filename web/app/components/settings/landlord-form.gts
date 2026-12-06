import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type { Contact } from '../../services/contacts';
import type HomeDetailsService from '../../services/home-details';
import type { LandlordFields } from '../../services/home-details';
import { hasChanges } from '../../utils/changes';
import {
  draftsFrom,
  methodErrors,
  methodsToSend,
  type MethodDraft,
} from '../../utils/contacts';
import { checkFields, required } from '../../utils/form-checks';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import ContactMethodsEditor from '../contacts/contact-methods-editor';
import Button from '../ui/button';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface LandlordFormSignature {
  Args: {
    /** None: the owner is adding them. */
    landlord: Contact | null;
    onSaved: (landlord: Contact) => void;
  };
}

/**
 * "Add the landlord" or "Edit the landlord" on Home & landlord
 * (colivo-design/web/WebSetHome.html).
 */
export default class LandlordForm extends Component<LandlordFormSignature> {
  @service declare homeDetails: HomeDetailsService;

  // The landlord's own values: the page makes a new form at each Edit.
  @tracked name = this.args.landlord?.name ?? '';
  @tracked methods = draftsFrom(this.args.landlord?.methods ?? []);
  @tracked refusal: Refusal | null = null;

  /** What is typed, as the API takes it. */
  get fields(): LandlordFields {
    return { name: this.name, methods: methodsToSend(this.methods) };
  }

  /** Adding, or editing with a changed field: Save is on (B60). */
  get changed(): boolean {
    const { landlord } = this.args;
    if (!landlord) return true;
    const saved: LandlordFields = {
      name: landlord.name,
      methods: methodsToSend(draftsFrom(landlord.methods)),
    };
    return hasChanges(saved, this.fields);
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  @action setName(value: string): void {
    this.name = value;
  }

  @action setMethods(methods: MethodDraft[]): void {
    this.methods = methods;
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = checksRefusal(
      checkFields({ name: required(this.name, 'Landlord name') }),
    );
    if (this.refusal) return;
    let saved: Contact;
    try {
      saved = await this.homeDetails.saveLandlord(this.fields);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form data-test-landlord-form {{on "submit" this.submit}}>
      <Stack>
        <Field
          @label="Landlord name"
          @errors={{get this.fieldErrors "name"}}
          class="sm:max-w-140"
          data-test-field="landlord-name"
          as |id|
        >
          <TextInput
            id={{id}}
            @value={{this.name}}
            @onInput={{this.setName}}
            data-test-landlord-name
          />
        </Field>
        <ContactMethodsEditor
          class="sm:max-w-140"
          @methods={{this.methods}}
          @onChange={{this.setMethods}}
          @errors={{methodErrors this.fieldErrors}}
        />
        {{#unless @landlord}}
          <p
            class="text-[13px] text-muted"
            data-test-landlord-documents-wait
          >Save the landlord to add documents.</p>
        {{/unless}}
        {{#if this.refusal.message}}
          <FormError
            data-test-landlord-error
          >{{this.refusal.message}}</FormError>
        {{/if}}
        <Button
          type="submit"
          class="self-start"
          disabled={{unless this.changed true}}
          data-test-landlord-save
        >{{if @landlord "Save" "Add landlord"}}</Button>
      </Stack>
    </form>
  </template>
}
