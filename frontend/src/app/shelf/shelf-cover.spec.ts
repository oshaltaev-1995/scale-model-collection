import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import type { OwnerDisplayImage } from '../core/collection.service';
import { PhotoPositions } from '../ui/photo-frame';
import { ShelfCover } from './shelf-cover';

const id = '45ca9a55-6fc8-4870-8191-203a28cc0c76';
const key = 'oma.photoFrame.' + id;

@Component({
  imports: [ShelfCover],
  template: '<img [appShelfCover]="image()" alt="" />',
})
class CoverTest {
  readonly image = signal<OwnerDisplayImage | null>(null);
}

describe('Personal photo framing on the shelf', () => {
  afterEach(() => {
    localStorage.removeItem(key);
    vi.restoreAllMocks();
  });

  it('reuses the saved draft framing and restores the default fit for catalogue art', () => {
    const editor = new PhotoPositions();
    editor.set('local-1', { x: 25, y: 80 });
    editor.saved('local-1', id);
    const fixture = TestBed.createComponent(CoverTest);
    const img = fixture.nativeElement.querySelector('img') as HTMLImageElement;
    const show = (source: OwnerDisplayImage['source'], media_id: string) => {
      fixture.componentInstance.image.set({ source, media_id } as OwnerDisplayImage);
      fixture.detectChanges();
    };
    show('personal', id);
    expect(img.style.objectFit).toBe('cover');
    expect(img.style.objectPosition).toBe('25% 80%');
    show('personal', '03af7a6c-4ff9-4bab-9ea1-a7ea749d7fc2');
    expect(img.style.objectPosition).toBe('50% 50%');
    show('catalogue', id);
    expect(img.style.objectFit).toBe('');
    expect(img.style.objectPosition).toBe('');
  });

  it('prefers the synchronized position, including an explicit reset, over a legacy device preference', () => {
    localStorage.setItem(key, JSON.stringify({ x: 60, y: 5 }));
    const fixture = TestBed.createComponent(CoverTest);
    const img = fixture.nativeElement.querySelector('img') as HTMLImageElement;
    for (const [x, y] of [
      [0, 100],
      [50, 50],
    ]) {
      fixture.componentInstance.image.set({
        source: 'personal',
        media_id: id,
        frame: { x, y },
      } as OwnerDisplayImage);
      fixture.detectChanges();
      expect(img.style.objectPosition).toBe(x + '% ' + y + '%');
    }
  });

  it('still fills the frame if preferences cannot be read', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('Storage unavailable');
    });
    const fixture = TestBed.createComponent(CoverTest);
    fixture.componentInstance.image.set({ source: 'personal', media_id: id } as OwnerDisplayImage);
    fixture.detectChanges();
    const img = fixture.nativeElement.querySelector('img') as HTMLImageElement;
    expect(img.style.objectPosition).toBe('50% 50%');
    expect(img.style.objectFit).toBe('cover');
  });
});
