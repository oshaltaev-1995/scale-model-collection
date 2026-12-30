import { communityActionMessages } from './community-wording';
import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable, LOCALE_ID } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { postingRestrictionDeadline } from './community-abuse.service';
import { EMPTY_JSON_REQUEST_OPTIONS } from './json-request-options';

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
  can_report?: boolean;
  reaction_count: number;
  comment_count: number;
  viewer_reacted: boolean;
  viewer_saved: boolean;
}

export interface CommunityPostPage {
  items: CommunityPost[];
  next_cursor: string | null;
}

export type CommunityFeedSource = 'for_you' | 'latest' | 'following';

export interface CommunityFeedPage extends CommunityPostPage {
  source: CommunityFeedSource;
  impression_tokens: Record<string, string>;
}

export type RecommendationPostPreferenceKind = 'hide' | 'not_interested';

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

export interface CommunityComment {
  id: string;
  post_id: string;
  parent_comment_id: string | null;
  author: CommunityPost['author'];
  state: 'available' | 'deleted' | 'moderation_removed';
  body: string | null;
  created_at: string;
  updated_at: string;
  edited_at: string | null;
  is_owner: boolean;
  can_report?: boolean;
}

export interface CommunityCommentPage {
  items: CommunityComment[];
  next_cursor: string | null;
}

export interface SavedCommunityPost {
  saved_id: string;
  saved_at: string;
  available: boolean;
  post: CommunityPost | null;
}

export interface SavedCommunityPostPage {
  items: SavedCommunityPost[];
  next_cursor: string | null;
}

export type CommunityReportReason =
  | 'spam'
  | 'harassment_or_abuse'
  | 'hate_or_discrimination'
  | 'privacy_or_personal_information'
  | 'other';

