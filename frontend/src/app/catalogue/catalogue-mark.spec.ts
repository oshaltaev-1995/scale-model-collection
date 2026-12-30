import { TestBed } from '@angular/core/testing';
import { CatalogueMark } from './catalogue-mark';

describe('CatalogueMark', () => {
  it('keeps a readable name on a missing file and retries when the source changes', () => {
    const fixture = TestBed.createComponent(CatalogueMark);
    const root = fixture.nativeElement as HTMLElement;
    fixture.componentRef.setInput('label', 'Bauer');
    fixture.componentRef.setInput('url', '/logo.webp');
    fixture.detectChanges();
    root.querySelector('img')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(root.querySelector('img')).toBeNull();
    expect(root.textContent).toContain('Bauer');
    fixture.componentRef.setInput('url', '/new-logo.webp');
    fixture.detectChanges();
    expect(root.querySelector('img')?.getAttribute('src')).toBe('/new-logo.webp');
    expect(root.querySelector('span')).toBeNull();
  });
});
