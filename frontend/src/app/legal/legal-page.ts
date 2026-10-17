import { HttpClient } from '@angular/common/http';
import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { API_BASE_URL } from '../core/api-base-url';

type LegalDocument = 'terms' | 'privacy' | 'community' | 'contacts';

interface LegalConfiguration {
  operator_name: string;
  terms_version: string;
  privacy_policy_version: string;
  public_profile_consent_version: string;
  privacy_contact_email: string | null;
  rkn_notification_status: 'submitted_registry_pending';
}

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
  protected readonly configuration = signal<LegalConfiguration | null>(null);

  ngOnInit(): void {
    this.http
      .get<LegalConfiguration>(`${this.apiBase}/legal/configuration`)
      .subscribe({ next: (configuration) => this.configuration.set(configuration) });
  }
}
