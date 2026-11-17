/** A typed UI return marker. The collection settings route still authorizes ownership. */
export function showcasePreview(value: string | null | undefined): string | null {
  return value && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value) ? value : null;
}
