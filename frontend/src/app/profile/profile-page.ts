import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  OwnerPublicProfile,
  IncomingMessagePolicy,
  PublicationConsentInput,
  PublicProfileLink,
  PublicProfileService,
} from '../core/public-profile.service';

type PublicationField = PublicationConsentInput['fields'][number];

interface ProfileDraftSnapshot {
  handle: string;
  displayName: string;
  bio: string;
  location: string;
  interestsText: string;
  linksText: string;
  consentConfirmed: boolean;
  consentFields: PublicationField[];
}

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-profile-page',
  styleUrl: './profile-page.scss',
  templateUrl: './profile-page.html',
})
export class ProfilePage implements OnInit {
  private readonly profiles = inject(PublicProfileService);

  protected readonly profile = signal<OwnerPublicProfile | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly savingDirectory = signal(false);
  protected readonly savingMessagePolicy = signal(false);
  protected readonly directoryDiscoverable = signal(false);
  protected readonly incomingMessagePolicy = signal<IncomingMessagePolicy>('people_i_follow');
  protected readonly error = signal('');
  protected readonly notice = signal('');

  protected handle = '';
  protected displayName = '';
  protected bio = '';
  protected location = '';
  protected interestsText = '';
  protected linksText = '';
  protected consentConfirmed = false;
  protected readonly consentFields = new Set<PublicationField>();
  protected readonly availableConsentFields: PublicationField[] = [
    'handle',
    'display_name',
    'bio',
    'location',
    'interests',
    'links',
  ];

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    this.profiles
      .getOwn()
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (profile) => this.applyProfile(profile),
        error: (error) => {
          if (!this.profiles.isNotFound(error)) this.error.set(this.profiles.errorMessage(error));
        },
      });
  }

  protected save(): void {
    if (this.saving()) return;
    this.error.set('');
    this.notice.set('');
    const displayName = this.displayName.trim();
    if (!displayName) {
      this.error.set($localize`:@@publicProfileDisplayNameRequired:Enter a public display name.`);
      return;
    }
    const links = this.parseLinks();
    if (!links) return;
    const common = {
      display_name: displayName,
      bio: this.bio.trim() || null,
      location: this.location.trim() || null,
      interests: this.lineValues(this.interestsText),
      links,
    };
    const requiredFields = this.requiredConsentFields(common);
    if (!this.consentMatches(requiredFields)) {
      this.error.set(
        $localize`:@@publicProfileConsentSelectionRequired:Confirm exactly the profile fields that will be visible to anyone.`,
      );
      return;
    }
    const publication_consent = this.publicationConsent(requiredFields);
    const current = this.profile();
    const submittedDraft = this.profileDraftSnapshot();
    const storedMessagePolicy = current?.incoming_message_policy ?? this.incomingMessagePolicy();
    const request = current
      ? this.profiles.update({
          expected_updated_at: current.updated_at,
          ...common,
          publication_consent,
        })
      : this.profiles.create({ handle: this.handle.trim(), ...common, publication_consent });
    this.saving.set(true);
    request.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: (profile) => {
        this.applyProfileSaveResponse(profile, submittedDraft, storedMessagePolicy);
        this.notice.set($localize`:@@publicProfileSaved:Your public profile was saved.`);
      },
      error: (error) => this.error.set(this.profiles.errorMessage(error)),
    });
  }

  protected setActive(active: boolean): void {
    const current = this.profile();
    if (!current || this.saving()) return;
    this.error.set('');
    this.notice.set('');
    let publication_consent: PublicationConsentInput | undefined;
    if (active) {
      const links = this.parseLinks();
      if (!links) return;
      const requiredFields = this.requiredConsentFields({
        bio: this.bio.trim() || null,
        location: this.location.trim() || null,
        interests: this.lineValues(this.interestsText),
        links,
      });
      if (!this.consentMatches(requiredFields)) {
        this.error.set(
          $localize`:@@publicProfileConsentReactivate:Confirm exactly the public fields before making the profile visible again.`,
        );
        return;
      }
      publication_consent = this.publicationConsent(requiredFields);
    }
    this.saving.set(true);
    this.profiles
      .update({ expected_updated_at: current.updated_at, active, publication_consent })
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: (profile) => {
          this.applyProfile(profile);
          this.notice.set(
            active
              ? $localize`:@@publicProfileActivated:Your public profile is visible again.`
              : $localize`:@@publicProfileDeactivated:Your public profile is now hidden.`,
          );
        },
        error: (error) => this.error.set(this.profiles.errorMessage(error)),
      });
  }

  protected setDirectoryDiscoverable(control: HTMLInputElement): void {
    const current = this.profile();
    if (!current || this.savingDirectory()) return;
    const discoverable = control.checked;
    const storedPreference = current.directory_discoverable;
    this.directoryDiscoverable.set(discoverable);
    this.savingDirectory.set(true);
    this.error.set('');
    this.notice.set('');
    this.profiles
      .update({
        expected_updated_at: current.updated_at,
        directory_discoverable: discoverable,
      })
      .pipe(finalize(() => this.savingDirectory.set(false)))
      .subscribe({
        next: (profile) => {
          // This preference is independent from the editable profile draft. Adopt only the
          // authoritative profile metadata so an unsaved biography or link edit is not lost.
          this.profile.set(profile);
          this.directoryDiscoverable.set(profile.directory_discoverable);
          this.notice.set(
            discoverable
              ? $localize`:@@collectorDirectoryOptInSaved:Your profile can now appear in collector search.`
              : $localize`:@@collectorDirectoryOptOutSaved:Your profile was removed from collector search. Its direct public link still works while the profile remains active.`,
          );
        },
        error: (error) => {
          this.directoryDiscoverable.set(storedPreference);
          control.checked = storedPreference;
          this.error.set(this.profiles.errorMessage(error));
        },
      });
  }

  protected saveIncomingMessagePolicy(): void {
    const current = this.profile();
    if (!current || this.savingMessagePolicy()) return;
    const policy = this.incomingMessagePolicy();
    const storedPolicy = current.incoming_message_policy;
    if (policy === storedPolicy) return;
    this.savingMessagePolicy.set(true);
    this.error.set('');
    this.notice.set('');
    this.profiles
      .update({
        expected_updated_at: current.updated_at,
        incoming_message_policy: policy,
      })
      .pipe(finalize(() => this.savingMessagePolicy.set(false)))
      .subscribe({
        next: (profile) => {
          // This owner-only preference is independent from the editable public-profile draft.
          this.profile.set(profile);
          this.incomingMessagePolicy.set(profile.incoming_message_policy);
          this.notice.set(
            $localize`:@@incomingMessagePolicySaved:Your preference for new conversations was saved.`,
          );
        },
        error: (error) => {
          this.incomingMessagePolicy.set(storedPolicy);
          this.error.set(this.profiles.errorMessage(error));
        },
      });
  }

  protected setIncomingMessagePolicy(value: string): void {
    if (this.isIncomingMessagePolicy(value)) this.incomingMessagePolicy.set(value);
  }

  protected toggleConsentField(field: PublicationField, checked: boolean): void {
    if (checked) this.consentFields.add(field);
    else this.consentFields.delete(field);
    this.consentConfirmed = false;
  }

  protected revokePublicationConsent(): void {
    if (!this.profile() || this.saving()) return;
    this.saving.set(true);
    this.error.set('');
    this.notice.set('');
    this.profiles
      .revokePublicationConsent()
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: (profile) => {
          this.applyProfile(profile);
          this.notice.set(
            $localize`:@@publicProfileConsentRevoked:Publication consent was revoked and the public profile is hidden.`,
          );
        },
        error: (error) => this.error.set(this.profiles.errorMessage(error)),
      });
  }

  protected reset(): void {
    const current = this.profile();
    this.error.set('');
    this.notice.set('');
    if (current) {
      this.applyProfile(current);
      return;
    }
    this.handle = '';
    this.displayName = '';
    this.bio = '';
    this.location = '';
    this.interestsText = '';
    this.linksText = '';
    this.consentConfirmed = false;
    this.consentFields.clear();
  }

  private applyProfile(profile: OwnerPublicProfile): void {
    this.profile.set(profile);
    this.directoryDiscoverable.set(profile.directory_discoverable);
    this.incomingMessagePolicy.set(profile.incoming_message_policy);
    this.applyProfileDraft(profile);
  }

  private applyProfileSaveResponse(
    profile: OwnerPublicProfile,
    submittedDraft: ProfileDraftSnapshot,
    storedMessagePolicy: IncomingMessagePolicy,
  ): void {
    const profileDraftChanged = !this.sameProfileDraft(this.profileDraftSnapshot(), submittedDraft);
    const messagePolicyDraftChanged = this.incomingMessagePolicy() !== storedMessagePolicy;
    this.profile.set(profile);
    this.directoryDiscoverable.set(profile.directory_discoverable);
    if (!messagePolicyDraftChanged) {
      this.incomingMessagePolicy.set(profile.incoming_message_policy);
    }
    if (!profileDraftChanged) this.applyProfileDraft(profile);
  }

  private applyProfileDraft(profile: OwnerPublicProfile): void {
    this.handle = profile.handle;
    this.displayName = profile.display_name;
    this.bio = profile.bio ?? '';
    this.location = profile.location ?? '';
    this.interestsText = profile.interests.join('\n');
    this.linksText = profile.links.map((link) => `${link.label} | ${link.url}`).join('\n');
    this.consentConfirmed = false;
    this.consentFields.clear();
    for (const field of profile.publication_consent_fields ?? []) {
      if (this.isPublicationField(field)) this.consentFields.add(field);
    }
  }

  private profileDraftSnapshot(): ProfileDraftSnapshot {
    return {
      handle: this.handle,
      displayName: this.displayName,
      bio: this.bio,
      location: this.location,
      interestsText: this.interestsText,
      linksText: this.linksText,
      consentConfirmed: this.consentConfirmed,
      consentFields: [...this.consentFields].sort(),
    };
  }

  private sameProfileDraft(
    current: ProfileDraftSnapshot,
    submitted: ProfileDraftSnapshot,
  ): boolean {
    return (
      current.handle === submitted.handle &&
      current.displayName === submitted.displayName &&
      current.bio === submitted.bio &&
      current.location === submitted.location &&
      current.interestsText === submitted.interestsText &&
      current.linksText === submitted.linksText &&
      current.consentConfirmed === submitted.consentConfirmed &&
      current.consentFields.join('\u0000') === submitted.consentFields.join('\u0000')
    );
  }

  protected consentFieldLabel(field: PublicationField): string {
    switch (field) {
      case 'handle':
        return $localize`:@@publicProfileConsentFieldHandle:Public handle`;
      case 'display_name':
        return $localize`:@@publicProfileConsentFieldDisplayName:Display name`;
      case 'bio':
        return $localize`:@@publicProfileConsentFieldBio:Biography`;
      case 'location':
        return $localize`:@@publicProfileConsentFieldLocation:Location`;
      case 'interests':
        return $localize`:@@publicProfileConsentFieldInterests:Interests`;
      case 'links':
        return $localize`:@@publicProfileConsentFieldLinks:Links`;
    }
  }

  private lineValues(raw: string): string[] {
    return raw
      .split(/\r?\n/u)
      .map((value) => value.trim())
      .filter(Boolean);
  }

  private parseLinks(): PublicProfileLink[] | null {
    const lines = this.lineValues(this.linksText);
    const links: PublicProfileLink[] = [];
    for (const line of lines) {
      const separator = line.indexOf('|');
      if (separator < 1 || separator === line.length - 1) {
        this.error.set(
          $localize`:@@publicProfileLinksFormat:Write each link as “Label | https://example.com”.`,
        );
        return null;
      }
      links.push({ label: line.slice(0, separator).trim(), url: line.slice(separator + 1).trim() });
    }
    return links;
  }

  private requiredConsentFields(input: {
    bio: string | null;
    location: string | null;
    interests: string[];
    links: PublicProfileLink[];
  }): PublicationField[] {
    const fields: PublicationField[] = ['handle', 'display_name'];
    if (input.bio) fields.push('bio');
    if (input.location) fields.push('location');
    if (input.interests.length) fields.push('interests');
    if (input.links.length) fields.push('links');
    return fields;
  }

  private consentMatches(requiredFields: PublicationField[]): boolean {
    return (
      this.consentConfirmed &&
      requiredFields.every((field) => this.consentFields.has(field)) &&
      [...this.consentFields].every((field) => requiredFields.includes(field))
    );
  }

  private publicationConsent(fields: PublicationField[]): PublicationConsentInput {
    return { version: '2026-10-17', confirmed: true, fields };
  }

  private isPublicationField(value: string): value is PublicationField {
    return ['handle', 'display_name', 'bio', 'location', 'interests', 'links'].includes(value);
  }

  private isIncomingMessagePolicy(value: string): value is IncomingMessagePolicy {
    return ['people_i_follow', 'any_active_profile', 'nobody'].includes(value);
  }
}
