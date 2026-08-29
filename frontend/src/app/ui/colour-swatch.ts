const KNOWN_COLOURS: Record<string, string> = {
  black: '#25272b',
  blue: '#476b9e',
  brown: '#82644f',
  gold: '#b69345',
  green: '#52765b',
  grey: '#8b929b',
  gray: '#8b929b',
  orange: '#c9783e',
  red: '#a74d48',
  silver: '#b8bdc4',
  white: '#f4f2eb',
  yellow: '#d3b950',
  бежевый: '#c9b89b',
  белый: '#f4f2eb',
  голубой: '#77a3bd',
  жёлтый: '#d3b950',
  желтый: '#d3b950',
  зелёный: '#52765b',
  зеленый: '#52765b',
  золотой: '#b69345',
  коричневый: '#82644f',
  красный: '#a74d48',
  оранжевый: '#c9783e',
  серебристый: '#b8bdc4',
  серый: '#8b929b',
  синий: '#476b9e',
  чёрный: '#25272b',
  черный: '#25272b',
};

export const NEUTRAL_COLOUR_SWATCH = '#d4d7dc';

export function colourSwatch(value: string | null, explicitHex: string | null = null): string {
  if (explicitHex) return explicitHex;
  const normalized = value?.trim().toLocaleLowerCase() ?? '';
  return KNOWN_COLOURS[normalized] ?? NEUTRAL_COLOUR_SWATCH;
}
