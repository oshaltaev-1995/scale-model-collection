import { colourSwatch, NEUTRAL_COLOUR_SWATCH } from './colour-swatch';

describe('colourSwatch', () => {
  it('maps conservative English and Russian colour names', () => {
    expect(colourSwatch(' Green ')).toBe('#52765b');
    expect(colourSwatch('Зелёный')).toBe('#52765b');
  });

  it('uses a neutral swatch for specialist, blank, or missing values', () => {
    expect(colourSwatch('Collector-specific metallic shade')).toBe(NEUTRAL_COLOUR_SWATCH);
    expect(colourSwatch('')).toBe(NEUTRAL_COLOUR_SWATCH);
    expect(colourSwatch(null)).toBe(NEUTRAL_COLOUR_SWATCH);
  });
});
