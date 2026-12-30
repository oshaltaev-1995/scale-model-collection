import { afterEach, describe, expect, it, vi } from 'vitest';
import { of, throwError } from 'rxjs';
import type { CollectionService } from '../core/collection.service';
import { type PhotoDraft, uploadPersonalPhoto } from './shelf-photo';

function setup(replacesId?: string) {
  const draft: PhotoDraft = {
    file: new File(['x'], 'image.jpg'),
    preview: '',
    id: 'draft',
    replacesId,
  };
  const signal = new AbortController().signal;
  const ids = ['first', 'second'];
  const api = {
    createUploadIntent: vi.fn(() =>
      of({ media: { id: ids.shift() }, upload: { url: '/storage', fields: {} } }),
    ),
    finalizeUpload: vi.fn((id: string) => of({ id, processing_status: 'ready' })),
    deleteMedia: vi.fn(() => of(null)),
  };
  const send = vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValue({ ok: true });
  vi.stubGlobal('fetch', send);
  api.finalizeUpload.mockReturnValueOnce(throwError(() => new Error('offline')));
  const upload = () =>
    uploadPersonalPhoto(api as unknown as CollectionService, 'item', draft, signal);
  return { api, draft, send, upload };
}

const failure = (status: number, code: string) =>
  throwError(() => ({ status, error: { detail: { code } } }));

describe('Local photo validation', () => {
  afterEach(() => vi.unstubAllGlobals());

  function local(type: string, replacesId?: string) {
    const file = new File(['test'], 'image.' + type, { type: 'image/' + type });
    const draft: PhotoDraft = { id: 'draft', preview: '', file, replacesId };
    const controller = new AbortController();
    const saveLocalPhoto = vi.fn().mockResolvedValue({ id: 'saved' });
    const api = { saveLocalPhoto } as unknown as CollectionService;
    const decode = vi.fn().mockResolvedValue(undefined);
    const revokeObjectURL = vi.fn();
    vi.stubGlobal('URL', { createObjectURL: () => 'blob:test', revokeObjectURL });
    vi.stubGlobal(
      'Image',
      class {
        decode = decode;
        removeAttribute = vi.fn();
      },
    );
    const upload = () => uploadPersonalPhoto(api, 'item', draft, controller.signal);
    return { draft, file, upload, saveLocalPhoto, decode, revokeObjectURL, controller };
  }

  it.each(['jpeg', 'png', 'webp', 'heic', 'heif'])(
    'decodes %s before committing a replacement',
    async (type) => {
      const { file, upload, saveLocalPhoto, decode, revokeObjectURL } = local(type, 'original');
      await expect(upload()).resolves.toMatchObject({ id: 'saved' });
      expect(decode).toHaveBeenCalledBefore(saveLocalPhoto);
      expect(saveLocalPhoto).toHaveBeenCalledExactlyOnceWith('item', file, 'original');
      expect(revokeObjectURL).toHaveBeenCalledExactlyOnceWith('blob:test');
    },
  );

  it.each([undefined, 'original'])('never writes a damaged photo over %s', async (replacesId) => {
    const { upload, saveLocalPhoto, decode, revokeObjectURL } = local('png', replacesId);
    decode.mockRejectedValueOnce(new Error('Corrupt image'));
    await expect(upload()).rejects.toMatchObject({ message: 'Invalid image', draftId: 'draft' });
    expect(saveLocalPhoto).not.toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledExactlyOnceWith('blob:test');
  });

  it('cancels a replacement while decoding and releases its temporary URL', async () => {
    const { upload, saveLocalPhoto, controller, revokeObjectURL } = local('jpeg', 'original');
    const pending = upload();
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' });
    expect(saveLocalPhoto).not.toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledExactlyOnceWith('blob:test');
  });

  function heifContainer(brand: string) {
    const box = (type: string, value: string) =>
      String.fromCharCode(0, 0, 0, value.length + 8) + type + value;
    return new TextEncoder().encode(
      box('ftyp', brand + '0000mif1') + box('meta', '00000000pitm') + box('mdat', 'image'),
    );
  }

  it.each(['heic', 'heif'])('allows a new %s original without a WebView decoder', async (type) => {
    const { file, upload, saveLocalPhoto, decode, revokeObjectURL } = local(type);
    const bytes = heifContainer('heic');
    Object.defineProperty(file, 'arrayBuffer', { value: async () => bytes.buffer });
    decode.mockRejectedValueOnce(new Error('No decoder'));
    await upload();
    expect(saveLocalPhoto).toHaveBeenCalledExactlyOnceWith('item', file, undefined);
    expect(revokeObjectURL).toHaveBeenCalledExactlyOnceWith('blob:test');
  });

  it.each(['heic', 'heif'])(
    'never overwrites the original with an undecodable %s',
    async (type) => {
      const { file, upload, saveLocalPhoto, decode } = local(type, 'original');
      const read = vi.fn(async () => heifContainer('heic').buffer);
      Object.defineProperty(file, 'arrayBuffer', { value: read });
      decode.mockRejectedValueOnce(new Error('Decode failed'));
      await expect(upload()).rejects.toMatchObject({ draftId: 'draft' });
      expect(saveLocalPhoto).not.toHaveBeenCalled();
      expect(read).not.toHaveBeenCalled();
    },
  );

  it('rejects empty or truncated HEIC containers even when adding a new photo', async () => {
    const bytes = heifContainer('heic');
    for (const length of [0, 4, 10, 20, bytes.length - 1]) {
      const { file, upload, saveLocalPhoto, decode } = local('heic');
      Object.defineProperty(file, 'arrayBuffer', {
        value: async () => bytes.slice(0, length).buffer,
      });
      decode.mockRejectedValueOnce(new Error('Decode failed'));
      await expect(upload()).rejects.toMatchObject({ draftId: 'draft' });
      expect(saveLocalPhoto).not.toHaveBeenCalled();
    }
  });

  it('preserves selected bytes and filename with a missing MIME type', async () => {
    const { draft, upload, saveLocalPhoto } = local('png');
    draft.file = new File(['test'], 'IMG_1428.PNG', { lastModified: 42 });
    await upload();
    expect(saveLocalPhoto).toHaveBeenCalledExactlyOnceWith(
      'item',
      expect.objectContaining({
        name: 'IMG_1428.PNG',
        type: 'image/png',
        size: 4,
        lastModified: 42,
      }),
      undefined,
    );
  });
});

