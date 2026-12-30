import { CatalogueExecutionColour } from '../core/catalogue.service';

export type ColourSample = Pick<
  CatalogueExecutionColour,
  'id' | 'name' | 'colour_key' | 'colour_hex'
>;

export interface ColourFamily {
  label: string;
  shades: ColourSample[];
}

// Keys describe body colours, never the interior or artwork. Keep liveries and
// unknown shades distinct instead of guessing their family from a display HEX.
function family(colour: ColourSample): string {
  switch (colour.colour_key) {
    case 'bottle-green':
    case 'light-green':
    case 'light-grass':
    case 'dark-grass':
    case 'mint-green':
    case 'metallic-green':
    case 'mint':
    case 'cypress':
    case 'emerald':
    case 'swamp':
    case 'menthol':
    case 'green':
    case 'gray-green':
    case 'dark-green':
    case 'lime-green':
    case 'khaki':
    case 'grass':
    case 'olive':
    case 'dark-olive':
    case 'pistachio':
      return $localize`:@@guideGreens:Greens`;
    case 'gray-blue':
    case 'metallic-blue':
    case 'dark-light-blue':
    case 'blue':
    case 'light-blue':
    case 'dark-blue':
    case 'turquoise':
      return $localize`:@@guideBlues:Blues and turquoise`;
    case 'brick-red':
    case 'coral-red':
    case 'corrida':
    case 'dark-brick':
    case 'coral':
    case 'raspberry':
    case 'deep-cherry':
    case 'red':
    case 'scarlet':
    case 'burgundy':
    case 'cherry':
      return $localize`:@@guideReds:Reds`;
    case 'ochre':
    case 'mustard':
    case 'bright-yellow':
    case 'pale-yellow':
    case 'dark-yellow':
    case 'lemon':
    case 'canary':
    case 'carrot':
    case 'yellow':
    case 'apelsin':
    case 'orange':
      return $localize`:@@guideYellows:Yellows and oranges`;
    case 'vanilla':
    case 'cold-white':
    case 'milk-white':
    case 'gray-white':
    case 'cream':
    case 'beige':
    case 'light-beige':
    case 'sand':
    case 'ivory':
    case 'white':
      return $localize`:@@guideWhites:Whites and beige`;
    case 'latte':
    case 'light-brown':
    case 'brown':
      return $localize`:@@guideBrowns:Browns`;
    case 'lilac':
    case 'blue-violet':
    case 'violet':
      return $localize`:@@guidePurples:Violets and lilacs`;
    case 'light-gray':
    case 'silver':
    case 'gray':
    case 'black':
      return $localize`:@@guideGreys:Greys and black`;
    default:
      return colour.name;
  }
}

export function colourFamilies(colours: ColourSample[]): ColourFamily[] {
  const groups = new Map<string, ColourFamily>();
  for (const colour of colours) {
    const label = family(colour);
    const group = groups.get(label) ?? { label, shades: [] };
    group.shades.push(colour);
    groups.set(label, group);
  }
  return [...groups.values()];
}
