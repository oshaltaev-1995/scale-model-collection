import { SARATOV_HISTORICAL_LINEAGE_GROUP } from '../core/catalogue.service';

// Keep the familiar short title for the original imported names only.
export function groupingLabel(key: string, name: string): string {
  if (
    (key === SARATOV_HISTORICAL_LINEAGE_GROUP || key === 'saratov-lineage') &&
    ['Saratov historical lineage', 'Saratov Line', 'Саратовская историческая линия'].includes(name)
  ) {
    return $localize`:@@cataloguePublicMakerSaratov:Saratov line`;
  }
  return name;
}
