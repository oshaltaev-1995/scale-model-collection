import { ComponentFixture, TestBed } from '@angular/core/testing';

import { PhotoViewer } from './photo-viewer';

describe('PhotoViewer', () => {
  let fixture: ComponentFixture<PhotoViewer>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [PhotoViewer] }).compileComponents();
    fixture = TestBed.createComponent(PhotoViewer);
    fixture.componentRef.setInput('images', [
      { id: 'photo-a', src: '/a.jpg', alt: 'Front view' },
      { id: 'photo-b', src: '/b.jpg', alt: 'Rear view' },
    ]);
    fixture.componentRef.setInput('initialId', 'photo-b');
    fixture.detectChanges();
  });

  afterEach(() => fixture.destroy());

  it('opens the selected photo, traps background scroll and navigates with the keyboard', () => {
    expect(document.body.style.overflow).toBe('hidden');
    expect(fixture.nativeElement.querySelector('img')?.getAttribute('src')).toBe('/b.jpg');
    expect(fixture.nativeElement.querySelector('.photo-position')?.textContent).toContain('2 / 2');
    expect(fixture.nativeElement.querySelector('[role="status"]')).not.toBeNull();

    fixture.nativeElement.querySelector('img')?.dispatchEvent(new Event('load'));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="status"]')).toBeNull();

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('img')?.getAttribute('src')).toBe('/a.jpg');
  });

  it('exposes accessible controls and closes with Escape', () => {
    const closed = vi.fn();
    fixture.componentInstance.closed.subscribe(closed);
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('[aria-label="Previous photo"]')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('[aria-label="Next photo"]')).not.toBeNull();

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(closed).toHaveBeenCalledOnce();
  });

  it('does not wait for a second load event after a rapid round trip to the same rendered image', () => {
    const image = fixture.nativeElement.querySelector('img') as HTMLImageElement;
    Object.defineProperty(image, 'complete', { value: true });
    Object.defineProperty(image, 'naturalWidth', { value: 800 });
    image.dispatchEvent(new Event('load'));
    fixture.detectChanges();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }));
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
    fixture.detectChanges();
    expect(image.getAttribute('src')).toBe('/b.jpg');
    expect(fixture.nativeElement.querySelector('.photo-position')?.textContent).toContain('2 / 2');
    expect(fixture.nativeElement.querySelector('[role="status"]')).toBeNull();
    expect(image.classList.contains('loading')).toBe(false);
  });

  it('requests a fresh protected derivative and renders the renewed URL', () => {
    const refreshRequested = vi.fn();
    fixture.componentInstance.imageRefreshRequested.subscribe(refreshRequested);

    fixture.nativeElement.querySelector('img')?.dispatchEvent(new Event('error'));
    expect(refreshRequested).toHaveBeenCalledWith('photo-b');

    fixture.componentRef.setInput('images', [
      { id: 'photo-a', src: '/a.jpg', alt: 'Front view' },
      { id: 'photo-b', src: '/b-renewed.jpg', alt: 'Rear view' },
    ]);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('img')?.getAttribute('src')).toBe('/b-renewed.jpg');
  });

  it('cancels delayed focus after immediate destruction and restores the prior scroll state', () => {
    fixture.destroy();
    vi.useFakeTimers();
    const trigger = document.createElement('button');
    document.body.append(trigger);
    trigger.focus();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'clip';
    try {
      fixture = TestBed.createComponent(PhotoViewer);
      fixture.componentRef.setInput('images', [
        { id: 'photo-a', src: '/a.jpg', alt: 'Front view' },
      ]);
      fixture.detectChanges();
      const focus = vi.spyOn(
        fixture.nativeElement.querySelector('.viewer-close') as HTMLButtonElement,
        'focus',
      );
      fixture.destroy();
      expect(document.body.style.overflow).toBe('clip');
      expect(document.activeElement).toBe(trigger);
      vi.runAllTimers();
      expect(focus).not.toHaveBeenCalled();
    } finally {
      vi.useRealTimers();
      trigger.remove();
      document.body.style.overflow = overflow;
    }
  });

  it('supports touch swiping and omits redundant controls for one photo', () => {
    const dialog = fixture.nativeElement.querySelector('[role="dialog"]') as HTMLElement;
    const start = new Event('touchstart', { bubbles: true });
    Object.defineProperty(start, 'changedTouches', { value: [{ clientX: 220 }] });
    const end = new Event('touchend', { bubbles: true });
    Object.defineProperty(end, 'changedTouches', { value: [{ clientX: 80 }] });
    dialog.dispatchEvent(start);
    dialog.dispatchEvent(end);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('img')?.getAttribute('src')).toBe('/a.jpg');

    fixture.componentRef.setInput('images', [{ id: 'photo-a', src: '/a.jpg', alt: 'Front view' }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[aria-label="Previous photo"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('[aria-label="Next photo"]')).toBeNull();
  });
});