describe('Resuming an interrupted photo upload', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each([
    [409, 'MEDIA_UPLOAD_NOT_FOUND'],
    [410, 'MEDIA_UPLOAD_EXPIRED'],
  ] as const)('finishes in one retry when the object is missing (%s)', async (status, code) => {
    const { api, upload, send } = setup();
    await expect(upload()).rejects.toThrow('offline');
    api.finalizeUpload.mockReturnValueOnce(failure(status, code));
    await expect(upload()).resolves.toMatchObject({ id: 'second' });
    expect(api.deleteMedia).toHaveBeenCalledExactlyOnceWith('first');
    expect(api.finalizeUpload.mock.calls).toEqual([['first'], ['first'], ['second']]);
    expect(send).toHaveBeenCalledTimes(2);
  });

  it('restarts a terminally failed upload once without deleting anything', async () => {
    const { api, upload, send } = setup();
    await expect(upload()).rejects.toThrow('offline');
    api.finalizeUpload.mockReturnValueOnce(failure(409, 'MEDIA_PROCESSING_FAILED'));
    await expect(upload()).resolves.toMatchObject({ id: 'second' });
    expect(api.deleteMedia).not.toHaveBeenCalled();
    expect(api.finalizeUpload.mock.calls).toEqual([['first'], ['first'], ['second']]);
    expect(send).toHaveBeenCalledTimes(2);
  });

  it('only confirms the same upload when storage received the file', async () => {
    const { api, upload, send } = setup();
    await expect(upload()).rejects.toThrow('offline');
    await expect(upload()).resolves.toMatchObject({ id: 'first' });
    expect(api.finalizeUpload.mock.calls).toEqual([['first'], ['first']]);
    expect(api.deleteMedia).not.toHaveBeenCalled();
    expect(api.createUploadIntent).toHaveBeenCalledOnce();
    expect(send).toHaveBeenCalledOnce();
  });

  it('does not keep retrying if the new transfer also fails', async () => {
    const { api, upload, send } = setup();
    await expect(upload()).rejects.toThrow('offline');
    api.finalizeUpload.mockReturnValue(failure(409, 'MEDIA_UPLOAD_NOT_FOUND'));
    await expect(upload()).rejects.toMatchObject({ status: 409 });
    expect(send).toHaveBeenCalledTimes(2);
    expect(api.finalizeUpload).toHaveBeenCalledTimes(3);
  });

  it('never deletes the original photo during a replacement', async () => {
    const { api, upload } = setup('original');
    await expect(upload()).rejects.toThrow('offline');
    api.finalizeUpload.mockReturnValueOnce(failure(409, 'MEDIA_UPLOAD_NOT_FOUND'));
    await expect(upload()).resolves.toMatchObject({ id: 'second' });
    expect(api.deleteMedia).not.toHaveBeenCalled();
  });

  it('retains the replacement reservation on a temporary storage failure', async () => {
    const { api, upload, send } = setup('original');
    await expect(upload()).rejects.toThrow('offline');
    api.finalizeUpload.mockReturnValueOnce(failure(503, 'MEDIA_STORAGE_UNAVAILABLE'));
    await expect(upload()).rejects.toMatchObject({ status: 503 });
    await expect(upload()).resolves.toMatchObject({ id: 'first' });
    expect(send).toHaveBeenCalledOnce();
    expect(api.deleteMedia).not.toHaveBeenCalled();
  });
});
