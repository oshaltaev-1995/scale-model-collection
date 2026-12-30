import {
  AfterViewInit,
  Component,
  ElementRef,
  EventEmitter,
  HostListener,
  Input,
  OnDestroy,
  OnInit,
  OnChanges,
  Output,
  ViewChild,
} from '@angular/core';

import { DialogFocusDirective } from './dialog-focus.directive';

export interface PhotoViewerImage {
  id: string;
  src: string;
  alt: string;
  caption?: string;
}

@Component({
  selector: 'app-photo-viewer',
  imports: [DialogFocusDirective],
  templateUrl: './photo-viewer.html',
  styleUrl: './photo-viewer.scss',
})
export class PhotoViewer implements OnInit, OnChanges, AfterViewInit, OnDestroy {
  @Input({ required: true }) images: PhotoViewerImage[] = [];
  @Input() initialId = '';
  @Output() readonly closed = new EventEmitter<void>();
  @Output() readonly imageRefreshRequested = new EventEmitter<string>();
  @ViewChild('stage') private stage!: ElementRef<HTMLDialogElement>;
  @ViewChild('closeButton') private closeButton?: ElementRef<HTMLButtonElement>;
  @ViewChild('photoImage') private photoImage?: ElementRef<HTMLImageElement>;

  protected index = 0;
  protected imageFailed = false;
  protected imageLoading = true;
  private touchStartX: number | null = null;
  private previousFocus: HTMLElement | null = null;
  private previousOverflow = '';
  private renderedSource = '';
  private focusTimer?: ReturnType<typeof setTimeout>;

  ngOnChanges(): void {
    const source = this.current()?.src ?? '';
    if (source && source !== this.renderedSource) {
      this.renderedSource = source;
      this.imageFailed = false;
      this.imageLoading = true;
    }
  }

  ngOnInit(): void {
    const requestedIndex = this.images.findIndex((image) => image.id === this.initialId);
    this.index = requestedIndex >= 0 ? requestedIndex : 0;
    this.renderedSource = this.current()?.src ?? '';
    this.previousFocus =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    this.previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    this.focusTimer = setTimeout(() => {
      this.focusTimer = undefined;
      this.closeButton?.nativeElement.focus({ preventScroll: true });
    });
  }

  ngAfterViewInit(): void {
    // A native modal is above all sticky headers and the editor's scrolling column.
    this.stage.nativeElement.showModal?.();
  }

  ngOnDestroy(): void {
    this.stage.nativeElement.close?.();
    clearTimeout(this.focusTimer);
    document.body.style.overflow = this.previousOverflow;
    if (this.previousFocus?.isConnected) this.previousFocus.focus({ preventScroll: true });
  }

  protected current(): PhotoViewerImage | undefined {
    return this.images[this.index];
  }

  protected close(): void {
    this.closed.emit();
  }

  protected previous(): void {
    if (this.images.length < 2) return;
    this.index = (this.index - 1 + this.images.length) % this.images.length;
    this.prepareCurrentImage();
  }

  protected next(): void {
    if (this.images.length < 2) return;
    this.index = (this.index + 1) % this.images.length;
    this.prepareCurrentImage();
  }

  private prepareCurrentImage(): void {
    this.imageFailed = false;
    this.renderedSource = this.current()?.src ?? '';
    const image = this.photoImage?.nativeElement;
    this.imageLoading = !(
      image?.getAttribute('src') === this.renderedSource &&
      image.complete &&
      image.naturalWidth > 0
    );
  }

  protected imageError(): void {
    const image = this.current();
    if (!image) return;
    this.imageFailed = true;
    this.imageLoading = false;
    this.imageRefreshRequested.emit(image.id);
  }

  protected imageLoaded(): void {
    this.imageLoading = false;
  }

  protected touchStart(event: TouchEvent): void {
    this.touchStartX = event.changedTouches[0]?.clientX ?? null;
  }

  protected touchEnd(event: TouchEvent): void {
    const end = event.changedTouches[0]?.clientX;
    if (this.touchStartX === null || end === undefined) return;
    const delta = end - this.touchStartX;
    this.touchStartX = null;
    if (Math.abs(delta) < 48) return;
    if (delta > 0) this.previous();
    else this.next();
  }

  @HostListener('document:keydown', ['$event'])
  protected keyboard(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      event.preventDefault();
      this.close();
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      this.previous();
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      this.next();
    }
  }
}
