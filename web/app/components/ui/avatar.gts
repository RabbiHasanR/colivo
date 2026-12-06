import type { TOC } from '@ember/component/template-only';
import { initials } from '../../utils/names';

type Size = 'sm' | 'md' | 'lg';

interface AvatarSignature {
  Element: HTMLSpanElement;
  /**
   * `@faded`: someone who no longer lives in the home (grey). `@photoUrl`:
   * their profile photo's link (Phase 2), shown instead of the initials.
   */
  Args: {
    name: string;
    size?: Size;
    faded?: boolean;
    photoUrl?: string | null;
  };
}

// sm: a table row (32px). md: the sidebar's profile card (36px).
// lg: My profile (64px, WebProfile.html).
const SIZES: Record<Size, string> = {
  sm: 'size-8 text-xs',
  md: 'size-9 text-[13px]',
  lg: 'size-16 text-xl',
};

function classes(size: Size = 'sm', faded = false): string {
  const colour = faded
    ? 'bg-page text-ink-soft'
    : 'bg-tag-prepaid text-tag-prepaid-ink';
  return `inline-flex shrink-0 items-center justify-center rounded-full font-semibold ${SIZES[size]} ${colour}`;
}

/**
 * A person's photo, or their initials, in a circle (colivo-design/web).
 * Decorative: the name is always written beside it.
 */
const Avatar: TOC<AvatarSignature> = <template>
  <span
    aria-hidden="true"
    class="{{classes @size @faded}} overflow-hidden"
    ...attributes
  >
    {{#if @photoUrl}}
      <img src={{@photoUrl}} alt="" class="size-full object-cover" />
    {{else}}
      {{initials @name}}
    {{/if}}
  </span>
</template>;

export default Avatar;
