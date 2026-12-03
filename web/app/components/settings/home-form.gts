import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type HomeDetailsService from '../../services/home-details';
import type { HomeChanges, HomeDetails } from '../../services/home-details';
import { changedFields } from '../../utils/changes';
import { amount, checkFields, required } from '../../utils/form-checks';
import { amountToType } from '../../utils/money';
import { checksRefusal, refusalFrom, type Refusal } from '../../utils/refusal';
import FilePicker, { type Uploaded } from '../files/file-picker';
import Button from '../ui/button';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import Stack from '../ui/stack';
import TextInput from '../ui/text-input';

interface HomeFormSignature {
  Args: {
    home: HomeDetails;
    /** A photo was added or removed: saved at once, the form stays open. */
    onPhotosChanged: (home: HomeDetails) => void;
    onSaved: (home: HomeDetails) => void;
  };
}

/** "Edit the home" on Home & landlord (colivo-design/web/WebSetHome.html). */
export default class HomeForm extends Component<HomeFormSignature> {
  @service declare homeDetails: HomeDetailsService;

  /** The name being typed, if it was. */
  @tracked typedName: string | null = null;
  // The home's own values: the page makes a new form at each Edit.
  @tracked address = this.args.home.address ?? '';
  @tracked rent = amountToType(this.args.home.rent);
  @tracked leaseStartedOn = this.args.home.lease_started_on ?? '';
  @tracked refusal: Refusal | null = null;

  get name(): string {
    return this.typedName ?? this.args.home.name;
  }

  /** What differs from the home as saved: only this is sent (B60). */
  get changes(): HomeChanges {
    const { home } = this.args;
    return changedFields<HomeChanges>(
      {
        name: home.name,
        address: home.address,
        lease_started_on: home.lease_started_on,
        rent: amountToType(home.rent) || null,
      },
      {
        name: this.name,
        address: this.address.trim() || null,
        lease_started_on: this.leaseStartedOn || null,
        rent: amountToType(this.rent) || null,
      },
    );
  }

  /** Save is on once something changed (B60). */
  get changed(): boolean {
    return Object.keys(this.changes).length > 0;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  /** A rent can be corrected but not taken away. */
  get rentProblem(): string | null {
    return (
      (this.args.home.rent ? required(this.rent, 'Monthly rent') : null) ??
      amount(this.rent, 'Monthly rent')
    );
  }

  @action setName(value: string): void {
    this.typedName = value;
  }

  @action setAddress(value: string): void {
    this.address = value;
  }

  @action setRent(value: string): void {
    this.rent = value;
  }

  @action setLease(value: string): void {
    this.leaseStartedOn = value;
  }

  @action
  async addPhoto(uploaded: Uploaded): Promise<void> {
    this.args.onPhotosChanged(await this.homeDetails.addPhoto(uploaded.id));
  }

  @action
  async removePhoto(id: string): Promise<void> {
    this.args.onPhotosChanged(await this.homeDetails.removePhoto(id));
  }

  @action
  async submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = checksRefusal(
      checkFields({
        name: required(this.name, 'Home name'),
        rent: this.rentProblem,
      }),
    );
    if (this.refusal) return;
    let saved: HomeDetails;
    try {
      saved = await this.homeDetails.change(this.changes);
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.args.onSaved(saved);
  }

  <template>
    <form data-test-home-form {{on "submit" this.submit}}>
      <Stack>
        <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <Field
            @label="Home name"
            @errors={{get this.fieldErrors "name"}}
            data-test-field="name"
            as |id|
          >
            <TextInput
              id={{id}}
              @value={{this.name}}
              @onInput={{this.setName}}
              data-test-home-name
            />
          </Field>
          <div class="flex flex-col gap-1.5">
            <span class="text-xs text-muted">Home ID</span>
            <span
              class="flex h-[46px] items-center px-3 tabular-nums"
            >{{@home.code}}</span>
          </div>
        </div>
        <Field
          @label="Address"
          @errors={{get this.fieldErrors "address"}}
          data-test-field="address"
          as |id|
        >
          <TextInput
            id={{id}}
            @value={{this.address}}
            @onInput={{this.setAddress}}
            data-test-home-address
          />
        </Field>
        <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <Field
            @label="Lease started"
            @errors={{get this.fieldErrors "lease_started_on"}}
            data-test-field="lease_started_on"
            as |id|
          >
            <DateInput
              id={{id}}
              @value={{this.leaseStartedOn}}
              @onInput={{this.setLease}}
              data-test-home-lease
            />
          </Field>
          <Field
            @label="Monthly rent (৳)"
            @errors={{get this.fieldErrors "rent"}}
            data-test-field="rent"
            as |id|
          >
            <TextInput
              id={{id}}
              inputmode="decimal"
              @value={{this.rent}}
              @onInput={{this.setRent}}
              data-test-home-rent
            />
          </Field>
        </div>
        {{#if @home.rent}}
          <p class="text-[13px] leading-normal text-muted">Correct a mistake in
            Monthly rent here. When the landlord changes the rent, press Cancel
            and use Change rent: the old one stays in the history.</p>
        {{/if}}
        <div class="flex flex-col gap-2">
          <span class="text-xs text-muted">Home photos (optional), saved as you
            add or remove them</span>
          <div class="flex flex-wrap gap-2">
            {{#each @home.photos as |photo|}}
              <span class="relative">
                <img
                  src={{photo.url}}
                  alt="The home"
                  class="h-[72px] w-24 rounded-field object-cover"
                  data-test-home-photo
                />
                <button
                  type="button"
                  aria-label="Remove this photo"
                  class="absolute top-1 right-1 flex size-6 items-center justify-center rounded-full bg-surface/90 text-sm text-owes-ink"
                  data-test-remove-home-photo
                  {{on "click" (fn this.removePhoto photo.id)}}
                >×</button>
              </span>
            {{/each}}
            <FilePicker
              @purpose="home_photo"
              @look="tile"
              @label="+"
              @srLabel="Add home photo"
              @onUploaded={{this.addPhoto}}
              data-test-add-home-photo
            />
          </div>
        </div>
        {{#if this.refusal.message}}
          <FormError data-test-home-error>{{this.refusal.message}}</FormError>
        {{/if}}
        <Button
          type="submit"
          class="self-start"
          disabled={{unless this.changed true}}
          data-test-home-save
        >Save</Button>
      </Stack>
    </form>
  </template>
}
