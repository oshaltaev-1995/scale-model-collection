import { communityActionMessages } from './community-wording';
import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { CataloguePrimaryImage } from './catalogue.service';
import type { PublicCollectionItem } from './public-collection.service';

export interface PublicProfileLink {
  label: string;
  url: string;
}

export interface PublicProfile {
  can_report?: boolean;
  handle: string;
  display_name: string;
  bio: string | null;
  location: string | null;
  interests: string[];
  links: PublicProfileLink[];
  joined_at: string;
}

export interface OwnerPublicProfile extends PublicProfile {
  status: 'active' | 'inactive';
  directory_discoverable: boolean;
  incoming_message_policy: IncomingMessagePolicy;
  updated_at: string;
  publication_consent_version: string | null;
  publication_consent_fields: string[];
}

export type IncomingMessagePolicy = 'people_i_follow' | 'any_active_profile' | 'nobody';

export interface PublicationConsentInput {
  version: '2026-10-17';
  confirmed: true;
  fields: ('handle' | 'display_name' | 'bio' | 'location' | 'interests' | 'links')[];
}

export interface PublicProfileCollectionSummary {
  slug: string;
  name: string;
  description: string | null;
  public_item_count: number;
  hero_image: CataloguePrimaryImage | null;
}

export interface PublicProfileItemSummary extends PublicCollectionItem {
  collection: { slug: string; name: string } | null;
}

export interface PublicProfileContent {
  collections: PublicProfileCollectionSummary[];
  collections_page: number;
  collections_page_size: number;
  collections_total: number;
  items: PublicProfileItemSummary[];
  items_page: number;
  items_page_size: number;
  items_total: number;
}

export interface CreatePublicProfileInput {
  handle: string;
  display_name: string;
  bio: string | null;
  location: string | null;
  interests: string[];
  links: PublicProfileLink[];
  publication_consent: PublicationConsentInput;
}

export interface UpdatePublicProfileInput {
  expected_updated_at: string;
  display_name?: string;
  bio?: string | null;
  location?: string | null;
  interests?: string[];
  links?: PublicProfileLink[];
  active?: boolean;
  directory_discoverable?: boolean;
  incoming_message_policy?: IncomingMessagePolicy;
  publication_consent?: PublicationConsentInput;
}

@Injectable({ providedIn: 'root' })
export class PublicProfileService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  getOwn(): Observable<OwnerPublicProfile> {
    return this.http.get<OwnerPublicProfile>(`${this.apiBase}/public-profile`);
  }

  create(input: CreatePublicProfileInput): Observable<OwnerPublicProfile> {
    return this.http.post<OwnerPublicProfile>(`${this.apiBase}/public-profile`, input);
  }

  update(input: UpdatePublicProfileInput): Observable<OwnerPublicProfile> {
    return this.http.patch<OwnerPublicProfile>(`${this.apiBase}/public-profile`, input);
  }

  revokePublicationConsent(): Observable<OwnerPublicProfile> {
    return this.http.post<OwnerPublicProfile>(
      `${this.apiBase}/public-profile/publication-consent/revoke`,
      {},
    );
  }

  getPublic(handle: string): Observable<PublicProfile> {
    return this.http.get<PublicProfile>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}`,
    );
  }

  getPublicContent(
    handle: string,
    collectionsPage = 1,
    itemsPage = 1,
  ): Observable<PublicProfileContent> {
    return this.http.get<PublicProfileContent>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/content`,
      {
        params: new HttpParams()
          .set('collections_page', collectionsPage)
          .set('collections_page_size', 6)
          .set('items_page', itemsPage)
          .set('items_page_size', 12),
      },
    );
  }

  isNotFound(error: unknown): boolean {
    return error instanceof HttpErrorResponse && error.status === 404;
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'PUBLIC_PROFILE_UNAVAILABLE';
    const messages: Record<string, string> = {
      ...communityActionMessages,
      PUBLIC_PROFILE_HANDLE_INVALID: $localize`:@@publicProfileErrorHandleInvalid:Use 3–32 lowercase letters, numbers, or single hyphens for the public handle.`,
      PUBLIC_PROFILE_HANDLE_RESERVED: $localize`:@@publicProfileErrorHandleReserved:This public handle is reserved. Choose another one.`,
      PUBLIC_PROFILE_HANDLE_TAKEN: $localize`:@@publicProfileErrorHandleTaken:This public handle is already in use.`,
      PUBLIC_PROFILE_ALREADY_EXISTS: $localize`:@@publicProfileErrorAlreadyExists:Your account already has a public profile. Reload it to continue.`,
      PUBLIC_PROFILE_STALE: $localize`:@@publicProfileErrorStale:Your public profile changed in another session. Reload it and try again.`,
      PUBLIC_PROFILE_CONSENT_REQUIRED: $localize`:@@publicProfileErrorConsentRequired:Confirm the public profile fields before making them visible.`,
      PUBLIC_PROFILE_CONSENT_FIELDS_INVALID: $localize`:@@publicProfileErrorConsentFields:Select every populated field that will be public, and no empty optional field.`,
      PUBLIC_PROFILE_LINK_INVALID: $localize`:@@publicProfileErrorLinkInvalid:Use a safe public HTTP or HTTPS link.`,
      PUBLIC_PROFILE_LINKS_INVALID: $localize`:@@publicProfileErrorLinksInvalid:Check the public link labels and use safe HTTP or HTTPS URLs.`,
      PUBLIC_PROFILE_NOT_FOUND: $localize`:@@publicProfileErrorNotFound:This public profile is unavailable.`,
      REQUEST_INVALID: $localize`:@@publicProfileErrorInvalid:Check the public profile fields and try again.`,
      PUBLIC_PROFILE_UNAVAILABLE: $localize`:@@publicProfileErrorUnavailable:We could not complete the public profile action. Try again.`,
    };
    return messages[code] ?? messages['PUBLIC_PROFILE_UNAVAILABLE'];
  }
}
