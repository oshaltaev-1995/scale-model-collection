import { communityPreview } from './community-preview';
import { inject, Injectable } from '@angular/core';

import { NativeRuntimeService } from './native-runtime.service';

/** Current web release scope, independent of server authorization or stored data. */
@Injectable({ providedIn: 'root' })
export class ReleaseFeatures {
  private readonly native = inject(NativeRuntimeService);

  /** Legacy multi-collection picker. The web shelf uses the default collection. */
  readonly personalCollectionsEnabled = this.native.isNative;
  readonly legacyWorkspaceEnabled = this.native.isNative;
  readonly appsEnabled = communityPreview || this.native.isNative;
  readonly socialEnabled = communityPreview && !this.native.isNative;
  readonly exchangeEnabled = this.socialEnabled;
}

const DEFERRED_ROOTS = new Set([
  'home',
  'apps',
  'demo',
  'getting-started',
  'collections',
  'items',
  'transfers',
  'analytics',
  'profile',
  'privacy',
  'feed',
  'following',
  'followers',
  'collectors',
  'saved',
  'community',
  'messages',
  'notifications',
  'moderation',
  's',
  'u',
]);
const DEFERRED_CATALOGUE_PAGES = new Set(['contributions', 'media', 'media-review', 'duplicates']);
const LOCAL_ORIGIN = 'https://release-navigation.invalid';

interface ReleaseUrl {
  value: string;
  segments: string[];
}

function unsafeCharacters(value: string): boolean {
  return (
    value.includes('\\') ||
    [...value].some((char) => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)
  );
}

function localReleaseUrl(value: string | null | undefined): ReleaseUrl | null {
  if (!value || unsafeCharacters(value) || /%(?![\da-f]{2})/iu.test(value)) return null;
  const local = value.trim();
  if (!local.startsWith('/') || local.startsWith('//')) return null;
  try {
    const url = new URL(local, LOCAL_ORIGIN);
    if (url.origin !== LOCAL_ORIGIN) return null;
    const parts = url.pathname.split('/');
    if (['ru', 'en'].includes(decodeURIComponent(parts[1] ?? ''))) parts.splice(1, 1);
    const pathname = parts.join('/') || '/';
    const decoded = decodeURIComponent(pathname);
    if (unsafeCharacters(decoded) || decoded.startsWith('//')) return null;
    const segments = decoded
      .split('/')
      .filter(Boolean)
      .map((segment) => segment.split(/[;(]/u, 1)[0]);
    // Classify encoded locale separators conservatively as well as ordinary localized URLs.
    if (segments[0] === 'ru' || segments[0] === 'en') segments.shift();
    return { value: `${pathname}${url.search}${url.hash}`, segments };
  } catch {
    return null;
  }
}

const communityRoots = new Set([
  'profile',
  'privacy',
  'following',
  'followers',
  'collectors',
  'saved',
  'community',
  'messages',
  'notifications',
  'moderation',
  'u',
]);

export function headerSearchScope(path: string): 'catalogue' | 'models' | 'collectors' {
  const section = localReleaseUrl(path)?.segments[0];
  if (section === 'catalogue') return 'catalogue';
  return section && communityRoots.has(section) ? 'collectors' : 'models';
}

function deferred(url: ReleaseUrl): boolean {
  const [section, page, id] = url.segments;
  if (communityPreview && (section === 'apps' || communityRoots.has(section))) return false;
  if (
    section === 'collections' &&
    (url.segments.length === 1 ||
      (page === 'new' && url.segments.length === 2) ||
      (page === 'models' && !!id && url.segments.length === 3))
  )
    return false;
  return (
    DEFERRED_ROOTS.has(section ?? '') ||
    (section === 'catalogue' &&
      (DEFERRED_CATALOGUE_PAGES.has(page ?? '') || (page === 'logos' && url.segments.length > 2)))
  );
}

/** Classify known deferred web routes; invalid or external URLs are never route matches. */
export function isDeferredWebPath(value: string | null | undefined): boolean {
  const url = localReleaseUrl(value);
  return url !== null && deferred(url);
}

/** Return a logical, local route in this release, preserving its query and fragment. */
export function safeReleaseReturnUrl(value: string | null | undefined, fallback = '/'): string {
  const url = localReleaseUrl(value);
  if (url && !deferred(url)) return url.value;
  const alternative = localReleaseUrl(fallback);
  return alternative && !deferred(alternative) ? alternative.value : '/';
}
