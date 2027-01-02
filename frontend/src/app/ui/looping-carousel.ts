import {
  afterNextRender,
  AfterRenderRef,
  computed,
  Directive,
  effect,
  ElementRef,
  inject,
  Injector,
  input,
  OnDestroy,
  signal,
  untracked,
} from '@angular/core';

interface CarouselGeometry {
  pitch: number;
  visible: number;
  maximum: number;
}

/** Rotate keyed Angular views outside the viewport; never duplicate interactive cards. */
@Directive({ selector: '[appLoopingCarousel]', exportAs: 'loopingCarousel' })
export class LoopingCarousel<T> implements OnDestroy {
  readonly source = input.required<readonly T[]>({ alias: 'appLoopingCarousel' });
  private readonly offset = signal(0);
  readonly items = computed(() => {
    const source = this.source();
    const offset = this.modulo(this.offset(), source.length);
    return offset ? [...source.slice(offset), ...source.slice(0, offset)] : source;
  });

  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly injector = inject(Injector);
  private readonly originalSnap = this.host.style.scrollSnapType;
  private readonly originalBehavior = this.host.style.scrollBehavior;
  private readonly originalAnchor = this.host.style.overflowAnchor;
  private readonly renders = new Set<AfterRenderRef>();
  private readonly steps: (-1 | 1)[] = [];
  private observer?: ResizeObserver;
  private timer?: ReturnType<typeof setTimeout>;
  private geometry?: CarouselGeometry;
  private stackSize = 0;
  private count = -1;
  private anchor = 0;
  private ready = false;
  private rebasing = false;
  private moving = false;
  private destination?: number;
  private touching = false;
  private resizePending = false;
  private destroyed = false;

  constructor() {
    this.host.style.overflowAnchor = 'none';
    this.host.addEventListener('scroll', this.onScroll, { passive: true });
    this.host.addEventListener('scrollend', this.onScrollEnd);
    this.host.addEventListener('pointerdown', this.onPointerDown, { passive: true });
    window.addEventListener('pointerup', this.onPointerUp, { passive: true });
    window.addEventListener('pointercancel', this.onPointerUp, { passive: true });
    if (typeof ResizeObserver !== 'undefined') {
      this.observer = new ResizeObserver(() => this.resize());
      this.observer.observe(this.host);
    } else {
      window.addEventListener('resize', this.onResize);
    }
    effect(() => {
      const count = this.source().length;
      untracked(() => {
        if (count !== this.count) {
          this.cancelWork();
          this.count = count;
          this.offset.set(0);
          this.geometry = undefined;
          this.anchor = 0;
          this.ready = false;
        }
        // Logo/grant renewal can replace same-length records without resetting the viewport.
        this.afterRender(() => this.resize());
      });
    });
  }

  move(direction: -1 | 1): void {
    if (this.destroyed) return;
    if (this.stackSize) {
      if (this.count > this.stackSize)
        this.offset.update((offset) =>
          this.modulo(offset + direction * this.stackSize, this.count),
        );
      return;
    }
    this.steps.push(direction);
    this.advance();
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    this.cancelWork();
    this.observer?.disconnect();
    this.host.removeEventListener('scroll', this.onScroll);
    this.host.removeEventListener('scrollend', this.onScrollEnd);
    this.host.removeEventListener('pointerdown', this.onPointerDown);
    window.removeEventListener('pointerup', this.onPointerUp);
    window.removeEventListener('pointercancel', this.onPointerUp);
    window.removeEventListener('resize', this.onResize);
    this.host.style.overflowAnchor = this.originalAnchor;
  }

  private measure(): CarouselGeometry | undefined {
    const children = [...this.host.children] as HTMLElement[];
    if (!children.length || this.host.clientWidth <= 0) return undefined;
    const first = children[0].getBoundingClientRect();
    const gap = Number.parseFloat(getComputedStyle(this.host).columnGap) || 0;
    const pitch = children[1]
      ? children[1].getBoundingClientRect().left - first.left
      : first.width + gap;
    if (pitch <= 0) return undefined;
    return {
      pitch,
      visible: Math.max(1, Math.floor((this.host.clientWidth + gap + 1) / pitch)),
      maximum: Math.max(0, this.host.scrollWidth - this.host.clientWidth),
    };
  }

  private resize(): void {
    if (this.destroyed) return;
    if (this.rebasing || this.touching) {
      this.resizePending = true;
      return;
    }
    this.resizePending = false;
    const stackSize = Number(getComputedStyle(this.host).getPropertyValue('--carousel-stack-size'));
    if (stackSize !== this.stackSize) {
      this.cancelWork();
      // The desktop track keeps cards before the viewport to allow continuous scrolling.
      // Keep the first visible card at the top when switching to the phone grid.
      if (stackSize) {
        this.offset.update((offset) =>
          this.count <= stackSize ? 0 : this.modulo(offset + Math.round(this.anchor), this.count),
        );
      }
      this.stackSize = stackSize;
      this.geometry = undefined;
      this.ready = false;
      this.anchor = 0;
      this.host.scrollLeft = 0;
    }
    if (this.stackSize) return;
    const geometry = this.measure();
    if (!geometry) return;
    const previous = this.geometry;
    this.geometry = geometry;
    if (
      geometry.maximum <= 1 ||
      geometry.maximum + 1 < geometry.pitch ||
      this.count <= geometry.visible
    ) {
      this.steps.length = 0;
      this.moving = false;
      this.destination = undefined;
      this.ready = true;
      this.reorder(-this.offset(), 0);
      return;
    }
    if (!this.ready) {
      this.ready = true;
      const middle = Math.floor((this.count - geometry.visible) / 2);
      this.reorder(-middle, middle * geometry.pitch, () => this.advance());
    } else if (previous && Math.abs(previous.pitch - geometry.pitch) > 0.01) {
      this.moving = false;
      clearTimeout(this.timer);
      const first = Math.floor(this.anchor);
      const middle = Math.floor((this.count - geometry.visible) / 2);
      this.reorder(first - middle, (middle + this.anchor - first) * geometry.pitch, () =>
        this.advance(),
      );
    } else {
      this.advance();
    }
  }

