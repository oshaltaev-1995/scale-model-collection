import { NativeRuntimeService, nativeRuntimeAvailable } from './native-runtime.service';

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

  it('opens only explicitly safe external protocols', async () => {
    const service = new TestNativeRuntimeService();
    expect(await service.openExternal('https://omaverstas.com/en/login')).toBe(true);
    expect(service.opened).toEqual(['https://omaverstas.com/en/login']);
    await expect(service.openExternal('file:///etc/passwd')).rejects.toThrow(
      'NATIVE_EXTERNAL_URL_UNSAFE',
    );
  });
});
