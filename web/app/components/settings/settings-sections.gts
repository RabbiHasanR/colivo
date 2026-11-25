import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';
import Card from '../ui/card';

// The current page's row is teal, as in the design (LinkTo adds `active`).
const ROW =
  'flex min-h-touch flex-col justify-center gap-0.5 border-t border-divider px-4 py-2.5 hover:bg-page [&.active]:bg-primary-tint [&.active>span:first-child]:text-primary';

/**
 * The Sections list beside every settings page (colivo-design/web), with only
 * the pages built so far; the others come with their phase.
 */
const SettingsSections: TOC<{ Element: HTMLElement }> = <template>
  <Card
    class="overflow-hidden"
    aria-labelledby="settings-sections-title"
    ...attributes
  >
    <h2
      id="settings-sections-title"
      class="px-4 pt-4 pb-3 font-sans text-[17px] font-semibold"
    >Sections</h2>
    <nav aria-labelledby="settings-sections-title" data-test-settings-sections>
      <LinkTo
        @route="authenticated.settings.home"
        class={{ROW}}
        data-test-section="home"
      >
        <span class="text-sm font-semibold">Home &amp; landlord</span>
        <span class="text-[13px] text-muted">Address, landlord, rent and lease</span>
      </LinkTo>
      <LinkTo
        @route="authenticated.settings.rooms"
        class={{ROW}}
        data-test-section="rooms"
      >
        <span class="text-sm font-semibold">Rooms</span>
        <span class="text-[13px] text-muted">Rent and beds per room</span>
      </LinkTo>
      <LinkTo
        @route="authenticated.members"
        class={{ROW}}
        data-test-section="members"
      >
        <span class="text-sm font-semibold">Members &amp; roles</span>
        <span class="text-[13px] text-muted">Who lives here and what they do</span>
      </LinkTo>
      <LinkTo
        @route="authenticated.settings.bills"
        class={{ROW}}
        data-test-section="bills"
      >
        <span class="text-sm font-semibold">Bills &amp; categories</span>
        <span class="text-[13px] text-muted">Estimates and whom each is paid to</span>
      </LinkTo>
      <LinkTo
        @route="authenticated.contacts"
        class={{ROW}}
        data-test-section="contacts"
      >
        <span class="text-sm font-semibold">Contacts</span>
        <span class="text-[13px] text-muted">Landlord, cook and providers</span>
      </LinkTo>
      <LinkTo
        @route="authenticated.settings.index"
        class={{ROW}}
        data-test-section="rules"
      >
        <span class="text-sm font-semibold">Home rules</span>
        <span class="text-[13px] text-muted">Deposit, notice, rent changes</span>
      </LinkTo>
    </nav>
  </Card>
</template>;

export default SettingsSections;
