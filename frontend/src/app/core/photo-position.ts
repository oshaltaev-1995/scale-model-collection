/** Focal point in the original image, in integer percentages. */
export interface PhotoFramePosition {
  x: number;
  y: number;
}

export function validPhotoPosition(value: unknown): value is PhotoFramePosition {
  if (!value || typeof value !== 'object' || !('x' in value) || !('y' in value)) return false;
  return [value.x, value.y].every(
    (v) => typeof v === 'number' && Number.isInteger(v) && v >= 0 && v <= 100,
  );
}

export function legacyPhotoPosition(id: string): PhotoFramePosition | null {
  if (!/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/iu.test(id)) return null;
  try {
    const raw = localStorage.getItem('oma.photoFrame.' + id);
    const value: unknown = raw && JSON.parse(raw);
    return validPhotoPosition(value) ? { x: value.x, y: value.y } : null;
  } catch {
    return null;
  }
}
