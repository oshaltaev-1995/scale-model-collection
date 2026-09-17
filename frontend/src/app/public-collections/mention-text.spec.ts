import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { MentionText, mentionTextSegments } from './mention-text';

describe('MentionText', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('links only approved mention metadata and preserves typed case and plain text', async () => {
    const fixture = await render(
      'Hello @Collector, @unknown and name@example.com. Again @collector.',
      [{ handle: 'collector' }],
    );
    const links = [
      ...(fixture.nativeElement as HTMLElement).querySelectorAll<HTMLAnchorElement>('a'),
    ];
    expect(links.map((link) => link.textContent)).toEqual(['@Collector', '@collector']);
    expect(links.every((link) => link.getAttribute('href') === '/u/collector')).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('@unknown');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('name@example.com');
  });

  it('renders HTML-like content as inert text without innerHTML', async () => {
    const body = '<script>@collector</script> <img src=x onerror=alert(1)> & hello';
    const fixture = await render(body, [{ handle: 'collector' }]);
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('script')).toBeNull();
    expect(element.querySelector('img')).toBeNull();
    expect(element.textContent).toContain('<script>');
    expect(element.textContent).toContain('<img src=x onerror=alert(1)>');
    expect(element.querySelector('a')?.textContent).toBe('@collector');
  });

  it('keeps newlines and unknown or inactive handles in text segments', () => {
    expect(mentionTextSegments('One\n@inactive', [])).toEqual([
      { text: 'One\n', handle: null },
      { text: '@inactive', handle: null },
    ]);
  });

  it('keeps P6.1/P6.2 payloads without mention metadata readable', async () => {
    const fixture = await render('Existing plain comment', undefined);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Existing plain comment');
  });
});

async function render(
  body: string,
  mentions: { handle: string }[] | undefined,
): Promise<ComponentFixture<MentionText>> {
  await TestBed.configureTestingModule({
    imports: [MentionText],
    providers: [provideRouter([])],
  }).compileComponents();
  const fixture = TestBed.createComponent(MentionText);
  fixture.componentRef.setInput('body', body);
  fixture.componentRef.setInput('mentions', mentions);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}
