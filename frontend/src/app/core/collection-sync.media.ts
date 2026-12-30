import {
  blobBytes,
  sha256,
  type LocalCollectionService,
  type LocalPhoto,
} from './local-collection.service';
import type { SyncPhoto, SyncWrite, SyncItem } from './collection-sync.types';
import { validPhotoPosition, type PhotoFramePosition } from './photo-position';

const maxPhotoBytes = 20 * 1024 * 1024;

type Request = <T>(method: 'GET' | 'POST', path: string, body?: unknown) => Promise<T>;

function base64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

// Decoding the entire binary string at once can exhaust memory on the phone.
async function original(photo: SyncPhoto, request: Request) {
  const size = photo.byte_size;
  if (
    !Number.isSafeInteger(size) ||
    size <= 0 ||
    size > maxPhotoBytes ||
    !photo.media_type.startsWith('image/')
  )
    throw new Error('SYNC_MEDIA');
  const { body, sha256: expected } = await request<{ body: string; sha256: string }>(
    'GET',
    '/api/v1/sync/media/' + photo.id,
  );
  if (body.length !== Math.ceil(size / 3) * 4) throw new Error('SYNC_MEDIA');
  const bytes = new Uint8Array(size);
  let length = 0;
  for (let start = 0; start < body.length; start += 65536) {
    const block = atob(body.slice(start, start + 65536));
    for (let i = 0; i < block.length; i++) bytes[length++] = block.charCodeAt(i);
  }
  if (
    length !== size ||
    (photo.sha256 && photo.sha256 !== expected) ||
    (await sha256(bytes)) !== expected
  )
    throw new Error('SYNC_MEDIA');
  return { file: new File([bytes], photo.filename, { type: photo.media_type }), digest: expected };
}

function ordered(remote: SyncItem) {
  if (
    remote.media.length > 5 ||
    remote.media.some((p) => p.frame != null && !validPhotoPosition(p.frame)) ||
    new Set(remote.media.map((p) => p.id)).size !== remote.media.length ||
    (remote.media.length && remote.media.filter((p) => p.is_primary).length !== 1)
  )
    throw new Error('SYNC_MEDIA');
  return [...remote.media].sort((a, b) => a.sort_order - b.sort_order);
}

function sameOriginal(photo: LocalPhoto, remote: SyncPhoto, digest: string) {
  return (
    photo.filename === remote.filename &&
    photo.byteSize === remote.byte_size &&
    (remote.sha256 ? remote.sha256 === digest : remote.id === photo.syncMediaId)
  );
}

export async function photoWrites(
  db: LocalCollectionService,
  id: string,
  remote: SyncItem | undefined,
  request: Request,
  framesOnly = false,
) {
  const current = remote ? ordered(remote) : [];
  const files = await db.listPhotos(id);
  if (
    files.length > 5 ||
    files.some(
      (p) => p.byteSize > maxPhotoBytes || (p.frame != null && !validPhotoPosition(p.frame)),
    )
  )
    throw new Error('SYNC_MEDIA');
  // An unchanged base revision and no other gallery edits guarantee the same
  // order, even when several website originals lack hashes or share a filename.
  const reuseOrder =
    framesOnly &&
    files.length === current.length &&
    files.every(
      (file, i) =>
        current[i].filename === file.filename &&
        current[i].byte_size === file.byteSize &&
        current[i].is_primary === file.isPrimary &&
        (!file.syncMediaId || file.syncMediaId === current[i].id),
    );
  const media: NonNullable<SyncWrite['media']> = [];
  for (const [i, file] of files.entries()) {
    const fields = {
      filename: file.filename,
      media_type: file.mediaType,
      is_primary: file.isPrimary,
      ...(file.frame === undefined
        ? {}
        : { frame: file.frame && { x: file.frame.x, y: file.frame.y } }),
    };
    if (reuseOrder) {
      media.push({ ...fields, id: current[i].id });
      continue;
    }
    const blob = await db.photoBlob(file);
    const digest = await sha256(await blobBytes(blob));
    const linked = current.findIndex(
      (p) => p.id === file.syncMediaId && sameOriginal(file, p, digest),
    );
    // Older website photos have no stored hash. Request it only if the local
    // gallery has actually changed and an existing original could be reused.
    for (const entry of linked < 0 ? current : []) {
      if (!entry.sha256 && entry.filename === file.filename && entry.byte_size === file.byteSize) {
        const { sha256: hash } = await request<{ sha256: string }>(
          'GET',
          '/api/v1/sync/media/' + entry.id,
        );
        entry.sha256 = hash;
      }
    }
    const index = linked < 0 ? current.findIndex((p) => sameOriginal(file, p, digest)) : linked;
    if (index >= 0) {
      media.push({ ...fields, id: current.splice(index, 1)[0].id });
    } else {
      const upload = await request<{ upload_id: string; sha256: string }>(
        'POST',
        '/api/v1/sync/media',
        { body: await base64(blob), media_type: file.mediaType },
      );
      if (!upload.upload_id || upload.sha256 !== digest) throw new Error('SYNC_MEDIA');
      media.push({ ...fields, upload_id: upload.upload_id });
    }
  }
  return media;
}

export async function photoReads(
  db: LocalCollectionService,
  id: string | undefined,
  remote: SyncItem,
  request: Request,
) {
  const files = id ? await db.listPhotos(id) : [];
  const inventory: { file: LocalPhoto; digest: string }[] = [];
  for (const file of files) {
    try {
      inventory.push({ file, digest: await sha256(await blobBytes(await db.photoBlob(file))) });
    } catch (error) {
      if (!(error instanceof Error && error.message === 'LOCAL_PHOTO_MISSING')) throw error;
      // A damaged local original can be repaired from the corresponding verified server file.
    }
  }
  const images: {
    source: LocalPhoto | File;
    primary: boolean;
    syncMediaId: string;
    frame: PhotoFramePosition | null;
  }[] = [];
  for (const p of ordered(remote)) {
    const match = ({ file, digest }: (typeof inventory)[number]) =>
      sameOriginal(file, p, digest) && file.mediaType === p.media_type;
    let index = inventory.findIndex((entry) => entry.file.syncMediaId === p.id && match(entry));
    if (index < 0) index = inventory.findIndex(match);
    let source: LocalPhoto | File;
    if (index < 0) {
      const { file, digest } = await original(p, request);
      // Old website images lack a hash in the snapshot. Identify a matching
      // legacy local file only after checking the bytes from the owner endpoint.
      if (!p.sha256) {
        p.sha256 = digest;
        index = inventory.findIndex(match);
      }
      source = index < 0 ? file : inventory.splice(index, 1)[0].file;
    } else source = inventory.splice(index, 1)[0].file;
    images.push({ source, primary: p.is_primary, syncMediaId: p.id, frame: p.frame ?? null });
  }
  return images;
}
