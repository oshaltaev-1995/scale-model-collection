import { HttpClient } from '@angular/common/http';
import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { API_BASE_URL } from '../core/api-base-url';
import {
  PRIVACY_POLICY_VERSION,
  RKN_REGISTRATION_NUMBER,
  RKN_REGISTRY_URL,
  TERMS_VERSION,
} from '../core/legal-documents';

type LegalDocument = 'terms' | 'privacy' | 'community' | 'contacts';

@Component({
  imports: [RouterLink],
  selector: 'app-legal-page',
  styleUrl: './legal-page.scss',
  templateUrl: './legal-page.html',
})
export class LegalPage implements OnInit {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  private readonly route = inject(ActivatedRoute);

  protected readonly document = this.route.snapshot.data['document'] as LegalDocument;
  protected readonly privacyContactEmail = signal<string | null | undefined>(undefined);
  protected readonly registryNumber = RKN_REGISTRATION_NUMBER;
  protected readonly registryUrl = RKN_REGISTRY_URL;
  protected readonly termsVersion = TERMS_VERSION;
  protected readonly privacyPolicyVersion = PRIVACY_POLICY_VERSION;

  ngOnInit(): void {
    if (this.document !== 'contacts') return;
    this.http
      .get<{ privacy_contact_email: string | null }>(`${this.apiBase}/legal/configuration`)
      .subscribe({
        next: ({ privacy_contact_email }) => this.privacyContactEmail.set(privacy_contact_email),
        error: () => this.privacyContactEmail.set(null),
      });
  }
}
