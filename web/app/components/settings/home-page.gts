import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { fn, get } from '@ember/helper';
import { on } from '@ember/modifier';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact, ContactDocument } from '../../services/contacts';
import type HomeDetailsService from '../../services/home-details';
import type {
  HomeChanges,
  HomeDetails,
  Rent,
} from '../../services/home-details';
import {
  draftsFrom,
  methodsToSend,
  type MethodDraft,
} from '../../utils/contacts';
import { changedFields } from '../../utils/changes';
import { refusalFrom, type Refusal } from '../../utils/refusal';
import ContactMethodsEditor from '../contacts/contact-methods-editor';
import DocumentList from '../files/document-list';
import FilePicker, { type Uploaded } from '../files/file-picker';
import ChangeRentDialog from './change-rent-dialog';
import RemoveRentChangeDialog from './remove-rent-change-dialog';
import RentHistory from './rent-history';
import Button from '../ui/button';
import { LinkTo } from '@ember/routing';
import Card from '../ui/card';
import DateInput from '../ui/date-input';
import Field from '../ui/field';
import FormError from '../ui/form-error';
import TextInput from '../ui/text-input';

interface HomePageSignature {
  Args: {
    details: HomeDetails;
    /** The owner changes Home & landlord; managers only see it (FR-28). */
    canChange: boolean;
  };
}

/** A rent as the form shows it: "15645", no paisa when there are none. */
function rentToType(rent: string | null | undefined): string {
  if (!rent) return '';
  return rent.endsWith('.00') ? rent.slice(0, -3) : rent;
}

interface Draft {
  name: string;
  address: string;
  rent: string;
  leaseStartedOn: string;
  landlordName: string;
  landlordMethods: MethodDraft[];
}

/** Settings · Home & landlord (colivo-design/web/WebSetHome.html). */
export default class HomePage extends Component<HomePageSignature> {
  @service declare homeDetails: HomeDetailsService;
  @service declare contacts: ContactsService;

  /** The home a save here answered; until then, the route's. */
  @tracked saved: HomeDetails | null = null;
  /** The landlord a save here answered; until then, the home's. */
  @tracked savedLandlord: Contact | null = null;
  /** What was typed; a field not typed in shows the home's value. */
  @tracked typed: Partial<Draft> = {};
  @tracked refusal: Refusal | null = null;
  @tracked done = false;
  /** Whether the Change rent dialog is open. */
  @tracked changingRent = false;
  /** The rent change being removed (the dialog is open), if any. */
  @tracked removingRent: Rent | null = null;

  /** The owner changes the rent once there is one (B83). */
  get canChangeRent(): boolean {
    return this.args.canChange && this.details.rent_change_months.length > 0;
  }

  /** Remove, on a coming rent change: the owner only (B101). */
  @action askToRemoveRent(rent: Rent): void {
    this.removingRent = rent;
  }

  @action startChangingRent(): void {
    this.changingRent = true;
  }

  @action closeRentDialogs(): void {
    this.changingRent = false;
    this.removingRent = null;
  }

  /** A rent change was added or removed: show the home the API answered. */
  @action rentChanged(home: HomeDetails): void {
    this.closeRentDialogs();
    this.saved = home;
  }

  get details(): HomeDetails {
    return this.saved ?? this.args.details;
  }

  get landlord(): Contact | null {
    return this.savedLandlord ?? this.details.landlord;
  }

  get fieldErrors(): Record<string, string[]> {
    return this.refusal?.fieldErrors ?? {};
  }

  get name(): string {
    return this.typed.name ?? this.details.name;
  }

  get address(): string {
    return this.typed.address ?? this.details.address ?? '';
  }

  get rent(): string {
    return this.typed.rent ?? rentToType(this.details.rent);
  }

  get leaseStartedOn(): string {
    return this.typed.leaseStartedOn ?? this.details.lease_started_on ?? '';
  }

  get landlordName(): string {
    return this.typed.landlordName ?? this.landlord?.name ?? '';
  }

  get landlordMethods(): MethodDraft[] {
    return (
      this.typed.landlordMethods ?? draftsFrom(this.landlord?.methods ?? [])
    );
  }

  type(changes: Partial<Draft>): void {
    this.typed = { ...this.typed, ...changes };
  }

  @action setName(value: string): void {
    this.type({ name: value });
  }

  @action setAddress(value: string): void {
    this.type({ address: value });
  }

  @action setRent(value: string): void {
    this.type({ rent: value });
  }

  @action setLease(value: string): void {
    this.type({ leaseStartedOn: value });
  }

  @action setLandlordName(value: string): void {
    this.type({ landlordName: value });
  }

  @action setLandlordMethods(methods: MethodDraft[]): void {
    this.type({ landlordMethods: methods });
  }

  /**
   * The landlord's photo or documents changed: show the landlord answered,
   * and keep them in the cached home for the next visit (B72, B91).
   */
  showLandlord(landlord: Contact): void {
    this.homeDetails.showLandlord(landlord.id);
    this.savedLandlord = landlord;
  }

