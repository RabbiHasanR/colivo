import type { TOC } from '@ember/component/template-only';
import type { PublicHome } from '../../services/home-details';
import { formatDate } from '../../utils/dates';
import { formatTaka } from '../../utils/money';
import Card from '../ui/card';
import RentHistory from './rent-history';

/** One fact: its label, then its value or "Not added yet". */
const Fact: TOC<{ Args: { label: string; value: string | null } }> = <template>
  <div class="flex min-w-0 flex-col gap-0.5">
    <dt class="text-xs text-muted">{{@label}}</dt>
    <dd
      class="text-[15px] break-words {{unless @value 'text-muted'}}"
      data-test-fact={{@label}}
    >{{if @value @value "Not added yet"}}</dd>
  </div>
</template>;

function rentText(home: PublicHome): string | null {
  return home.rent ? formatTaka(home.rent) : null;
}

function leaseText(home: PublicHome): string | null {
  return formatDate(home.lease_started_on) || null;
}

/**
 * Home & landlord as a member sees it (B81): the cards of
 * colivo-design/web/WebSetHome.html as text, with the landlord's name only.
 * The owner and managers get `home-page.gts`.
 */
const HomeFacts: TOC<{ Args: { home: PublicHome } }> = <template>
  <header class="flex flex-col gap-1">
    <p class="text-[13px] text-muted">Home settings · name, address, landlord
      and lease</p>
    <h1 class="text-3xl font-semibold">Home &amp; landlord</h1>
  </header>
  <Card class="flex min-w-0 flex-col gap-3 p-4" data-test-home-facts>
    <h2 class="font-sans text-[17px] font-semibold">The home</h2>
    <dl class="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <Fact @label="Home name" @value={{@home.name}} />
      <Fact @label="Home ID" @value={{@home.code}} />
      <Fact @label="Address" @value={{@home.address}} />
    </dl>
    {{#if @home.photos.length}}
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
    <h2 class="mt-2 font-sans text-[17px] font-semibold">Landlord &amp; lease</h2>
    <dl class="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <Fact @label="Landlord" @value={{@home.landlord_name}} />
      <Fact @label="Monthly rent" @value={{rentText @home}} />
      <Fact @label="Lease started" @value={{leaseText @home}} />
    </dl>
  </Card>
  <RentHistory @rents={{@home.rents}} />
</template>;

export default HomeFacts;
