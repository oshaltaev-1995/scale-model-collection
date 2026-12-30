import { communityActionMessages } from './community-wording';
import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable, LOCALE_ID } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { postingRestrictionDeadline } from './community-abuse.service';
import { EMPTY_JSON_REQUEST_OPTIONS } from './json-request-options';

export interface CommentAuthor {
  handle: string;
  display_name: string;
}

export interface CommentMention {
  handle: string;
}

export interface PublicItemComment {
  can_report?: boolean;
  kind: 'comment';
  id: string;
  author: CommentAuthor;
  body: string;
  created_at: string;
  edited_at: string | null;
  mentions: CommentMention[];
}

export interface PublicItemRootComment extends PublicItemComment {
  replies: PublicItemComment[];
  reply_count: number;
  has_more_replies: boolean;
}

export interface PublicItemUnavailableRoot {
  kind: 'unavailable';
  id: string;
  replies: PublicItemComment[];
  reply_count: number;
  has_more_replies: boolean;
}

export type PublicItemThread = PublicItemRootComment | PublicItemUnavailableRoot;

export interface CommentPage {
  comments: PublicItemThread[];
  page: number;
  page_size: number;
  total: number;
  comment_count: number;
}

export interface ReplyPage {
  replies: PublicItemComment[];
  page: number;
  page_size: number;
  total: number;
}

@Injectable({ providedIn: 'root' })
export class DiscussionService {
  private readonly locale = inject(LOCALE_ID);
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  list(handle: string, itemId: string, page = 1): Observable<CommentPage> {
    return this.http.get<CommentPage>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/items/${encodeURIComponent(itemId)}/comments`,
      { params: new HttpParams().set('page', page).set('page_size', 20) },
    );
  }

  create(handle: string, itemId: string, body: string): Observable<PublicItemComment> {
    return this.http.post<PublicItemComment>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/items/${encodeURIComponent(itemId)}/comments`,
      { body },
    );
  }

  listReplies(rootId: string, page = 1): Observable<ReplyPage> {
    return this.http.get<ReplyPage>(
      `${this.apiBase}/comments/${encodeURIComponent(rootId)}/replies`,
      { params: new HttpParams().set('page', page).set('page_size', 20) },
    );
  }

  reply(rootId: string, body: string): Observable<PublicItemComment> {
    return this.http.post<PublicItemComment>(
      `${this.apiBase}/comments/${encodeURIComponent(rootId)}/replies`,
      { body },
    );
  }

  edit(commentId: string, body: string): Observable<PublicItemComment> {
    return this.http.patch<PublicItemComment>(
      `${this.apiBase}/comments/${encodeURIComponent(commentId)}`,
      { body },
    );
  }

  remove(commentId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/comments/${encodeURIComponent(commentId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'COMMENT_UNAVAILABLE';
    const messages: Record<string, string> = {
      ...communityActionMessages,
      COMMENT_BODY_INVALID: $localize`:@@commentBodyInvalid:Enter a comment of up to 2,000 characters.`,
      COMMENT_MENTION_LIMIT_EXCEEDED: $localize`:@@commentMentionLimitExceeded:Use no more than 10 distinct mentions in one comment.`,
      COMMENT_PUBLIC_PROFILE_REQUIRED: $localize`:@@commentProfileRequiredError:Create and activate a public profile to join the discussion.`,
      DISCUSSION_REPLY_TARGET_INVALID: $localize`:@@replyTargetInvalid:This comment can no longer receive replies.`,
      PUBLIC_RESOURCE_NOT_FOUND: $localize`:@@commentTargetUnavailable:The public item is no longer available.`,
      AUTH_SESSION_EXPIRED: $localize`:@@commentSessionExpired:Your session expired. Sign in and try again.`,
      AUTH_CSRF_INVALID: $localize`:@@errorCsrf:Your security token expired. Refresh and try again.`,
      COMMUNITY_WORDING_REJECTED: $localize`:@@communityWordingRejected:This wording could be read as a threat or harassment. Please rephrase it before publishing.`,
      COMMUNITY_POSTING_RESTRICTED: $localize`:@@communityPostingRestrictedError:Community posting is temporarily restricted for this account. You can still read, report, and delete your own comments.`,
      RATE_LIMITED: $localize`:@@communityRateLimited:Too many recent community actions. Wait a little and try again.`,
      COMMENT_UNAVAILABLE: $localize`:@@commentActionUnavailable:We could not complete the comment action. Try again.`,
    };
    const message = messages[code] ?? messages['COMMENT_UNAVAILABLE'];
    const deadline = postingRestrictionDeadline(error, this.locale);
    return deadline ? `${message} ${deadline}` : message;
  }
}
