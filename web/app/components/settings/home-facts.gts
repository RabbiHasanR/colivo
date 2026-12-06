import type { TOC } from '@ember/component/template-only';
import type { PublicHome } from '../../services/home-details';
import Fact from '../ui/fact';
import HomeCard from './home-card';
import RentHistory from './rent-history';

/**
 * Home & landlord as a member sees it (B81): the home's facts, with the
 * landlord's name only. The owner and managers get `home-page.gts`.
 */
const HomeFacts: TOC<{ Args: { home: PublicHome } }> = <template>
  <header class="flex flex-col gap-1">
    <p class="text-[13px] text-muted">Home settings · name, address, landlord
      and lease</p>
    <h1 class="text-3xl font-semibold">Home &amp; landlord</h1>
  </header>
  <HomeCard @home={{@home}}>
    <Fact @label="Landlord" @value={{@home.landlord_name}} />
  </HomeCard>
  <RentHistory @rents={{@home.rents}} />
</template>;

export default HomeFacts;
