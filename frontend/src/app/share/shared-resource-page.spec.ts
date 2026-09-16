import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { ShareLinkService, SharedResource } from '../core/share-link.service';
import { SharedResourcePage } from './shared-resource-page';

const safeItem = {
  name: 'VAZ-2101',
  description: 'A safe description',
  vehicle_type: 'car',
  prototype_brand: 'VAZ',
  prototype_model: '2101',
  model_manufacturer: 'Tantal',
  model_number: 'A9',
  article_number: 'С-СО-51Д',
  series: null,
  scale: '1:43',
  colour: 'Red',
  colour_hex: null,
  production_date: null,
  condition: 'good',
  catalogue: null,
};

async function render(resource: SharedResource | null) {
  const api = {
    resolve: vi.fn(() => (resource ? of(resource) : throwError(() => ({ status: 404 })))),
    isNotFound: vi.fn(() => resource === null),
  };
  await TestBed.configureTestingModule({
    imports: [SharedResourcePage],
    providers: [
      provideRouter([]),
      { provide: ShareLinkService, useValue: api },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: { paramMap: convertToParamMap({ token: 'opaque-token' }) },
          queryParamMap: of(convertToParamMap({})),
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(SharedResourcePage);
  fixture.detectChanges();
  return { fixture, api };
}

describe('SharedResourcePage', () => {
  let fixture: ComponentFixture<SharedResourcePage> | undefined;

  afterEach(() => {
    fixture?.destroy();
    fixture = undefined;
    TestBed.resetTestingModule();
  });

  it('renders a live shared Collection without owner-only fields or item links', async () => {
    ({ fixture } = await render({
      target_type: 'collection',
      owner: null,
      collection: {
        name: 'Private shelf shared safely',
        description: null,
        items: [safeItem],
        page: 1,
        page_size: 24,
        total: 1,
      },
      item: null,
    }));

    const text = fixture.nativeElement.textContent;
    expect(text).toContain('Shared collection');
    expect(text).toContain('VAZ-2101');
    expect(text).toContain('Anyone with this link can view');
    expect(text).not.toContain('seller');
    expect(fixture.nativeElement.querySelector('.item-card').tagName).toBe('ARTICLE');
    expect(document.querySelector('meta[name="robots"]')?.getAttribute('content')).toContain(
      'noindex',
    );
  });

  it('shows a neutral unavailable state for invalid or revoked capabilities', async () => {
    ({ fixture } = await render(null));
    expect(fixture.nativeElement.textContent).toContain('This link is no longer available');
    expect(fixture.nativeElement.textContent).not.toContain('revoked by');
  });

  it('does not show private parent context for a directly shared Item', async () => {
    ({ fixture } = await render({
      target_type: 'item',
      owner: null,
      collection: null,
      item: { ...safeItem, collection: null },
    }));
    const text = fixture.nativeElement.textContent;
    expect(text).toContain('Shared item');
    expect(text).not.toContain('Private shelf');
    expect(text).not.toContain('Collected by');
  });
});
