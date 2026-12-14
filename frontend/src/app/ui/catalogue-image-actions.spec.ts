import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { CatalogueImageActions } from './catalogue-image-actions';

@Component({
  imports: [CatalogueImageActions],
  template: `
    <app-catalogue-image-actions [expanded]="true" (zoomed)="open($event)">
      <button catalogue-image-action type="button" (click)="photos = photos + 1">
        Test photo action
      </button>
    </app-catalogue-image-actions>
  `,
})
class ActionHost {
  photos = 0;
  zooms = 0;
  trigger: EventTarget | null = null;

  open(event: Event): void {
    this.zooms += 1;
    this.trigger = event.currentTarget;
  }
}

describe('CatalogueImageActions', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('keeps the complete accessible zoom action while its corner label is decorative', () => {
    const fixture = TestBed.createComponent(CatalogueImageActions);
    fixture.componentRef.setInput('expanded', true);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const button = root.querySelector('button')!;
    expect(button.getAttribute('aria-label')).toBe('Enlarge image');
    expect(button.getAttribute('aria-haspopup')).toBe('dialog');
    expect(button.getAttribute('aria-expanded')).toBe('true');
    expect(root.querySelector('.zoom-affordance')?.getAttribute('aria-hidden')).toBe('true');
    expect(root.querySelector('.zoom-label')?.textContent?.trim()).toBe('Enlarge');
    expect(root.querySelectorAll('button')).toHaveLength(1);
  });

  it('keeps a future sibling photo action independent and retains the actual zoom focus target', () => {
    const fixture = TestBed.createComponent(ActionHost);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const zoom = root.querySelector<HTMLButtonElement>('.detail-image-zoom')!;
    const photo = root.querySelector<HTMLButtonElement>('[catalogue-image-action]')!;
    photo.click();
    expect(fixture.componentInstance.photos).toBe(1);
    expect(fixture.componentInstance.zooms).toBe(0);
    expect(root.querySelector('button button')).toBeNull();
    zoom.click();
    expect(fixture.componentInstance.photos).toBe(1);
    expect(fixture.componentInstance.zooms).toBe(1);
    expect(fixture.componentInstance.trigger).toBe(zoom);
  });
});
