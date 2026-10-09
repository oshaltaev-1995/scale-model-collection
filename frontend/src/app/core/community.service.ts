import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type PostAudience = 'public' | 'followers';
export type CommunityLinkKind = 'catalogue_item' | 'collection_item' | 'collection';

export interface PostImage {
  url: string;
  url_expires_at: string;
  media_type: string;
  width: number;
  height: number;
  alt_text: string;
}

export interface CommunityLinkedObject {
  kind: CommunityLinkKind;
  role: 'subject' | 'reference';
  state: 'available' | 'unavailable';
  title: string | null;
  subtitle: string | null;
  route: string | null;
  image: PostImage | null;
}

export interface CommunityPostMedia {
  id: string;
  state: 'processing' | 'ready' | 'failed';
  sort_order: number;
  image: PostImage | null;
}

export interface CommunityPost {
  id: string;
  author: {
    state: 'active' | 'erased';
    handle: string | null;
    display_name: string | null;
  };
  body: string;
  audience: PostAudience;
  created_at: string;
  updated_at: string;
  edited_at: string | null;
  linked_objects: CommunityLinkedObject[];
  media: CommunityPostMedia[];
  is_owner: boolean;
}

export interface CommunityPostPage {
  items: CommunityPost[];
  next_cursor: string | null;
}

export interface CommunityPostLinkInput {
  kind: CommunityLinkKind;
  target_id: string;
  role: 'subject' | 'reference';
}

export interface PostMediaUploadIntent {
  media_id: string;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  };
}

@Injectable({ providedIn: 'root' })
export class CommunityService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  create(input: {
    body: string;
    audience: PostAudience;
    links: CommunityPostLinkInput[];
  }): Observable<CommunityPost> {
    return this.http.post<CommunityPost>(`${this.apiBase}/community/posts`, input);
  }

  get(postId: string): Observable<CommunityPost> {
    return this.http.get<CommunityPost>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}`,
    );
  }

  update(
    postId: string,
    input: {
      expected_updated_at: string;
      body?: string;
      audience?: PostAudience;
      links?: CommunityPostLinkInput[];
    },
  ): Observable<CommunityPost> {
    return this.http.patch<CommunityPost>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}`,
      input,
    );
  }

  remove(postId: string): Observable<void> {
    return this.http.delete<void>(`${this.apiBase}/community/posts/${encodeURIComponent(postId)}`);
  }

  listAuthor(handle: string, cursor?: string | null): Observable<CommunityPostPage> {
    let params = new HttpParams().set('limit', 12);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<CommunityPostPage>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/posts`,
      { params },
    );
  }

  createMediaIntent(
    postId: string,
    filename: string,
    mediaType: string,
  ): Observable<PostMediaUploadIntent> {
    return this.http.post<PostMediaUploadIntent>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/media/upload-intent`,
      { filename, media_type: mediaType },
    );
  }

  finalizeMedia(mediaId: string): Observable<CommunityPostMedia> {
    return this.http.post<CommunityPostMedia>(
      `${this.apiBase}/community/posts/media/${encodeURIComponent(mediaId)}/finalize`,
      {},
    );
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'COMMUNITY_UNAVAILABLE';
    const messages: Record<string, string> = {
      PUBLIC_PROFILE_REQUIRED: $localize`:@@communityProfileRequired:Create and activate your public profile before sharing with the community.`,
      COMMUNITY_POSTING_RESTRICTED: $localize`:@@communityPostPostingRestricted:Community posting is temporarily unavailable for this account.`,
      COMMUNITY_RATE_LIMITED: $localize`:@@communityPostRateLimited:You are sharing too quickly. Wait a moment and try again.`,
      COMMUNITY_LINK_UNAVAILABLE: $localize`:@@communityLinkUnavailable:The linked collectible is no longer available to publish.`,
      COMMUNITY_POST_STALE: $localize`:@@communityPostStale:This post changed in another session. Reload it and try again.`,
      POST_MEDIA_LIMIT_REACHED: $localize`:@@communityImageLimit:You can attach up to four images to a post.`,
      MEDIA_FILE_TOO_LARGE: $localize`:@@communityImageTooLarge:One of the selected images is too large.`,
      COMMUNITY_POST_NOT_FOUND: $localize`:@@communityPostUnavailable:This post is unavailable.`,
      REQUEST_INVALID: $localize`:@@communityInvalid:Check the post and try again.`,
      COMMUNITY_UNAVAILABLE: $localize`:@@communityUnavailable:Community could not be loaded. Try again.`,
    };
    return messages[code] ?? messages['COMMUNITY_UNAVAILABLE'];
  }
}
