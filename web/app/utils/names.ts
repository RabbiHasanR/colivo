/** The first word of a person's name, to greet them: "Rabbi Hasan" → "Rabbi". */
export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name;
}

/** An avatar's letters: first and last name's first letters, "Rabbi Hasan" → "RH". */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/);
  const first = words[0] ?? '';
  const last = words.length > 1 ? (words[words.length - 1] ?? '') : '';
  return (first.charAt(0) + last.charAt(0)).toUpperCase();
}

/**
 * A list A to Z by name, as the API sends it: a save adds to the end of the
 * cached list, or renames in place, without reading it again (B91).
 */
export function byName<T extends { name: string }>(list: readonly T[]): T[] {
  return [...list].sort((a, b) =>
    a.name.toLowerCase().localeCompare(b.name.toLowerCase()),
  );
}
