import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { PublicExchangeOffer } from '../core/exchange.service';
import { MessagingService } from '../core/messaging.service';
import { ExchangeMessageDialog } from './exchange-message-dialog';

describe('ExchangeMessageDialog', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('confirms only the warned exchange proposal and retains the offer context', async () => {
    const start = vi
      .fn()
      .mockReturnValueOnce(
        throwError(
          () =>
            new HttpErrorResponse({
              status: 409,
              error: { detail: { code: 'MESSAGE_WORDING_WARNING' } },
            }),
        ),
      )
      .mockReturnValueOnce(of({ conversation: { id: 'conversation-1' } }));
    const { fixture, router } = await render(start);
    const page = fixture.componentInstance;
    page['draft'] = 'My proposal';
    page['send']();
    fixture.detectChanges();
    expect(router.navigate).not.toHaveBeenCalled();
    expect(page['draft']).toBe('My proposal');
    fixture.nativeElement.querySelector('.wording-actions button:last-child').click();
    expect(start.mock.calls[1]).toEqual([
      'collector-one',
      'My proposal',
      start.mock.calls[0][2],
      { kind: 'exchange_offer', offer_id: 'offer-1' },
      true,
    ]);
    expect(router.navigate).toHaveBeenCalledTimes(1);
  });

  it('shows safe context, requires a body, and cancel sends nothing', async () => {
    const { fixture, startConversation } = await render();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Propose exchange');
    expect(root.textContent).toContain('Physical model');
    expect(root.textContent).toContain('@collector-one');
    expect(root.textContent).toContain('Excellent');
    expect(root.textContent).not.toContain('excellent');
    expect((root.querySelector('button[type=submit]') as HTMLButtonElement).disabled).toBe(true);
    (root.querySelector('header .icon-button') as HTMLButtonElement).click();
    expect(startConversation).not.toHaveBeenCalled();
  });

  it('sends typed context and reuses one client id after an ambiguous failure', async () => {
    const startConversation = vi
      .fn()
      .mockReturnValueOnce(throwError(() => ({ error: { detail: { code: 'TEMPORARY' } } })))
      .mockReturnValueOnce(of({ conversation: { id: 'conversation-1' } }));
    const { fixture, router } = await render(startConversation);
    const textarea = fixture.nativeElement.querySelector('textarea') as HTMLTextAreaElement;
    textarea.value = 'Could we discuss an exchange?';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;
    form.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    fixture.detectChanges();
    form.dispatchEvent(new Event('submit'));
    await fixture.whenStable();

    expect(startConversation).toHaveBeenCalledTimes(2);
    expect(startConversation.mock.calls[0][2]).toBe(startConversation.mock.calls[1][2]);
    expect(startConversation.mock.calls[1]).toEqual([
      'collector-one',
      'Could we discuss an exchange?',
      startConversation.mock.calls[0][2],
      { kind: 'exchange_offer', offer_id: 'offer-1' },
      false,
    ]);
    expect(router.navigate).toHaveBeenCalledWith(['/messages', 'conversation-1']);
  });
});

async function render(
  start = vi.fn(() => of({ conversation: { id: 'conversation-1' } })),
): Promise<{
  fixture: ComponentFixture<ExchangeMessageDialog>;
  startConversation: ReturnType<typeof vi.fn>;
  router: Router;
}> {
  const messaging = {
    startConversation: start,
    findConversationWith: vi.fn(() => of({ conversation: null })),
    loadUnreadCount: vi.fn(),
    errorMessage: vi.fn(() => 'Request failed'),
  };
  await TestBed.configureTestingModule({
    imports: [ExchangeMessageDialog],
    providers: [provideRouter([]), { provide: MessagingService, useValue: messaging }],
  }).compileComponents();
  const fixture = TestBed.createComponent(ExchangeMessageDialog);
  fixture.componentRef.setInput('offer', offer);
  const router = TestBed.inject(Router);
  vi.spyOn(router, 'navigate').mockResolvedValue(true);
  fixture.detectChanges();
  await fixture.whenStable();
  return { fixture, startConversation: start, router };
}

const offer: PublicExchangeOffer = {
  offer_id: 'offer-1',
  offered_at: '2026-10-06T10:00:00Z',
  proposal_state: 'available',
  collector: { handle: 'collector-one', display_name: 'Collector One' },
  item: {
    public_id: 'item-1',
    name: 'Physical model',
    condition: 'excellent',
    catalogue: {
      id: 'catalogue-1',
      name: 'Catalogue model',
      manufacturer: 'Maker',
      brand: null,
      series: null,
      scale: '1:43',
      primary_image: null,
    },
  },
};