  private advance(): void {
    if (this.destroyed || this.moving || this.rebasing || this.touching || !this.steps.length)
      return;
    if (!this.ready || !this.geometry) {
      this.resize();
      return;
    }
    const geometry = this.geometry;
    if (
      geometry.maximum <= 1 ||
      geometry.maximum + 1 < geometry.pitch ||
      this.count <= geometry.visible
    ) {
      this.steps.length = 0;
      return;
    }
    const direction = this.steps[0];
    const left = this.host.scrollLeft + direction * geometry.pitch;
    if (left < -1 || left > geometry.maximum + 1) {
      const first = this.firstVisible(geometry.pitch);
      const middle = Math.floor((this.count - geometry.visible) / 2);
      const target =
        direction < 0 ? Math.max(1, middle) : Math.min(middle, this.count - geometry.visible - 1);
      this.reorder(first - target, this.host.scrollLeft - (first - target) * geometry.pitch, () =>
        this.advance(),
      );
      return;
    }
    this.steps.shift();
    this.moving = true;
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    this.destination = Math.max(0, Math.min(geometry.maximum, left));
    this.host.scrollTo({
      left: this.destination,
      behavior: reduced ? 'auto' : 'smooth',
    });
    this.scheduleSettle();
  }

  private readonly onScroll = (): void => {
    if (this.rebasing || this.destroyed) return;
    // Native snap can rescale scrollLeft before ResizeObserver delivers the new geometry.
    const measured = this.measure();
    if (this.geometry && measured && Math.abs(measured.pitch - this.geometry.pitch) > 0.01) {
      this.resize();
      return;
    }
    if (this.geometry && !this.resizePending)
      this.anchor = this.host.scrollLeft / this.geometry.pitch;
    this.scheduleSettle();
  };

  private readonly onScrollEnd = (): void => {
    // An instant rebase can dispatch its old scrollend after the next smooth step has begun.
    if (
      this.moving &&
      this.destination !== undefined &&
      Math.abs(this.host.scrollLeft - this.destination) > 1
    )
      return;
    this.settle();
  };
  private readonly onPointerDown = (): void => {
    this.touching = true;
  };
  private readonly onPointerUp = (): void => {
    if (!this.touching) return;
    this.touching = false;
    if (this.resizePending) this.resize();
    this.scheduleSettle();
  };
  private readonly onResize = (): void => this.resize();

  private scheduleSettle(): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.settle(), 160);
  }

  private settle(): void {
    if (this.destroyed || this.rebasing || this.touching || !this.geometry) return;
    clearTimeout(this.timer);
    this.moving = false;
    this.destination = undefined;
    const first = this.firstVisible(this.geometry.pitch);
    const middle = Math.floor((this.count - this.geometry.visible) / 2);
    const shift = first - Math.max(0, middle);
    this.reorder(shift, this.host.scrollLeft - shift * this.geometry.pitch, () => this.advance());
  }

  private firstVisible(pitch: number): number {
    const position = this.host.scrollLeft / pitch;
    const nearest = Math.round(position);
    return Math.abs(position - nearest) * pitch < 1 ? nearest : Math.floor(position);
  }

  private reorder(shift: number, left: number, done?: () => void): void {
    if (!shift) {
      this.host.scrollLeft = left;
      this.anchor = this.geometry ? left / this.geometry.pitch : 0;
      done?.();
      return;
    }
    this.rebasing = true;
    const active =
      document.activeElement instanceof HTMLElement && this.host.contains(document.activeElement)
        ? document.activeElement
        : null;
    this.host.style.scrollSnapType = 'none';
    this.host.style.scrollBehavior = 'auto';
    this.offset.update((offset) => this.modulo(offset + shift, this.count));
    this.afterRender(() => {
      this.host.scrollLeft = left;
      this.anchor = this.geometry ? left / this.geometry.pitch : 0;
      this.restoreStyles();
      if (active?.isConnected && document.activeElement !== active)
        active.focus({ preventScroll: true });
      this.rebasing = false;
      if (this.resizePending) {
        this.resize();
        return;
      }
      done?.();
    });
  }

  private afterRender(callback: () => void): void {
    const render = afterNextRender(
      () => {
        this.renders.delete(render);
        if (!this.destroyed) callback();
      },
      { injector: this.injector },
    );
    this.renders.add(render);
  }

  private restoreStyles(): void {
    this.host.style.scrollSnapType = this.originalSnap;
    this.host.style.scrollBehavior = this.originalBehavior;
  }

  private cancelWork(): void {
    clearTimeout(this.timer);
    for (const render of this.renders) render.destroy();
    this.renders.clear();
    this.steps.length = 0;
    this.rebasing = false;
    this.resizePending = false;
    this.moving = false;
    this.destination = undefined;
    this.restoreStyles();
  }

  private modulo(value: number, count: number): number {
    return count ? ((value % count) + count) % count : 0;
  }
}
