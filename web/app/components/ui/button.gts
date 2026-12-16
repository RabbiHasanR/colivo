import type { TOC } from '@ember/component/template-only';

type Variant =
  | 'primary'
  | 'secondary'
  | 'outline'
  | 'dashed'
  | 'danger'
  | 'danger-outline'
  | 'link'
  | 'danger-link';
type Size = 'md' | 'lg';

interface ButtonSignature {
  Element: HTMLButtonElement;
  Args: { variant?: Variant; size?: Size };
  Blocks: { default: [] };
}

// At least 44px tall: the design's minimum tap target (--spacing-touch).
const BASE =
  'inline-flex items-center justify-center gap-2 font-semibold ' +
  'whitespace-nowrap transition-colors focus-visible:outline-2 ' +
  'focus-visible:outline-offset-2 focus-visible:outline-primary ' +
  'disabled:cursor-not-allowed';

// Faded while it can't be pressed.
const FADED = 'disabled:opacity-50';

const VARIANTS: Record<Variant, string> = {
  // Grey while it can't be pressed: "Deactivate after the handover",
  // "Can't send: more than you hold" (WebConfirm.html, WebHandover.html).
  primary:
    'bg-primary px-[18px] text-white hover:bg-primary-hover ' +
    'disabled:bg-field disabled:text-ink-soft',
  secondary: `border border-field bg-surface px-[18px] text-ink hover:bg-page ${FADED}`,
  outline: `border border-primary bg-surface px-[18px] text-primary hover:bg-primary-tint ${FADED}`,
  // "+ Add phone", "+ Add email": something optional to add (colivo-design).
  dashed: `border border-dashed border-primary bg-surface px-3.5 text-primary hover:bg-primary-tint ${FADED}`,
  // "Reject and tell Maruf": the main action of a refusal.
  danger: `bg-owes px-[18px] text-white hover:bg-owes-ink ${FADED}`,
  // "Mark as left": a change that can't be undone here.
  'danger-outline': `border border-owes bg-surface px-3.5 text-owes hover:bg-owes-tint ${FADED}`,
  // Text actions in a row ("Roles · Deactivate"); still 44px tall to tap.
  link: `min-h-touch px-1 text-[13px] text-primary hover:text-primary-hover ${FADED}`,
  'danger-link': `min-h-touch px-1 text-[13px] text-owes hover:text-owes-ink ${FADED}`,
};

// md: most buttons. lg: a form's main action (48px, 12px corners).
// Text links set their own height and size, so they take no size.
const SIZES: Record<Size, string> = {
  md: 'min-h-touch rounded-field text-sm',
  lg: 'min-h-12 rounded-xl text-[15px]',
};

/** A button's classes, also for a link that looks like one. */
export function buttonClasses(
  variant: Variant = 'primary',
  size: Size = 'md',
): string {
  const isLink = variant === 'link' || variant === 'danger-link';
  return `${BASE} ${VARIANTS[variant]} ${isLink ? '' : SIZES[size]}`;
}

/**
 * <Button @variant="secondary" {{on "click" this.toggle}} data-test-menu-button>
 *   Menu
 * </Button>
 * <Button type="submit" @size="lg">Log in</Button>
 */
const Button: TOC<ButtonSignature> = <template>
  <button type="button" class={{buttonClasses @variant @size}} ...attributes>
    {{yield}}
  </button>
</template>;

export default Button;
