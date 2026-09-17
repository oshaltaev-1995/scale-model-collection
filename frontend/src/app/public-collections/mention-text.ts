import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { CommentMention } from '../core/discussion.service';

export interface MentionTextSegment {
  text: string;
  handle: string | null;
}

const mentionPattern =
  /(^|[^\p{L}\p{N}_@-])@([A-Za-z0-9][A-Za-z0-9-]{1,30}[A-Za-z0-9])(?![\p{L}\p{N}_-])/gu;

export function mentionTextSegments(
  body: string,
  mentions: readonly CommentMention[],
): MentionTextSegment[] {
  const active = new Set(mentions.map((mention) => mention.handle.toLowerCase()));
  const segments: MentionTextSegment[] = [];
  let position = 0;
  for (const match of body.matchAll(mentionPattern)) {
    const whole = match[0];
    const prefix = match[1];
    const typedHandle = match[2];
    const mentionStart = (match.index ?? 0) + prefix.length;
    if (mentionStart > position)
      segments.push({ text: body.slice(position, mentionStart), handle: null });
    const canonical = typedHandle.toLowerCase();
    const valid = !canonical.includes('--') && active.has(canonical);
    segments.push({ text: `@${typedHandle}`, handle: valid ? canonical : null });
    position = (match.index ?? 0) + whole.length;
  }
  if (position < body.length) segments.push({ text: body.slice(position), handle: null });
  return segments.length > 0 ? segments : [{ text: body, handle: null }];
}

@Component({
  imports: [RouterLink],
  selector: 'app-mention-text',
  styles: `
    :host {
      display: block;
      overflow-wrap: anywhere;
      white-space: pre-wrap;
    }
  `,
  template: `
    @for (segment of segments(); track $index) {
      @if (segment.handle) {
        <a [routerLink]="['/u', segment.handle]">{{ segment.text }}</a>
      } @else {
        {{ segment.text }}
      }
    }
  `,
})
export class MentionText {
  readonly body = input.required<string>();
  readonly mentions = input<readonly CommentMention[] | undefined>([]);
  protected readonly segments = computed(() =>
    mentionTextSegments(this.body(), this.mentions() ?? []),
  );
}
