import { CommonModule } from '@angular/common';
import {
  Component,
  computed,
  ElementRef,
  HostListener,
  Input,
  OnDestroy,
  ViewChild,
  inject,
  signal,
} from '@angular/core';

let disclosureId = 0;
// Switching help topics should replace the previous popover, including on touch.
const openPanel = signal<string | null>(null);

@Component({
  imports: [CommonModule],
  selector: 'app-info-disclosure',
  styleUrl: './info-disclosure.scss',
  template: `
    <button
      #trigger
      type="button"
      class="info-trigger"
      [class.required-trigger]="variant === 'required'"
      [attr.aria-label]="accessibleLabel"
      [attr.aria-expanded]="open()"
      [attr.aria-controls]="panelId"
      (click)="toggle($event)"
    >
      <span class="visually-hidden" i18n="@@moreInformation">More information</span>
      @if (variant === 'required') {
        <span class="required-mark" aria-hidden="true">*</span>
      } @else {
        <span class="info-icon" aria-hidden="true">i</span>
      }
    </button>
    @if (open()) {
      <div #panel class="info-popover" [id]="panelId" role="note">
        @if (variant === 'required') {
          <strong class="required-title" i18n="@@requiredFieldTitle">Required field</strong>
        }
        <ng-content />
      </div>
    }
  `,
})
export class InfoDisclosure implements OnDestroy {
  private hoverTimer?: ReturnType<typeof setTimeout>;
  private openedOnHover = false;
  private readonly host = inject(ElementRef<HTMLElement>);
  @ViewChild('trigger', { read: ElementRef }) private trigger?: ElementRef<HTMLButtonElement>;
  @ViewChild('panel', { read: ElementRef }) private panel?: ElementRef<HTMLElement>;
  @Input({ required: true }) label = '';
  @Input() preferAbove = false;
  @Input() labelRow?: HTMLElement;
  @Input() variant: 'info' | 'required' = 'info';

  protected readonly requiredHelp = $localize`:@@requiredFieldHelp:Required field. More information`;

  protected readonly open = computed(() => openPanel() === this.panelId);
  protected readonly panelId = `info-disclosure-${++disclosureId}`;

  protected get accessibleLabel(): string {
    const label = this.label || this.host.nativeElement.getAttribute('label') || '';
    return this.variant === 'required' ? label + '. ' + this.requiredHelp : label;
  }

  ngOnDestroy(): void {
    this.close(false);
  }

  @HostListener('pointerenter', ['$event'])
  protected onPointerEnter(event: PointerEvent): void {
    if (event.pointerType !== 'mouse' || event.buttons) return;
    clearTimeout(this.hoverTimer);
    if (!this.open()) this.hoverTimer = setTimeout(() => this.show(true), 120);
  }

  @HostListener('pointerleave', ['$event'])
  protected onPointerLeave(event: PointerEvent): void {
    if (event.pointerType !== 'mouse') return;
    clearTimeout(this.hoverTimer);
    // Allow the pointer to cross the gap between the trigger and the popover.
    if (this.open() && this.openedOnHover) {
      this.hoverTimer = setTimeout(() => this.close(false), 200);
    }
  }

  protected toggle(event: MouseEvent): void {
    event.stopPropagation();
    // A click after hovering keeps the note open until it is dismissed.
    if (this.open() && !this.openedOnHover) this.close(false);
    else this.show(false);
  }

  private show(onHover: boolean): void {
    clearTimeout(this.hoverTimer);
    this.openedOnHover = onHover;
    openPanel.set(this.panelId);
    // Angular materializes the conditional panel after the click change-detection pass.
    // Positioning in the next frame avoids measuring an absent/zero-sized panel at (0, 0).
    requestAnimationFrame(() => this.positionPanel());
  }

  @HostListener('focusout', ['$event'])
  protected closeRequiredHelpOnBlur(event: FocusEvent): void {
    if (
      this.variant === 'required' &&
      this.open() &&
      event.relatedTarget instanceof Node &&
      !this.host.nativeElement.contains(event.relatedTarget)
    ) {
      this.close(false);
    }
  }

  @HostListener('document:click', ['$event'])
  protected closeOnOutsideClick(event: MouseEvent): void {
    if (!this.host.nativeElement.contains(event.target as Node)) this.close(false);
  }

  @HostListener('document:keydown.escape', ['$event'])
  protected closeOnEscape(event: Event): void {
    clearTimeout(this.hoverTimer);
    if (!this.open()) return;
    event.preventDefault();
    this.close(!this.openedOnHover);
  }

  @HostListener('window:resize')
  @HostListener('window:scroll')
  protected repositionForViewportChange(): void {
    if (this.open()) requestAnimationFrame(() => this.positionPanel());
  }

  private close(returnFocus: boolean): void {
    clearTimeout(this.hoverTimer);
    if (!this.open()) return;
    openPanel.set(null);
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
    // Keep the first line of a wrapped field label visible above its asterisk.
    const rowTop = this.labelRow?.getBoundingClientRect().top ?? triggerBox.top;
    const above = Math.min(rowTop, triggerBox.top) - panelBox.height - gap;
    // Keep an input below the trigger visible when there is room above it.
    const useAbove =
      (this.preferAbove && above >= gutter) || below + panelBox.height > viewportHeight - gutter;
    const top = useAbove ? Math.max(gutter, above) : below;

    panel.style.left = `${Math.max(gutter, left)}px`;
    panel.style.top = `${top}px`;
  }
}
