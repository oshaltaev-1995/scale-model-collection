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

  it('uses an explicit visual shade before the textual colour mapping', () => {
    expect(colourSwatch('Green', '#A1B2C3')).toBe('#A1B2C3');
    expect(colourSwatch('Collector-specific metallic shade', '#112233')).toBe('#112233');
  });
});
