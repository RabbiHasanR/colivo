/**
 * Whether a click on a table row was on one of its own links or buttons,
 * which do their own thing; anywhere else opens the row (B117, B130).
 */
export function onOwnControl(event: Event): boolean {
  return (event.target as Element).closest('a, button') !== null;
}
