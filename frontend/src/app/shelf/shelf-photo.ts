import { firstValueFrom, timer } from 'rxjs';
import { CollectionService, ItemMedia } from '../core/collection.service';

export const personalPhotoLimit = 5;
export const photoBytes = 20 * 1024 * 1024;

const formats: Record<string, string> = {
  jpeg: 'image/jpeg',
  jpg: 'image/jpeg',
  png: 'image/png',
  webp: 'image/webp',
  heic: 'image/heic',
  heif: 'image/heif',
};
export function photoType(file: File) {
  const type = file.type.toLowerCase();
  if (Object.values(formats).includes(type)) return type;
  return !type ? formats[file.name.toLowerCase().split('.').pop() || ''] : undefined;
}

// A failed read after finalization must never cause a second upload on retry.
export interface PhotoDraft {
  id: string;
  file: File;
  preview: string;
  uploadId?: string;
}

export async function uploadPersonalPhoto(
  api: CollectionService,
  itemId: string,
  draft: PhotoDraft,
  signal: AbortSignal,
): Promise<ItemMedia> {
  const { file } = draft;
  const type = photoType(file);
  if (!type || !file.size || file.size > photoBytes) throw new Error('Invalid image');
  signal.throwIfAborted();
  if ('saveLocalPhoto' in api && typeof api.saveLocalPhoto === 'function') {
    return api.saveLocalPhoto(itemId, file);
  }
  if (!draft.uploadId) {
    const intent = await firstValueFrom(api.createUploadIntent(itemId, file.name, type, 'general'));
    const body = new FormData();
    for (const [name, value] of Object.entries(intent.upload.fields)) body.append(name, value);
    body.append('file', file, file.name);
    signal.throwIfAborted();
    // An opaque network failure can follow a successful storage write. Finalize checks the object.
    const response = await fetch(intent.upload.url, {
      method: 'POST',
      credentials: 'omit',
      body,
      signal,
    }).catch(() => null);
    signal.throwIfAborted();
    if (response && !response.ok) {
      await firstValueFrom(api.deleteMedia(intent.media.id)).catch(() => undefined);
      throw new Error('Storage rejected upload');
    }
    draft.uploadId = intent.media.id;
  }
  const id = draft.uploadId;
  let media: ItemMedia;
  try {
    media = await firstValueFrom(api.finalizeUpload(id));
  } catch (error) {
    const code = (error as { error?: { detail?: { code?: string } } })?.error?.detail?.code;
    if (code === 'MEDIA_UPLOAD_NOT_FOUND' || code === 'MEDIA_UPLOAD_EXPIRED') {
      await firstValueFrom(api.deleteMedia(id)).catch(() => undefined);
      delete draft.uploadId;
    }
    throw error;
  }
  for (let n = 0; n < 12 && media.processing_status !== 'ready'; n++) {
    if (media.processing_status === 'failed') break;
    await firstValueFrom(timer(n < 5 ? 600 : 1500));
    signal.throwIfAborted();
    const row = (await firstValueFrom(api.listMedia(itemId))).find((m) => m.id === id);
    if (!row) {
      delete draft.uploadId;
      throw new Error('Photo unavailable');
    }
    media = row;
  }
  if (media.processing_status === 'failed') {
    delete draft.uploadId;
    throw new Error('Image processing failed');
  }
  signal.throwIfAborted();
  return media;
}
