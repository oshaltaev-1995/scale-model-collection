import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { SUPPORT_PROJECT_CHANNEL } from '../core/support-project-channel';
import { SupportProjectPage } from './support-project-page';

describe('SupportProjectPage', () => {
  it('renders a reviewed external channel with defensive link and accessible QR text', async () => {
    await TestBed.configureTestingModule({
      imports: [SupportProjectPage],
      providers: [
        provideRouter([]),
        {
          provide: SUPPORT_PROJECT_CHANNEL,
          useValue: {
            paymentUrl: 'https://payments.example.test/oma-verstas',
            providerLabel: 'Test provider',
            qrImageUrl: '/test-support-qr.png',
            recipientDisclosure: 'The bank shows the recipient before confirmation.',
          },
        },
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(SupportProjectPage);
    fixture.detectChanges();
    const link = fixture.nativeElement.querySelector('.payment-link') as HTMLAnchorElement;
    const qr = fixture.nativeElement.querySelector('figure img') as HTMLImageElement;

    expect(fixture.nativeElement.textContent).toContain('Support OMA VERSTAS');
    expect(fixture.nativeElement.textContent).toContain('does not unlock paid functions');
    expect(link.href).toBe('https://payments.example.test/oma-verstas');
    expect(link.target).toBe('_blank');
    expect(link.rel).toContain('noopener');
    expect(link.rel).toContain('noreferrer');
    expect(qr.alt).toContain('external OMA VERSTAS support transfer');
  });
});