@Injectable({ providedIn: 'root' })
export class CommunityService {
  private readonly locale = inject(LOCALE_ID);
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
    return this.http.delete<void>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  react(postId: string): Observable<{ viewer_reacted: boolean; reaction_count: number }> {
    return this.http.put<{ viewer_reacted: boolean; reaction_count: number }>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/reaction`,
      {},
    );
  }

  unreact(postId: string): Observable<{ viewer_reacted: boolean; reaction_count: number }> {
    return this.http.delete<{ viewer_reacted: boolean; reaction_count: number }>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/reaction`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  save(postId: string): Observable<{ viewer_saved: boolean; saved_id: string | null }> {
    return this.http.put<{ viewer_saved: boolean; saved_id: string | null }>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/save`,
      {},
    );
  }

  unsave(postId: string): Observable<{ viewer_saved: boolean; saved_id: string | null }> {
    return this.http.delete<{ viewer_saved: boolean; saved_id: string | null }>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/save`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  listSaved(cursor?: string | null): Observable<SavedCommunityPostPage> {
    let params = new HttpParams().set('limit', 12);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<SavedCommunityPostPage>(`${this.apiBase}/community/saved`, { params });
  }

  removeSaved(savedId: string): Observable<{ viewer_saved: boolean; saved_id: string | null }> {
    return this.http.delete<{ viewer_saved: boolean; saved_id: string | null }>(
      `${this.apiBase}/community/saved/${encodeURIComponent(savedId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  listComments(postId: string, cursor?: string | null): Observable<CommunityCommentPage> {
    let params = new HttpParams().set('limit', 20);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<CommunityCommentPage>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/comments`,
      { params },
    );
  }

  createComment(
    postId: string,
    body: string,
    parentCommentId: string | null = null,
  ): Observable<CommunityComment> {
    return this.http.post<CommunityComment>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/comments`,
      { body, parent_comment_id: parentCommentId },
    );
  }

  updateComment(comment: CommunityComment, body: string): Observable<CommunityComment> {
    return this.http.patch<CommunityComment>(
      `${this.apiBase}/community/comments/${encodeURIComponent(comment.id)}`,
      { body, expected_updated_at: comment.updated_at },
    );
  }

  removeComment(commentId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/community/comments/${encodeURIComponent(commentId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  reportPost(
    postId: string,
    reason: CommunityReportReason,
    details: string | null,
  ): Observable<{ report_id: string; created: boolean }> {
    return this.http.post<{ report_id: string; created: boolean }>(
      `${this.apiBase}/community/posts/${encodeURIComponent(postId)}/reports`,
      { reason, details },
    );
  }

  reportComment(
    commentId: string,
    reason: CommunityReportReason,
    details: string | null,
  ): Observable<{ report_id: string; created: boolean }> {
    return this.http.post<{ report_id: string; created: boolean }>(
      `${this.apiBase}/community/comments/${encodeURIComponent(commentId)}/reports`,
      { reason, details },
    );
  }

  listAuthor(handle: string, cursor?: string | null): Observable<CommunityPostPage> {
    let params = new HttpParams().set('limit', 12);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<CommunityPostPage>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/posts`,
      { params },
    );
  }

  listFeed(source: CommunityFeedSource, cursor?: string | null): Observable<CommunityFeedPage> {
    let params = new HttpParams().set('limit', 12);
    if (cursor) params = params.set('cursor', cursor);
    const endpoint = source === 'for_you' ? 'for-you' : source;
    return this.http.get<CommunityFeedPage>(`${this.apiBase}/community/feed/${endpoint}`, {
      params,
    });
  }

  acknowledgeImpressions(tokens: string[]): Observable<{ accepted: number }> {
    return this.http.post<{ accepted: number }>(`${this.apiBase}/community/feed/impressions`, {
      tokens,
    });
  }

  setPostRecommendationPreference(
    postId: string,
    kind: RecommendationPostPreferenceKind,
  ): Observable<{ id: string; kind: RecommendationPostPreferenceKind }> {
    return this.http.put<{ id: string; kind: RecommendationPostPreferenceKind }>(
      `${this.apiBase}/community/feed/preferences/posts/${encodeURIComponent(postId)}`,
      { kind },
    );
  }

  clearPostRecommendationPreference(postId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/community/feed/preferences/posts/${encodeURIComponent(postId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  suppressRecommendationAuthor(handle: string): Observable<{ id: string; kind: 'suppress' }> {
    return this.http.put<{ id: string; kind: 'suppress' }>(
      `${this.apiBase}/community/feed/preferences/authors/${encodeURIComponent(handle)}`,
      {},
    );
  }

  clearRecommendationAuthor(handle: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/community/feed/preferences/authors/${encodeURIComponent(handle)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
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
      ...communityActionMessages,
      PUBLIC_PROFILE_REQUIRED: $localize`:@@communityProfileRequired:Create and activate your public profile before sharing with the community.`,
      COMMUNITY_WORDING_REJECTED: $localize`:@@communityWordingRejected:This wording could be read as a threat or harassment. Please rephrase it before publishing.`,
      COMMUNITY_POSTING_RESTRICTED: $localize`:@@communityPostPostingRestricted:Community posting is temporarily unavailable for this account.`,
      COMMUNITY_RATE_LIMITED: $localize`:@@communityPostRateLimited:You are sharing too quickly. Wait a moment and try again.`,
      COMMUNITY_LINK_UNAVAILABLE: $localize`:@@communityLinkUnavailable:The linked collectible is no longer available to publish.`,
      COMMUNITY_POST_STALE: $localize`:@@communityPostStale:This post changed in another session. Reload it and try again.`,
      COMMUNITY_COMMENT_STALE: $localize`:@@communityCommentStale:This comment changed in another session. Reload and try again.`,
      COMMUNITY_COMMENT_DUPLICATE: $localize`:@@communityCommentDuplicate:That comment was already added.`,
      COMMUNITY_CONTENT_REJECTED: $localize`:@@communityContentRejected:This content could not be published. Review it and try again.`,
      COMMUNITY_REPLY_INVALID: $localize`:@@communityReplyInvalid:Replies can be added one level deep.`,
      COMMUNITY_REPORT_FORBIDDEN: $localize`:@@communityReportForbidden:You cannot report your own content.`,
      COMMUNITY_REPORT_TARGET_UNAVAILABLE: $localize`:@@communityReportUnavailable:This content is no longer available to report.`,
      POST_MEDIA_LIMIT_REACHED: $localize`:@@communityImageLimit:You can attach up to four images to a post.`,
      MEDIA_FILE_TOO_LARGE: $localize`:@@communityImageTooLarge:One of the selected images is too large.`,
      COMMUNITY_POST_NOT_FOUND: $localize`:@@communityPostUnavailable:This post is unavailable.`,
      REQUEST_INVALID: $localize`:@@communityInvalid:Check the post and try again.`,
      COMMUNITY_UNAVAILABLE: $localize`:@@communityUnavailable:Community could not be loaded. Try again.`,
    };
    const deadline = postingRestrictionDeadline(error, this.locale);
    return deadline ?? messages[code] ?? messages['COMMUNITY_UNAVAILABLE'];
  }
}
