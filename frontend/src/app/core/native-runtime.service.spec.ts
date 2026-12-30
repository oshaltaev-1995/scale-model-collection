import { NativeRuntimeService, nativeRuntimeAvailable } from './native-runtime.service';
import { vi } from 'vitest';

class TestNativeRuntimeService extends NativeRuntimeService {
  readonly opened: string[] = [];
  readonly written: { path: string; body: Uint8Array }[] = [];
  selected: string | null = '/Users/test/collection.zip';
  saved: string | null = '/Users/test/export.zip';
  source = new Uint8Array([1, 2, 3]);

  override readonly isNative = true;

  protected override async loadBindings() {
    return {
      open: async () => this.selected,
      save: async () => this.saved,
      readFile: async () => this.source,
      writeFile: async (path: string, body: Uint8Array) => {
        this.written.push({ path, body });
      },
      openUrl: async (url: string) => {
        this.opened.push(url);
      },
    };
  }
}

describe('NativeRuntimeService', () => {
  it('is disabled in an ordinary browser test runtime', () => {
    expect(nativeRuntimeAvailable()).toBe(false);
    expect(new NativeRuntimeService().isNative).toBe(false);
  });

  it('round-trips user-selected files without granting arbitrary paths', async () => {
    const service = new TestNativeRuntimeService();
    const picked = await service.pickPortableZip();
    expect(picked?.file.name).toBe('collection.zip');
    expect([...new Uint8Array(await picked!.file.arrayBuffer())]).toEqual([1, 2, 3]);

    expect(await service.saveBlob(new Blob([new Uint8Array([4, 5])]), 'backup.zip')).toBe(true);
    expect(service.written).toEqual([
      { path: '/Users/test/export.zip', body: new Uint8Array([4, 5]) },
    ]);
  });

  it('uses the iOS share sheet for exported files instead of the unreliable document write path', async () => {
    const tauriDescriptor = Object.getOwnPropertyDescriptor(window, '__TAURI_INTERNALS__');
    const userAgentDescriptor = Object.getOwnPropertyDescriptor(navigator, 'userAgent');
    const shareDescriptor = Object.getOwnPropertyDescriptor(navigator, 'share');
    const canShareDescriptor = Object.getOwnPropertyDescriptor(navigator, 'canShare');
    const share = vi.fn(async (data: ShareData) => {
      void data;
    });

    Object.defineProperty(window, '__TAURI_INTERNALS__', { configurable: true, value: {} });
    Object.defineProperty(navigator, 'userAgent', {
      configurable: true,
      value: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X)',
    });
    Object.defineProperty(navigator, 'share', { configurable: true, value: share });
    Object.defineProperty(navigator, 'canShare', {
      configurable: true,
      value: ({ files }: ShareData) => files?.length === 1,
    });

    try {
      const service = new TestNativeRuntimeService();
      expect(await service.saveBlob(new Blob(['portable']), 'portable-v1.3.zip')).toBe(true);
      expect(share).toHaveBeenCalledOnce();
      const payload = share.mock.calls[0]?.[0] as ShareData;
      expect(payload.title).toBe('portable-v1.3.zip');
      expect(payload.files?.[0]?.name).toBe('portable-v1.3.zip');
      expect(service.written).toEqual([]);
    } finally {
      restoreProperty(window, '__TAURI_INTERNALS__', tauriDescriptor);
      restoreProperty(navigator, 'userAgent', userAgentDescriptor);
      restoreProperty(navigator, 'share', shareDescriptor);
      restoreProperty(navigator, 'canShare', canShareDescriptor);
    }
  });

  it.each(['cancel', 'unavailable', 'failed'])(
    'handles %s on a touch iPad in desktop browsing mode without writing an empty file',
    async (mode) => {
      const tauri = Object.getOwnPropertyDescriptor(window, '__TAURI_INTERNALS__');
      const config = {
        userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15)',
        maxTouchPoints: 5,
        share: vi.fn(async () => {
          throw new DOMException('share', mode === 'cancel' ? 'AbortError' : 'NotAllowedError');
        }),
        canShare: () => mode !== 'unavailable',
      };
      const prior = Object.keys(config).map(
        (key) => [key, Object.getOwnPropertyDescriptor(navigator, key)] as const,
      );
      try {
        Object.defineProperty(window, '__TAURI_INTERNALS__', { configurable: true, value: {} });
        for (const [key, value] of Object.entries(config))
          Object.defineProperty(navigator, key, { configurable: true, value });
        const service = new TestNativeRuntimeService();
        const saved = service.saveBlob(new Blob(['archive']), 'archive.zip');
        if (mode === 'cancel') expect(await saved).toBe(false);
        if (mode === 'unavailable') await expect(saved).rejects.toThrow('NATIVE_SHARE_UNAVAILABLE');
        if (mode === 'failed')
          await expect(saved).rejects.toMatchObject({ name: 'NotAllowedError' });
        expect(config.share).toHaveBeenCalledTimes(mode === 'unavailable' ? 0 : 1);
        expect(service.written).toEqual([]);
      } finally {
        restoreProperty(window, '__TAURI_INTERNALS__', tauri);
        for (const [key, descriptor] of prior) restoreProperty(navigator, key, descriptor);
      }
    },
  );

  it('opens only explicitly safe external protocols', async () => {
    const service = new TestNativeRuntimeService();
    expect(await service.openExternal('https://omaverstas.com/en/login')).toBe(true);
    expect(service.opened).toEqual(['https://omaverstas.com/en/login']);
    await expect(service.openExternal('file:///etc/passwd')).rejects.toThrow(
      'NATIVE_EXTERNAL_URL_UNSAFE',
    );
  });
});

function restoreProperty(
  target: object,
  key: PropertyKey,
  descriptor: PropertyDescriptor | undefined,
): void {
  if (descriptor) {
    Object.defineProperty(target, key, descriptor);
  } else {
    Reflect.deleteProperty(target, key);
  }
}
