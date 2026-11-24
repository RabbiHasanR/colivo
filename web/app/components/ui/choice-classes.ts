/**
 * The pill choices of colivo-design/web (Home rules: "None", "1 month"…):
 * white with a border, the chosen one teal. Put on a `<label>` around a
 * visually hidden radio, so the keyboard and screen readers get a radio group.
 */
export function choiceClasses(selected: boolean): string {
  const base =
    'inline-flex min-h-touch cursor-pointer items-center rounded-full border px-3.5 text-sm ' +
    'has-disabled:cursor-default has-focus-visible:outline-2 ' +
    'has-focus-visible:outline-offset-2 has-focus-visible:outline-primary';
  return selected
    ? `${base} border-primary bg-primary-tint font-semibold text-primary`
    : `${base} border-field bg-surface text-ink has-enabled:hover:bg-page`;
}
