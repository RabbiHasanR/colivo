/** Seconds left to wait, as on colivo-design/web/WebAuthErrors.html: `14:52`. */
export function formatCountdown(seconds: number): string {
  const left = Math.max(0, Math.ceil(seconds));
  const minutes = Math.floor(left / 60);
  const rest = String(left % 60).padStart(2, '0');
  return `${minutes}:${rest}`;
}

/** When `seconds` from now is, as a clock time in milliseconds. */
export function endsAt(seconds: number | null): number {
  return Date.now() + (seconds ?? 0) * 1000;
}
