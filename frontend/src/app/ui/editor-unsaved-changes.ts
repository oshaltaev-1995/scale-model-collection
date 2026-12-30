import { Component, input, signal } from '@angular/core';
import { CanDeactivateFn, DefaultUrlSerializer, UrlTree } from '@angular/router';

import { DialogFocusDirective } from './dialog-focus.directive';

/** A leave decision never changes a draft; navigation owns its eventual disposal. */
export class EditorLeaveState {
  readonly open = signal(false);
  private pending: Promise<boolean> | null = null;
  private resolve: ((leave: boolean) => void) | null = null;

  request(dirty: boolean): boolean | Promise<boolean> {
    if (this.pending) return this.pending;
    if (!dirty) return true;
    this.pending = new Promise((resolve) => (this.resolve = resolve));
    this.open.set(true);
    return this.pending;
  }

  stay(): void {
    this.finish(false);
  }

  leave(): void {
    this.finish(true);
  }

  destroy(): void {
    this.finish(false);
  }

  private finish(leave: boolean): void {
    const resolve = this.resolve;
    this.resolve = null;
    this.pending = null;
    this.open.set(false);
    resolve?.(leave);
  }
}

export interface CatalogueEditorWithPendingChanges {
  canDeactivate(nextUrl?: string): boolean | Promise<boolean>;
}

export const catalogueEditorPendingChangesGuard: CanDeactivateFn<
  CatalogueEditorWithPendingChanges
> = (component, _route, _state, nextState) => component.canDeactivate(nextState?.url);

/** Only local Catalogue lists, Management or the Catalogue archive can be return targets. */
export function safeCatalogueEditorReturn(value: string | null): string {
  if (value === '/admin') return value;
  if (
    !value?.startsWith('/') ||
    value.startsWith('//') ||
    value.includes('\\') ||
    [...value].some((char) => char.charCodeAt(0) <= 32 || char.charCodeAt(0) === 127)
  )
    return '/catalogue';
  try {
    const url = new URL(value, 'https://catalogue-editor.invalid');
    if (
      url.origin !== 'https://catalogue-editor.invalid' ||
      !(
        url.pathname === '/catalogue' ||
        url.pathname.startsWith('/catalogue/') ||
        url.pathname === '/admin/catalogue-archive'
      )
    )
      return '/catalogue';
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return '/catalogue';
  }
}

/** Parse the query as a query, rather than a RouterLink path command. */
export function catalogueEditorReturnTree(value: string): UrlTree {
  return new DefaultUrlSerializer().parse(safeCatalogueEditorReturn(value));
}

export function catalogueEditorDestination(value?: string): URL | null {
  if (!value?.startsWith('/') || value.startsWith('//') || /[\\\r\n]/u.test(value)) return null;
  try {
    const url = new URL(value, 'https://catalogue-editor.invalid');
    if (url.origin !== 'https://catalogue-editor.invalid') return null;
    url.pathname = url.pathname.replace(/^\/(?:ru|en)(?=\/)/u, '');
    return url;
  } catch {
    return null;
  }
}

@Component({
  selector: 'app-editor-unsaved-changes',
  imports: [DialogFocusDirective],
  styleUrl: './editor-unsaved-changes.scss',
  template: `
    @if (state().open()) {
      <div class="editor-leave-backdrop" (mousedown)="state().stay()">
        <section
          appDialogFocus
          class="editor-leave-dialog"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="catalogue-editor-leave-title"
          aria-describedby="catalogue-editor-leave-description"
          (mousedown)="$event.stopPropagation()"
          (keydown.escape)="state().stay(); $event.stopPropagation()"
        >
          <h2 id="catalogue-editor-leave-title" i18n="@@unsavedChanges">Unsaved changes</h2>
          <p id="catalogue-editor-leave-description" i18n="@@catalogueEditorLeaveDescription">
            If you leave this page, your unsaved changes will be lost.
          </p>
          @if (busy()) {
            <p role="status" i18n="@@catalogueEditorWaitToLeave">
              Wait for the current action to finish before leaving.
            </p>
          }
          <div class="editor-leave-actions">
            <button
              data-dialog-initial-focus
              class="primary"
              type="button"
              (click)="state().stay()"
              i18n="@@catalogueEditorStay"
            >
              Stay
            </button>
            <button
              class="danger-outline"
              type="button"
              [disabled]="busy()"
              (click)="leave()"
              i18n="@@leaveWithoutSaving"
            >
              Leave without saving
            </button>
          </div>
        </section>
      </div>
    }
  `,
})
export class EditorUnsavedChangesDialog {
  readonly state = input.required<EditorLeaveState>();
  readonly busy = input(false);

  protected leave(): void {
    if (!this.busy()) this.state().leave();
  }
}
