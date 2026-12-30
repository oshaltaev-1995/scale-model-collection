import { firstValueFrom, timer } from 'rxjs';
import { CollectionService, ItemMedia } from '../core/collection.service';
import { RequestAttempt } from '../core/request-attempt';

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
  intent?: RequestAttempt;
  uploadId?: string;
  replacesId?: string;
}

export class InvalidPhotoError extends Error {
  constructor(readonly draftId: string) {
    super('Invalid image');
  }
}

// Some WebViews lack HEIF support. For a new original only, allow storage
// without a preview if the ISO BMFF container has intact top-level boxes.
// This checks boundaries and required data, not the compressed image stream.
async function hasHeifContainer(file: File): Promise<boolean> {
  const view = new DataView(await file.arrayBuffer());
  const tag = (at: number) =>
    String.fromCharCode(
      view.getUint8(at),
      view.getUint8(at + 1),
      view.getUint8(at + 2),
      view.getUint8(at + 3),
    );
  let brand = false;
  let metadata = false;
  let data = false;
  for (let at = 0; at < view.byteLength;) {
    const remaining = view.byteLength - at;
    if (remaining < 8) return false;
    const type = tag(at + 4);
    let size = view.getUint32(at) || remaining;
    const header = size === 1 ? 16 : 8;
    if (header === 16) {
      // The upload limit is 20 MiB, so an extended size must fit in 32 bits.
      if (remaining < 16 || view.getUint32(at + 8) !== 0) return false;
      size = view.getUint32(at + 12);
    }
    if (size < header || size > remaining) return false;
    if (type === 'ftyp') {
      if (size < header + 8 || size % 4) return false;
      for (let i = at + header; i < at + size && !brand; i += 4) {
        if (i !== at + header + 4) brand = /^(?:hei[cfmsx]|hev[cx]|mif1|msf1)$/.test(tag(i));
      }
    } else if (type === 'meta' && size >= header + 12) metadata = true;
    else if (type === 'mdat' && size > header) data = true;
    at += size;
  }
  return brand && metadata && data;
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
    // A file picker can provide a recognised extension without a MIME type.
    // The local library needs the MIME type for both storage and later display.
    const local = file.type
      ? file
      : new File([file], file.name, { type, lastModified: file.lastModified });
    const image = new Image();
    const url = URL.createObjectURL(local);
    const stop = () => image.removeAttribute('src');
    signal.addEventListener('abort', stop, { once: true });
    try {
      image.src = url;
      await image.decode();
    } catch {
      signal.throwIfAborted();
      // Replacements are destructive. A container check alone must never
      // authorise overwriting the original when the WebView cannot decode it.
      const heif = type === 'image/heic' || type === 'image/heif';
      if (draft.replacesId || !heif || !(await hasHeifContainer(local))) {
        signal.throwIfAborted();
        throw new InvalidPhotoError(draft.id);
      }
    } finally {
      signal.removeEventListener('abort', stop);
      URL.revokeObjectURL(url);
    }
    signal.throwIfAborted();
    return api.saveLocalPhoto(itemId, local, draft.replacesId);
  }
  const resuming = !!draft.uploadId;
  if (!draft.uploadId) {
    // Until the server returns the reservation, retry the same draft, even when
    // two files in a batch have identical names or are both replacements.
    const requestId = (draft.intent ??= new RequestAttempt()).idFor(itemId, draft.id);
    const intent = await firstValueFrom(
      api.createUploadIntent(itemId, file.name, type, 'general', draft.replacesId, requestId),
    ).catch((error) => {
      if (error.status === 404 || error.status === 410) delete draft.intent;
      throw error;
    });
    delete draft.intent;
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
      if (!draft.replacesId)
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
    const failure = error as { status?: number; error?: { detail?: { code?: string } } };
    const code = failure?.error?.detail?.code;
    const missing = code === 'MEDIA_UPLOAD_NOT_FOUND' || code === 'MEDIA_UPLOAD_EXPIRED';
    const failed = failure.status === 409 && code === 'MEDIA_PROCESSING_FAILED';
    if (missing || failed) {
      if (missing && !draft.replacesId)
        await firstValueFrom(api.deleteMedia(id)).catch(() => undefined);
      delete draft.uploadId;
      // Resume can retry one missing, expired or terminally failed upload. A transient
      // failure keeps its ID, since the server may have received the original photo.
      if (resuming) return uploadPersonalPhoto(api, itemId, draft, signal);
    }
    if (draft.replacesId && code && failure.status && failure.status < 500) delete draft.uploadId;
    throw error;
  }
  for (let n = 0; n < 12 && media.processing_status !== 'ready'; n++) {
    if (media.processing_status === 'failed') break;
    await firstValueFrom(timer(n < 5 ? 600 : 1500));
    signal.throwIfAborted();
    // A replacement stays out of the gallery until its original can be swapped atomically.
    if (draft.replacesId) {
      try {
        media = await firstValueFrom(api.finalizeUpload(id));
      } catch (error) {
        if ((error as { status?: number }).status === 409) delete draft.uploadId;
        throw error;
      }
      continue;
    }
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
  if (draft.replacesId && media.processing_status !== 'ready')
    throw new Error('Replacement pending');
  return media;
}
