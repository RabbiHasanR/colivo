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

interface Person {
  id: string;
  name: string;
}

/**
 * What Who paid and Person offer: everyone, me, then each other person once,
 * A to Z.
 */
export function personOptions(
  people: readonly Person[],
  myId: string,
): Array<{ value: string; label: string }> {
  const others = new Map(people.map((person) => [person.id, person]));
  others.delete(myId);
  return [
    { value: '', label: 'Everyone' },
    { value: myId, label: 'Me' },
    ...byName([...others.values()]).map(({ id, name }) => ({
      value: id,
      label: name,
    })),
  ];
}