  @action
  async addHomePhoto(uploaded: Uploaded): Promise<void> {
    this.saved = await this.homeDetails.addPhoto(uploaded.id);
  }

  @action
  async removeHomePhoto(id: string): Promise<void> {
    this.saved = await this.homeDetails.removePhoto(id);
  }

  @action
  async setLandlordPhoto(uploaded: Uploaded): Promise<void> {
    const { landlord } = this;
    if (!landlord) return;
    this.showLandlord(await this.contacts.setPhoto(landlord.id, uploaded.id));
  }

  @action
  async addLandlordDocument(uploaded: Uploaded): Promise<void> {
    const { landlord } = this;
    if (!landlord) return;
    this.showLandlord(
      await this.contacts.addDocument(landlord.id, uploaded.id),
    );
  }

  @action
  async removeLandlordDocument(document: ContactDocument): Promise<void> {
    const { landlord } = this;
    if (!landlord) return;
    this.showLandlord(
      await this.contacts.removeDocument(landlord.id, document.id),
    );
  }

  /** The home card's values as the API takes them; rent left out if empty. */
  homeFields(
    name: string,
    address: string | null,
    lease: string | null,
    rent: string,
  ): HomeChanges {
    return {
      name,
      address: address?.trim() || null,
      lease_started_on: lease || null,
      ...(rent ? { rent } : {}),
    };
  }

  /** What changed on the home card: only this is sent (B60). */
  get homeChanges(): HomeChanges {
    const saved = this.details;
    return changedFields(
      this.homeFields(
        saved.name,
        saved.address,
        saved.lease_started_on,
        rentToType(saved.rent),
      ),
      this.homeFields(this.name, this.address, this.leaseStartedOn, this.rent),
    );
  }

  /** Whether the landlord's name, phones or emails changed (B60). */
  get landlordChanged(): boolean {
    const saved = this.landlord;
    const changes = changedFields(
      {
        name: saved?.name ?? '',
        methods: methodsToSend(draftsFrom(saved?.methods ?? [])),
      },
      { name: this.landlordName, methods: methodsToSend(this.landlordMethods) },
    );
    return Object.keys(changes).length > 0;
  }

  /** Save stays off until something changes (B60). */
  get changed(): boolean {
    return Object.keys(this.homeChanges).length > 0 || this.landlordChanged;
  }

