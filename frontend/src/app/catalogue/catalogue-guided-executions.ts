import { CatalogueExecution, CatalogueGuide } from '../core/catalogue.service';

// A guide can describe an execution before we have artwork. Only namespaced
// choices are local. A missing or retired catalogue UUID must never reappear.
export function guidedExecutions(
  itemId: string,
  guide: CatalogueGuide,
  visible: CatalogueExecution[],
): CatalogueExecution[] {
  const rows = new Map(visible.map((row) => [row.id, row]));
  for (const option of guide.options ?? []) {
    const { id, name } = option;
    let row = rows.get(id);
    if (!row) {
      if (!id.startsWith('guide-') || !name) continue;
      row = {
        id,
        catalogue_item_id: itemId,
        name,
        name_ru: null,
        name_en: null,
        execution_type: 'guide',
        designation: null,
        livery: null,
        modification: null,
        equipment: null,
        colours: [],
      };
    }
    const known = new Set(row.colours.map((c) => c.colour_key));
    const extra = option.shades
      .filter((s) => !known.has(s.key))
      .map((shade) => ({
        id: 'guide-' + shade.key,
        execution_id: id,
        colour_key: shade.key,
        colour_hex: shade.hex,
        name: shade.name,
        name_ru: '',
        name_en: null,
        generations: shade.generations,
        image: null,
      }));
    rows.set(id, { ...row, colours: [...row.colours, ...extra] });
  }
  const civilian = guide.civilian_execution_id && rows.get(guide.civilian_execution_id);
  if (!civilian) return [...rows.values()];
  rows.delete(civilian.id);
  return [{ ...civilian, name: $localize`:@@guideCivilian:Civilian` }, ...rows.values()];
}
