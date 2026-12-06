/**
 * A count of meals as the API sends it ("1.0", "2.5"), written as the
 * design does: whole counts drop their ".0". Done on the text, no float.
 */
export function mealCount(value: string): string {
  return value.includes('.') ? value.replace(/\.?0+$/, '') : value;
}

/** One person's meals in a session: "1", "0.5", or "1+1" with guests. */
export function mealText(own: string, guests: string): string {
  const guestCount = mealCount(guests);
  return guestCount === '0'
    ? mealCount(own)
    : `${mealCount(own)}+${guestCount}`;
}

/** A session's name as the design writes it: `lunch` is "Lunch". */
export function sessionName(kind: string): string {
  return kind.charAt(0).toUpperCase() + kind.slice(1);
}
