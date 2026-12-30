// Shared by the native catalogue packer and the signed update reader.
export function isCatalogueAssetKey(key: string) {
  return key === 'url' || key === 'logo_url' || key === 'zoom_url';
}

interface Picture {
  content_kind?: string;
  url?: string;
  zoom_url?: string | null;
  width?: number;
  height?: number;
}

interface CatalogueImages {
  items: { id: string; primary_image?: Picture | null }[];
  executions: Record<string, { colours: { id: string; image?: Picture | null }[] }[]>;
}

// Keep each execution's exact colour binding in both languages. A missing or
// recycled zoom file must never silently reintroduce a full-size clean image.
export function illustrationPairs(doc: CatalogueImages) {
  const pairs: string[][] = [];
  const clean = new Set<string>();
  const bind = (id: string, picture?: Picture | null) => {
    if (picture?.content_kind !== 'prototype_illustration') {
      if (picture?.zoom_url != null) throw Error('UNEXPECTED_CATALOGUE_ZOOM');
      return;
    }
    const { url, zoom_url, width, height } = picture;
    if (
      typeof url !== 'string' ||
      !url ||
      typeof zoom_url !== 'string' ||
      !zoom_url ||
      !width ||
      !height ||
      width > 900 ||
      height > 600 ||
      !Number.isSafeInteger(width) ||
      !Number.isSafeInteger(height) ||
      width < 1 ||
      height < 1
    )
      throw Error('INVALID_CATALOGUE_RENDITIONS');
    pairs.push([id, url, zoom_url]);
    clean.add(url);
  };
  for (const item of doc.items) bind(item.id, item.primary_image);
  for (const rows of Object.values(doc.executions)) {
    for (const row of rows) {
      for (const colour of row.colours) bind(colour.id, colour.image);
    }
  }
  if (pairs.some(([, , zoom]) => clean.has(zoom))) throw Error('REUSED_CATALOGUE_RENDITION');
  return pairs.sort();
}
