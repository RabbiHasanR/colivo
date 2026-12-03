import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact } from '../../services/contacts';
import type HomeDetailsService from '../../services/home-details';
import type { HomeDetails, Rent } from '../../services/home-details';
import type { Uploaded } from '../files/file-picker';
import FormCard from '../ui/form-card';
import ChangeRentDialog from './change-rent-dialog';
import HomeCard from './home-card';
import HomeForm from './home-form';
import LandlordCard from './landlord-card';
import LandlordForm from './landlord-form';
import RemoveRentChangeDialog from './remove-rent-change-dialog';
import RentHistory from './rent-history';

interface HomePageSignature {
  Args: {
    details: HomeDetails;
    /** The owner changes Home & landlord; managers only see it (FR-28). */
    canChange: boolean;
  };
}

/**
 * Settings · Home & landlord (colivo-design/web/WebSetHome.html), for the
 * owner and managers: two cards as text, each with its own Edit and its own
 * save (B102, B103). Members get `home-facts.gts`.
 */
export default class HomePage extends Component<HomePageSignature> {
  @service declare homeDetails: HomeDetailsService;
  @service declare contacts: ContactsService;

  /** The home a save here answered; until then, the route's. */
  @tracked saved: HomeDetails | null = null;
  /** The landlord a save here answered; until then, the home's. */
  @tracked savedLandlord: Contact | null = null;
  /** The card open as a form, if any: one at a time. */
  @tracked editing: 'home' | 'landlord' | null = null;
  /** Whether the Change rent dialog is open. */
  @tracked changingRent = false;
  /** The rent change being removed (the dialog is open), if any. */
  @tracked removingRent: Rent | null = null;

  get details(): HomeDetails {
    return this.saved ?? this.args.details;
  }

  get landlord(): Contact | null {
    return this.savedLandlord ?? this.details.landlord;
  }

  get editsHome(): boolean {
    return this.editing === 'home';
  }

  get editsLandlord(): boolean {
    return this.editing === 'landlord';
  }

  /** The owner may open a card while none is open. */
  get canEdit(): boolean {
    return this.args.canChange && this.editing === null;
  }

  /** The owner changes the rent once there is one (B83). */
  get canChangeRent(): boolean {
    return this.canEdit && this.details.rent_change_months.length > 0;
  }

  @action editHome(): void {
    this.editing = 'home';
  }

  @action editLandlord(): void {
    this.editing = 'landlord';
  }

  @action closeForm(): void {
    this.editing = null;
  }

  @action showHome(home: HomeDetails): void {
    this.saved = home;
  }

  @action homeSaved(home: HomeDetails): void {
    this.showHome(home);
    this.closeForm();
  }

  /**
   * The landlord's photo or documents changed: show the landlord answered,
   * and keep them in the cached home for the next visit (B72, B91).
   */
  @action showLandlord(landlord: Contact): void {
    this.homeDetails.showLandlord(landlord.id);
    this.savedLandlord = landlord;
  }

  /** Their photo was picked, on the card or in the form: save it at once. */
  @action
  async setLandlordPhoto(uploaded: Uploaded): Promise<void> {
    const { landlord } = this;
    if (!landlord) return;
    this.showLandlord(await this.contacts.setPhoto(landlord.id, uploaded.id));
  }

  @action landlordSaved(landlord: Contact): void {
    this.savedLandlord = landlord;
    this.closeForm();
  }

  @action startChangingRent(): void {
    this.changingRent = true;
  }

  /** Remove, on a coming rent change: the owner only (B101). */
  @action askToRemoveRent(rent: Rent): void {
    this.removingRent = rent;
  }

  @action closeRentDialogs(): void {
    this.changingRent = false;
    this.removingRent = null;
  }

  /** A rent change was added or removed: show the home the API answered. */
  @action rentChanged(home: HomeDetails): void {
    this.closeRentDialogs();
    this.showHome(home);
  }

  <template>
    <header class="flex flex-col gap-1">
      <p class="text-[13px] text-muted">Home settings · name, address, landlord
        and lease</p>
      <h1 class="text-3xl font-semibold">Home &amp; landlord</h1>
    </header>
    {{#if this.editsHome}}
      <FormCard @title="Edit the home" @onCancel={{this.closeForm}}>
        <HomeForm
          @home={{this.details}}
          @onPhotosChanged={{this.showHome}}
          @onSaved={{this.homeSaved}}
        />
      </FormCard>
    {{else}}
      <HomeCard
        @home={{this.details}}
        @onEdit={{if this.canEdit this.editHome}}
        @onChangeRent={{if this.canChangeRent this.startChangingRent}}
        @onPhotosChanged={{if @canChange this.showHome}}
      />
    {{/if}}
    {{#if this.editsLandlord}}
      <FormCard
        @title={{if this.landlord "Edit the landlord" "Add the landlord"}}
        @onCancel={{this.closeForm}}
      >
        <LandlordForm
          @landlord={{this.landlord}}
          @onPhotoPicked={{this.setLandlordPhoto}}
          @onDocumentsChanged={{this.showLandlord}}
          @onSaved={{this.landlordSaved}}
        />
      </FormCard>
    {{else}}
      <LandlordCard
        @landlord={{this.landlord}}
        @onEdit={{if this.canEdit this.editLandlord}}
        @onPhotoPicked={{if @canChange this.setLandlordPhoto}}
      />
    {{/if}}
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
