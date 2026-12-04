import type { TOC } from '@ember/component/template-only';
import { LinkTo } from '@ember/routing';

interface PageHeaderSignature {
  /** The link back: its attributes carry the page's test selector. */
  Element: HTMLAnchorElement;
  Args: {
    title: string;
    /** Where it goes back to, in words and as a route: "Members". */
    back: string;
    route: string;
  };
  /** Beside the title: their photo. */
  Blocks: { default: [] };
}

/** The top of one person's page: back to the list, their photo and name. */
const PageHeader: TOC<PageHeaderSignature> = <template>
  <header class="flex flex-col gap-2">
    <p class="text-[13px]">
      <LinkTo
        @route={{@route}}
        class="-my-3 inline-flex min-h-touch items-center text-primary hover:text-primary-hover"
        ...attributes
      >‹ {{@back}}</LinkTo>
    </p>
    <div class="flex min-w-0 items-center gap-3.5">
      {{yield}}
      <h1 class="min-w-0 text-3xl font-semibold break-words">{{@title}}</h1>
    </div>
  </header>
</template>;

export default PageHeader;