  @action
  async save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    this.refusal = null;
    this.done = false;
    try {
      if (Object.keys(this.homeChanges).length > 0) {
        this.saved = await this.homeDetails.change(this.homeChanges);
      }
      if (this.landlordChanged && this.landlordName.trim()) {
        this.savedLandlord = await this.homeDetails.saveLandlord({
          name: this.landlordName,
          methods: methodsToSend(this.landlordMethods),
        });
      }
    } catch (error) {
      this.refusal = refusalFrom(error);
      if (!this.refusal) throw error;
      return;
    }
    this.done = true;
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · name, address, landlord
        and lease</p>
      <h1 class="text-3xl font-semibold">Home &amp; landlord</h1>
    </header>
    <Card class="min-w-0 p-4">
      <form
        class="flex flex-col gap-3"
        data-test-home-page
        {{on "submit" this.save}}
      >
        <h2 class="font-sans text-[17px] font-semibold">The home</h2>
        <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <Field
            @label="Home name"
            @errors={{get this.fieldErrors "name"}}
            data-test-field="name"
            as |id|
          >
            <TextInput
              id={{id}}
              readonly={{if @canChange false true}}
              @value={{this.name}}
              @onInput={{this.setName}}
              data-test-home-name
            />
          </Field>
          <div class="flex flex-col gap-1.5">
            <span class="text-xs text-muted">Home ID</span>
            <span
              class="flex h-[46px] items-center rounded-field border border-field bg-surface px-3 tabular-nums"
              data-test-home-code
            >{{this.details.code}}</span>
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
            readonly={{if @canChange false true}}
            @value={{this.address}}
            @onInput={{this.setAddress}}
            data-test-home-address
          />
        </Field>
        <div class="flex flex-col gap-2">
          <span class="text-xs text-muted">Home photos (optional)</span>
          <div class="flex flex-wrap gap-2">
            {{#each this.details.photos as |photo|}}
              <span class="relative">
                <img
                  src={{photo.url}}
                  alt="The home"
                  class="h-[72px] w-24 rounded-field object-cover"
                  data-test-home-photo
                />
                {{#if @canChange}}
                  <button
                    type="button"
                    aria-label="Remove this photo"
                    class="absolute top-1 right-1 flex size-6 items-center justify-center rounded-full bg-surface/90 text-sm text-owes-ink"
                    data-test-remove-home-photo
                    {{on "click" (fn this.removeHomePhoto photo.id)}}
                  >×</button>
                {{/if}}
              </span>
            {{/each}}
            {{#if @canChange}}
              <FilePicker
                @purpose="home_photo"
                @look="tile"
                @label="+"
                @srLabel="Add home photo"
                @onUploaded={{this.addHomePhoto}}
                data-test-add-home-photo
              />
            {{/if}}
          </div>
        </div>
        <h2 class="mt-2 font-sans text-[17px] font-semibold">Landlord &amp;
          lease</h2>
        <div class="flex flex-wrap items-end gap-3">
          {{#if this.landlord}}
            {{#if @canChange}}
              <FilePicker
                @purpose="contact_photo"
                @look="round"
                @label="+ Photo"
                @imageUrl={{this.landlord.photo_url}}
                @onUploaded={{this.setLandlordPhoto}}
                data-test-landlord-photo
              />
            {{else if this.landlord.photo_url}}
              <span
                class="size-16 overflow-hidden rounded-full"
                data-test-landlord-photo
              ><img
                  src={{this.landlord.photo_url}}
                  alt="The landlord"
                  class="size-full object-cover"
                /></span>
            {{/if}}
          {{/if}}
          <Field
            @label="Landlord name"
            @errors={{get this.fieldErrors "name"}}
            class="min-w-0 flex-[1_1_240px] sm:max-w-120"
            data-test-field="landlord-name"
            as |id|
          >
            <TextInput
              id={{id}}
              readonly={{if @canChange false true}}
              @value={{this.landlordName}}
              @onInput={{this.setLandlordName}}
              data-test-landlord-name
            />
          </Field>
        </div>
        <ContactMethodsEditor
          class="sm:max-w-140"
          @methods={{this.landlordMethods}}
          @onChange={{this.setLandlordMethods}}
          @readOnly={{if @canChange false true}}
        />
        <div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <div class="flex items-end gap-2">
            <Field
              @label="Monthly rent (৳)"
              class="min-w-0 flex-1"
              @errors={{get this.fieldErrors "rent"}}
              data-test-field="rent"
              as |id|
            >
              <TextInput
                id={{id}}
                inputmode="decimal"
                readonly={{if @canChange false true}}
                @value={{this.rent}}
                @onInput={{this.setRent}}
                data-test-home-rent
              />
            </Field>
            {{#if this.canChangeRent}}
              <Button
                @variant="secondary"
                class="min-h-[46px]"
                data-test-change-rent
                {{on "click" this.startChangingRent}}
              >Change rent</Button>
            {{/if}}
          </div>
          <Field
            @label="Lease started"
            @errors={{get this.fieldErrors "lease_started_on"}}
            data-test-field="lease_started_on"
            as |id|
          >
            <DateInput
              id={{id}}
              readonly={{if @canChange false true}}
              @value={{this.leaseStartedOn}}
              @onInput={{this.setLease}}
              data-test-home-lease
            />
          </Field>
        </div>
        {{#if this.canChangeRent}}
          <p class="text-[13px] leading-normal text-muted">Correct a mistake in
            Monthly rent. When the landlord changes the rent, use Change rent:
            the old one stays in the history.</p>
        {{/if}}
        {{#if this.landlord}}
          {{#if @canChange}}
            <DocumentList
              @documents={{this.landlord.documents}}
              @onAdd={{this.addLandlordDocument}}
              @onRemove={{this.removeLandlordDocument}}
              data-test-landlord-documents
            />
          {{else}}
            <DocumentList
              @documents={{this.landlord.documents}}
              data-test-landlord-documents
            />
          {{/if}}
        {{else if @canChange}}
          <p
            class="text-[13px] text-muted"
            data-test-landlord-documents-wait
          >Save the landlord to add documents.</p>
        {{/if}}
        <p class="text-[13px] leading-normal text-muted">Only the owner and
          managers see the landlord's details and documents. Documents are
          stored encrypted. The cook, internet and other providers are in
          <LinkTo
            @route="authenticated.contacts"
            class="text-primary underline"
          >Contacts</LinkTo>.</p>
        {{#if this.refusal.message}}
          <FormError data-test-home-error>{{this.refusal.message}}</FormError>
        {{/if}}
        {{#if this.done}}
          <p
            class="text-sm text-primary"
            role="status"
            data-test-home-saved
          >Saved.</p>
        {{/if}}
        {{#if @canChange}}
          <Button
            type="submit"
            class="self-start"
            disabled={{unless this.changed true}}
            data-test-home-save
          >Save</Button>
        {{/if}}
      </form>
    </Card>
    <RentHistory
      @rents={{this.details.rents}}
      @onRemove={{if @canChange this.askToRemoveRent}}
    />
    {{#if this.changingRent}}
      <ChangeRentDialog
        @months={{this.details.rent_change_months}}
        @onDone={{this.rentChanged}}
        @onCancel={{this.closeRentDialogs}}
      />
    {{/if}}
    {{#if this.removingRent}}
      <RemoveRentChangeDialog
        @rent={{this.removingRent}}
        @onDone={{this.rentChanged}}
        @onCancel={{this.closeRentDialogs}}
      />
    {{/if}}
  </template>
}
