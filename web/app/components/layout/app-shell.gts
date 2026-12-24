import Component from '@glimmer/component';
import { tracked } from '@glimmer/tracking';
import { action } from '@ember/object';
import { on } from '@ember/modifier';
import { guidFor } from '@ember/object/internals';
import { service } from '@ember/service';
import { LinkTo } from '@ember/routing';
import type RouterService from '@ember/routing/router-service';
import type { TOC } from '@ember/component/template-only';
import type SessionService from '../../services/session';
import type { Me } from '../../services/session';
import HomeSwitcher from '../homes/home-switcher';
import { roleLabel } from '../../utils/roles';
import Avatar from '../ui/avatar';
import Button from '../ui/button';
import NavItem from './nav-item';

interface ShellHomeSignature {
  Args: { me: Me; onChoose: (homeId: string) => void };
}

/**
 * The home this page is in, under "Colivo": plain text for a person in one
 * home; for several, a button that opens a menu of their other homes
 * (Phase 1b).
 */
const ShellHome: TOC<ShellHomeSignature> = <template>
  <span class="text-xs text-muted" data-test-shell-home>
    {{#if @me.other_homes.length}}
      <HomeSwitcher
        @current={{@me.home}}
        @homes={{@me.other_homes}}
        @onChoose={{@onChoose}}
      />
    {{else}}
      {{@me.home.name}}
    {{/if}}
  </span>
</template>;

interface AppShellSignature {
  Blocks: { default: [] };
}

/**
 * The page frame from colivo-design/web/WebHomeEmpty.html: a sidebar beside
 * the content from 1024px up; below that, a top bar whose menu button opens
 * and closes the sidebar above the content. Every Home settings page is a
 * link under its heading, for every member (B77); later phases' daily pages
 * go beside Home.
 */
export default class AppShell extends Component<AppShellSignature> {
  @service declare session: SessionService;
  @service declare router: RouterService;

  @tracked isMenuOpen = false;

  /** Meals uses the whole width beside the sidebar, for its grid (B87). */
  get isWide(): boolean {
    return this.router.currentRouteName === 'authenticated.meals';
  }

  readonly sidebarId = `${guidFor(this)}-sidebar`;
  readonly settingsId = `${guidFor(this)}-settings`;

  @action
  toggleMenu(): void {
    this.isMenuOpen = !this.isMenuOpen;
  }

  /** A page or home was chosen: on a phone, show it instead of the menu. */
  @action
  closeMenu(): void {
    this.isMenuOpen = false;
  }

  @action
  openHome(homeId: string): void {
    this.closeMenu();
    void this.session.openHome(homeId);
  }

  @action
  async logOut(): Promise<void> {
    await this.session.logOut();
  }

  <template>
    <div data-test-app-shell class="min-h-screen lg:flex">
      <header
        class="flex items-center justify-between border-b border-line bg-surface px-4 py-2 lg:hidden"
      >
        <span class="flex min-w-0 flex-col">
          <span
            class="font-display text-lg font-bold text-primary"
          >Colivo</span>
          {{#if this.session.me}}
            <ShellHome @me={{this.session.me}} @onChoose={{this.openHome}} />
          {{/if}}
        </span>
        <Button
          @variant="secondary"
          aria-controls={{this.sidebarId}}
          aria-expanded={{if this.isMenuOpen "true" "false"}}
          data-test-menu-button
          {{on "click" this.toggleMenu}}
        >
          Menu
        </Button>
      </header>

      <nav
        id={{this.sidebarId}}
        aria-label="Main"
        data-test-sidebar
        data-open={{if this.isMenuOpen "true" "false"}}
        class="hidden flex-col gap-[18px] border-b border-line bg-surface px-3.5 py-5 data-[open=true]:flex lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-58 lg:shrink-0 lg:border-r lg:border-b-0"
      >
        <div class="hidden flex-col gap-0.5 px-2 lg:flex">
          <span
            class="font-display text-lg font-bold text-primary"
          >Colivo</span>
          {{#if this.session.me}}
            <ShellHome @me={{this.session.me}} @onChoose={{this.openHome}} />
          {{/if}}
        </div>
        {{#if this.session.me}}
          <div
            class="flex flex-col gap-4 lg:min-h-0 lg:flex-1 lg:overflow-y-auto"
          >
            <ul class="flex flex-col gap-1" data-test-nav-main>
              <NavItem
                @route="authenticated.index"
                @label="Home"
                data-test-nav-home
                {{on "click" this.closeMenu}}
              ><path
                  d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"
                /></NavItem>
              <NavItem
                @route="authenticated.meals"
                @label="Meals"
                data-test-nav-meals
                {{on "click" this.closeMenu}}
              ><rect x="3" y="4" width="18" height="17" rx="2" /><path
                  d="M3 10h18M9 4v17M15 4v17"
                /></NavItem>
              <NavItem
                @route="authenticated.expenses"
                @label="Expenses"
                data-test-nav-expenses
                {{on "click" this.closeMenu}}
              ><path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" /><path
                  d="M9 8h6M9 12h6M9 16h3"
                /></NavItem>
              <NavItem
                @route="authenticated.i-paid"
                @label="I paid"
                data-test-nav-i-paid
                {{on "click" this.closeMenu}}
              ><circle cx="12" cy="12" r="9" /><path
                  d="M12 8v8M8 12h8"
                /></NavItem>
              <NavItem
                @route="authenticated.bills-to-pay"
                @label="Bills to pay"
                data-test-nav-bills-to-pay
                {{on "click" this.closeMenu}}
              ><rect x="4" y="3" width="16" height="18" rx="2" /><path
                  d="M8 8h8M8 12h8M8 16h5"
                /></NavItem>
            </ul>
            <div class="flex flex-col gap-1">
              <h2
                id={{this.settingsId}}
                class="px-3 font-sans text-xs font-medium text-muted"
                data-test-nav-settings-title
              >Home settings</h2>
              <ul
                class="flex flex-col gap-1"
                aria-labelledby={{this.settingsId}}
                data-test-nav-settings
              >
                <NavItem
                  @route="authenticated.settings.home"
                  @label="Home & landlord"
                  data-test-nav-landlord
                  {{on "click" this.closeMenu}}
                ><circle cx="8" cy="15" r="4" /><path
                    d="M11 12l9-9M16 7l3 3"
                  /></NavItem>
                <NavItem
                  @route="authenticated.settings.rooms"
                  @currentWhen="authenticated.settings.rooms authenticated.settings.room"
                  @label="Rooms"
                  data-test-nav-rooms
                  {{on "click" this.closeMenu}}
                ><circle cx="7" cy="10.5" r="1.8" /><path
                    d="M3 18V6M3 14h18v4M21 14v-2a3 3 0 0 0-3-3h-7v5"
                  /></NavItem>
                <NavItem
                  @route="authenticated.members"
                  @label="Members"
                  data-test-nav-members
                  {{on "click" this.closeMenu}}
                ><circle cx="9" cy="8" r="3.5" /><path
                    d="M2.5 20c1-3.5 3.6-5.5 6.5-5.5s5.5 2 6.5 5.5"
                  /><circle cx="17" cy="9" r="2.5" /><path
                    d="M17 14c2.3 0 4 1.5 4.5 4.5"
                  /></NavItem>
                <NavItem
                  @route="authenticated.settings.rules"
                  @label="Home rules"
                  data-test-nav-rules
                  {{on "click" this.closeMenu}}
                ><circle cx="12" cy="12" r="3" /><path
                    d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"
                  /></NavItem>
                <NavItem
                  @route="authenticated.settings.bills"
                  @label="Bills"
                  data-test-nav-bills
                  {{on "click" this.closeMenu}}
                ><rect x="3" y="6" width="18" height="12" rx="2" /><circle
                    cx="12"
                    cy="12"
                    r="2.5"
                  /><path d="M6.5 12h.01M17.5 12h.01" /></NavItem>
                <NavItem
                  @route="authenticated.settings.funds"
                  @label="Funds"
                  data-test-nav-funds
                  {{on "click" this.closeMenu}}
                ><rect x="3" y="7" width="18" height="13" rx="2" /><path
                    d="M3 11h18M16 15.5h2M6 7l9-3 2 3"
                  /></NavItem>
                <NavItem
                  @route="authenticated.contacts"
                  @label="Contacts"
                  data-test-nav-contacts
                  {{on "click" this.closeMenu}}
                ><rect x="5" y="3" width="15" height="18" rx="2" /><circle
                    cx="12.5"
                    cy="10"
                    r="2.3"
                  /><path
                    d="M8.5 17c.6-2 2.2-3 4-3s3.4 1 4 3M3 8h2M3 12h2M3 16h2"
                  /></NavItem>
              </ul>
            </div>
          </div>
          <div class="mt-auto flex flex-col gap-1">
            <LinkTo
              @route="authenticated.profile"
              class="flex min-h-touch items-center gap-2.5 rounded-xl bg-page p-2.5 hover:bg-line"
              data-test-nav-profile
              {{on "click" this.closeMenu}}
            >
              <Avatar
                @name={{this.session.me.membership.name}}
                @photoUrl={{this.session.me.membership.photo_url}}
                @size="md"
              />
              {{! One text for screen readers: "Rabbi Hasan · Owner". }}
              <span class="flex min-w-0 flex-col" data-test-shell-person>
                <span
                  class="truncate text-[13px] font-semibold"
                >{{this.session.me.membership.name}}</span>
                <span class="sr-only"> · </span>
                <span class="text-[11px] text-muted">{{roleLabel
                    this.session.me.membership.role
                  }}</span>
              </span>
            </LinkTo>
            <button
              type="button"
              class="min-h-touch rounded-field px-3 text-left text-sm font-medium text-ink-soft hover:bg-page"
              data-test-log-out
              {{on "click" this.logOut}}
            >Log out</button>
          </div>
        {{/if}}
      </nav>

      <main class="min-w-0 flex-1 px-4 pt-7 pb-10 sm:px-6 lg:px-10">
        <div
          class="mx-auto flex w-full flex-col gap-5
            {{if this.isWide 'max-w-none' 'max-w-[1180px]'}}"
          data-test-page-frame
        >
          {{yield}}
        </div>
      </main>
    </div>
  </template>
}
