import type { TOC } from '@ember/component/template-only';
import { on } from '@ember/modifier';
import type { HomeDetails, PublicHome } from '../../services/home-details';
import { formatDate } from '../../utils/dates';
import { formatTaka } from '../../utils/money';
import Button from '../ui/button';
import Card from '../ui/card';
import Fact from '../ui/fact';
import HomePhotos from './home-photos';

interface HomeCardSignature {
  Args: {
    home: HomeDetails | PublicHome;
    /** Shows Edit: the owner only (FR-28). */
    onEdit?: () => void;
    /** Shows Change rent: the owner, once there is a rent (B83). */
    onChangeRent?: () => void;
    /** Lets photos be added and removed: the owner only (B107, B110). */
    onPhotosChanged?: (home: HomeDetails) => void;
  };
  /** More facts: the landlord's name, for a member (B81). */
  Blocks: { default: [] };
}

function rentText(home: HomeDetails | PublicHome): string {
  return home.rent ? formatTaka(home.rent) : '';
}

/** Only the owner adds photos, so a member's home doesn't say the most. */
function mostPhotos(home: HomeDetails | PublicHome): number {
  return 'photos_max' in home ? home.photos_max : 0;
}

/** "The home" on Home & landlord, as text (B102). */
const HomeCard: TOC<HomeCardSignature> = <template>
  <Card
    class="flex min-w-0 flex-col gap-3 p-4"
    aria-labelledby="home-card-title"
    data-test-home-card
  >
    <div class="flex min-h-touch items-center justify-between gap-3">
      <h2 id="home-card-title" class="font-sans text-[17px] font-semibold">The
        home</h2>
      {{#if @onEdit}}
        <Button
          @variant="secondary"
          aria-label="Edit the home"
          data-test-edit-home
          {{on "click" @onEdit}}
        >Edit</Button>
      {{/if}}
    </div>
    <dl class="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <Fact @label="Home name" @value={{@home.name}} />
      <Fact @label="Home ID" @value={{@home.code}} />
      <Fact @label="Address" @value={{@home.address}} />
      <Fact
        @label="Lease started"
        @value={{formatDate @home.lease_started_on}}
      />
      <Fact @label="Monthly rent" @value={{rentText @home}}>
        {{#if @onChangeRent}}
          <Button
            @variant="link"
            class="-my-2.5"
            data-test-change-rent
            {{on "click" @onChangeRent}}
          >Change rent</Button>
        {{/if}}
      </Fact>
      {{yield}}
    </dl>
    {{#if @onPhotosChanged}}
      <HomePhotos
        @photos={{@home.photos}}
        @most={{mostPhotos @home}}
        @onChanged={{@onPhotosChanged}}
      />
    {{else if @home.photos.length}}
      <ul class="flex flex-wrap gap-2" aria-label="Home photos">
        {{#each @home.photos as |photo|}}
          <li><img
              src={{photo.url}}
              alt="The home"
              class="h-[72px] w-24 rounded-field object-cover"
              data-test-home-photo
            /></li>
        {{/each}}
      </ul>
    {{/if}}
  </Card>
</template>;

export default HomeCard;
