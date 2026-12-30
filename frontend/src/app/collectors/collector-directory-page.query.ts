// Both entry points must use the same search identity as the directory API and its cursor.
export function normalizeCollectorQuery(value: string): string {
  return value
    .normalize('NFKC')
    .trim()
    .replace(/\s+/gu, ' ')
    .toLocaleLowerCase('und')
    .replaceAll('\u0307', '')
    .replaceAll('\u03c2', '\u03c3');
}

export function validCollectorQuery(value: string): boolean {
  const length = [...value].length;
  return length >= 2 && length <= 80 && !/\p{C}/u.test(value);
}
