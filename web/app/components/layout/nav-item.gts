import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';

// A sidebar link; the current page's is teal (LinkTo adds `active`).
const NAV_LINK =
  'flex min-h-touch items-center gap-2.5 rounded-field px-3 text-sm ' +
  'font-medium text-ink-soft hover:bg-page ' +
  '[&.active]:bg-primary-tint [&.active]:font-semibold [&.active]:text-primary';

interface NavItemSignature {
  Element: HTMLAnchorElement;
  Args: {
    route: string;
    label: string;
    /** Marked as current on these pages, when not only its own. */
    currentWhen?: string;
  };
  /** The icon's shapes, on a 24 by 24 grid. */
  Blocks: { default: [] };
}

/** One page in the sidebar: its icon and name (colivo-design/web). */
const NavItem: TOC<NavItemSignature> = <template>
  <li><LinkTo
      @route={{@route}}
      @current-when={{@currentWhen}}
      class={{NAV_LINK}}
      ...attributes
    ><svg
        class="size-5 shrink-0"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.8"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
      >{{yield}}</svg>{{@label}}</LinkTo></li>
</template>;

export default NavItem;
