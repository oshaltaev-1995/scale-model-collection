import { Injectable } from '@angular/core';

export interface NativeFile {
  file: File;
  path: string;
}

interface NativeBindings {
  open(options: {
    directory?: boolean;
    multiple?: boolean;
    filters?: { name: string; extensions: string[] }[];
  }): Promise<string | string[] | null>;
  save(options: {
    defaultPath?: string;
    filters?: { name: string; extensions: string[] }[];
  }): Promise<string | null>;
  readFile(path: string): Promise<Uint8Array>;
  writeFile(path: string, contents: Uint8Array): Promise<void>;
  openUrl(url: string): Promise<void>;
}

@Injectable({ providedIn: 'root' })
export class NativeRuntimeService {
  readonly isNative = nativeRuntimeAvailable();

  async pickPortableZip(): Promise<NativeFile | null> {
    if (!this.isNative) return null;
    const bindings = await this.loadBindings();
    const selected = await bindings.open({
      directory: false,
      multiple: false,
      filters: [{ name: 'Portable ZIP', extensions: ['zip'] }],
    });
    const path = Array.isArray(selected) ? selected[0] : selected;
    if (!path) return null;
    const body = await bindings.readFile(path);
    return {
      path,
      file: new File([copyBuffer(body)], filename(path), { type: 'application/zip' }),
    };
  }

  async saveBlob(blob: Blob, suggestedName: string): Promise<boolean> {
    if (!this.isNative) return false;
    const file = new File([blob], suggestedName, {
      type: blob.type || 'application/octet-stream',
    });
    if (iosNativeRuntime()) {
      // The generic file-provider fallback can create a zero-byte ZIP on iOS.
      if (!navigator.share || !navigator.canShare?.({ files: [file] }))
        throw Error('NATIVE_SHARE_UNAVAILABLE');
      try {
        await navigator.share({ files: [file], title: suggestedName });
        return true;
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') return false;
        throw error;
      }
    }
    const bindings = await this.loadBindings();
    const path = await bindings.save({
      defaultPath: suggestedName,
      filters: suggestedName.toLowerCase().endsWith('.pdf')
        ? [{ name: 'PDF', extensions: ['pdf'] }]
        : [{ name: 'Portable ZIP', extensions: ['zip'] }],
    });
    if (!path) return false;
    await bindings.writeFile(path, new Uint8Array(await blob.arrayBuffer()));
    return true;
  }

  async openExternal(url: string): Promise<boolean> {
    if (!this.isNative) return false;
    const parsed = new URL(url);
    if (!['http:', 'https:', 'mailto:'].includes(parsed.protocol)) {
      throw new Error('NATIVE_EXTERNAL_URL_UNSAFE');
    }
    const bindings = await this.loadBindings();
    await bindings.openUrl(parsed.toString());
    return true;
  }

  protected async loadBindings(): Promise<NativeBindings> {
    const [{ open, save }, { readFile, writeFile }, { openUrl }] = await Promise.all([
      import('@tauri-apps/plugin-dialog'),
      import('@tauri-apps/plugin-fs'),
      import('@tauri-apps/plugin-opener'),
    ]);
    return { open, save, readFile, writeFile, openUrl };
  }
}

export function nativeRuntimeAvailable(): boolean {
  return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;
}

export function desktopRuntimeAvailable(): boolean {
  return nativeRuntimeAvailable() && !iosNativeRuntime() && !/Android/u.test(navigator.userAgent);
}

function iosNativeRuntime(): boolean {
  if (!nativeRuntimeAvailable() || typeof navigator === 'undefined') return false;
  return (
    /iPad|iPhone|iPod/u.test(navigator.userAgent) ||
    (/Macintosh/u.test(navigator.userAgent) && navigator.maxTouchPoints > 1)
  );
}

function filename(path: string): string {
  const normalized = decodeURIComponent(path).replace(/\\/gu, '/').replace(/\/$/u, '');
  return normalized.split('/').pop() || 'portable.zip';
}

function copyBuffer(bytes: Uint8Array): ArrayBuffer {
  const copy = new Uint8Array(bytes.byteLength);
  copy.set(bytes);
  return copy.buffer;
}
