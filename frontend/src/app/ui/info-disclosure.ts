import { CommonModule } from '@angular/common';
import {
  Component,
  ElementRef,
  HostListener,
  Input,
  ViewChild,
  inject,
  signal,
} from '@angular/core';

let disclosureId = 0;

@Component({
  imports: [CommonModule],
  selector: 'app-info-disclosure',
  styleUrl: './info-disclosure.scss',
  template: `
    <button
      #trigger
      type="button"
      class="info-trigger"
      [attr.aria-label]="accessibleLabel"
      [attr.aria-expanded]="open()"
      [attr.aria-controls]="panelId"
      (click)="toggle($event)"
    >
      <span class="visually-hidden" i18n="@@moreInformation">More information</span>
      <span aria-hidden="true">i</span>
    </button>
    @if (open()) {
      <div #panel class="info-popover" [id]="panelId" role="note">
        <ng-content />
      </div>
    }
  `,
})
export class InfoDisclosure {
  private readonly host = inject(ElementRef<HTMLElement>);
  @ViewChild('trigger', { read: ElementRef }) private trigger?: ElementRef<HTMLButtonElement>;
  @ViewChild('panel', { read: ElementRef }) private panel?: ElementRef<HTMLElement>;
  @Input({ required: true }) label = '';

  protected readonly open = signal(false);
  protected readonly panelId = `info-disclosure-${++disclosureId}`;

  protected get accessibleLabel(): string {
    return this.label || this.host.nativeElement.getAttribute('label') || '';
  }

  protected toggle(event: MouseEvent): void {
    event.stopPropagation();
    if (this.open()) {
      this.close(false);
      return;
    }
    this.open.set(true);
    // Angular materializes the conditional panel after the click change-detection pass.
    // Positioning in the next frame avoids measuring an absent/zero-sized panel at (0, 0).
    requestAnimationFrame(() => this.positionPanel());
  }

  @HostListener('document:click', ['$event'])
  protected closeOnOutsideClick(event: MouseEvent): void {
    if (this.open() && !this.host.nativeElement.contains(event.target as Node)) this.close(false);
  }

  @HostListener('document:keydown.escape', ['$event'])
  protected closeOnEscape(event: Event): void {
    if (!this.open()) return;
    event.preventDefault();
    this.close(true);
  }

  @HostListener('window:resize')
  @HostListener('window:scroll')
  protected repositionForViewportChange(): void {
    if (this.open()) requestAnimationFrame(() => this.positionPanel());
  }

  private close(returnFocus: boolean): void {
    this.open.set(false);
    if (returnFocus) queueMicrotask(() => this.trigger?.nativeElement.focus());
  }

  private positionPanel(): void {
    const trigger = this.trigger?.nativeElement;
    const panel = this.panel?.nativeElement;
    if (!trigger || !panel) return;

    const gutter = 16;
    const gap = 8;
    const triggerBox = trigger.getBoundingClientRect();
    const panelBox = panel.getBoundingClientRect();
    const viewportWidth = window.visualViewport?.width ?? window.innerWidth;
    const viewportHeight = window.visualViewport?.height ?? window.innerHeight;
    const idealLeft = triggerBox.left + triggerBox.width / 2 - panelBox.width / 2;
    const left = Math.min(Math.max(gutter, idealLeft), viewportWidth - panelBox.width - gutter);
    const below = triggerBox.bottom + gap;
    const top =
      below + panelBox.height <= viewportHeight - gutter
        ? below
        : Math.max(gutter, triggerBox.top - panelBox.height - gap);

    panel.style.left = `${Math.max(gutter, left)}px`;
    panel.style.top = `${top}px`;
  }
}
