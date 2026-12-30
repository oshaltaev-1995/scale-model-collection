import { AccountNav } from '../ui/account-nav';
import {
  afterNextRender,
  afterRenderEffect,
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  inject,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ProfileAccessService } from '../core/profile-onboarding.service';
import { safeReleaseReturnUrl } from '../core/release-features';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { ConfirmAction } from '../ui/confirm-action';

import {
  OwnerPublicProfile,
  IncomingMessagePolicy,
  PublicationConsentInput,
  PublicProfileService,
} from '../core/public-profile.service';

import { InfoDisclosure } from '../ui/info-disclosure';

type PublicationField = PublicationConsentInput['fields'][number];

interface ProfileDraftSnapshot {
  handle: string;
  displayName: string;
  bio: string;
  location: string;
  interestsText: string;
  removeLinks: boolean;
  consentConfirmed: boolean;
  consentFields: PublicationField[];
}

@Component({
  imports: [AccountNav, FormsModule, RouterLink, InfoDisclosure, ConfirmAction],
  selector: 'app-profile-page',
  styleUrl: './profile-page.scss',
  templateUrl: './profile-page.html',
})
export class ProfilePage implements OnInit {
  private readonly profiles = inject(PublicProfileService);
  private readonly messageHeading = viewChild<ElementRef<HTMLElement>>('messageHeading');
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly access = inject(ProfileAccessService);
  private readonly viewerId = this.access.userId();
  private readonly destroyRef = inject(DestroyRef);
  private readonly injector = inject(Injector);
  private readonly handleInput = viewChild<ElementRef<HTMLInputElement>>('handleInput');
  private readonly registration =
    !!this.viewerId && this.route.snapshot.queryParamMap.get('welcome') === 'profile';
  private readonly destination = safeReleaseReturnUrl(
    this.route.snapshot.queryParamMap.get('returnUrl'),
    '/collections',
  );
  protected readonly setup = signal<'welcome' | 'editing' | 'confirm' | null>(null);
  protected readonly loadFailed = signal(false);
  private leaveDecision?: (allow: boolean) => void;

  constructor() {
    const localeGuard = inject(PendingLocaleNavigationService).register(() => this.canDeactivate());
    this.destroyRef.onDestroy(() => {
      localeGuard.destroy();
      this.leaveDecision?.(false);
    });
    // The target only exists after the owner's profile has loaded.
    afterRenderEffect(() => {
      const heading = this.messageHeading()?.nativeElement;
      if (heading && this.route.snapshot.fragment === heading.id) {
        heading.focus({ preventScroll: true });
        heading.scrollIntoView({ block: 'start' });
      }
    });
  }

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
  protected removeLinks = false;
  protected consentConfirmed = false;
  protected readonly consentFields = new Set<PublicationField>();
  protected readonly availableConsentFields: PublicationField[] = [
    'handle',
    'display_name',
    'bio',
    'location',
    'interests',
  ];

  ngOnInit(): void {
    this.load();
  }

  canDeactivate(): boolean | Promise<boolean> {
    if (!this.setup() || this.profile() || this.access.userId() !== this.viewerId) return true;
    if (this.saving() || this.leaveDecision) return false;
    this.setup.set('confirm');
    return new Promise<boolean>((resolve) => (this.leaveDecision = resolve));
  }

  protected editProfile(): void {
    this.setup.set('editing');
    this.leaveDecision?.(false);
    this.leaveDecision = undefined;
    afterNextRender(() => this.handleInput()?.nativeElement.focus(), { injector: this.injector });
  }

  protected postponeSetup(): void {
    if (this.saving()) return;
    this.setup.set(null);
    this.access.postpone();
    if (this.leaveDecision) {
      this.leaveDecision(true);
      this.leaveDecision = undefined;
    } else {
      void this.router.navigateByUrl(this.destination, { replaceUrl: true });
    }
  }

  protected load(): void {
    this.loading.set(true);
    this.loadFailed.set(false);
    this.error.set('');
    this.profiles
      .getOwn()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: (profile) => this.applyProfile(profile),
        error: (error) => {
          if (this.profiles.isNotFound(error)) {
            this.access.record(this.viewerId, 'missing');
            if (this.registration) this.setup.set('welcome');
          } else {
            this.loadFailed.set(true);
            this.error.set(this.profiles.errorMessage(error));
          }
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
    const common = {
      display_name: displayName,
      bio: this.bio.trim() || null,
      location: this.location.trim() || null,
      interests: this.lineValues(this.interestsText),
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
          ...(this.removeLinks ? { links: [] } : {}),
          publication_consent,
        })
      : this.profiles.create({
          handle: this.handle.trim(),
          ...common,
          links: [],
          publication_consent,
        });
    this.saving.set(true);
    request.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: (profile) => {
        this.applyProfileSaveResponse(profile, submittedDraft, storedMessagePolicy);
        if (this.setup()) {
          this.setup.set(null);
          if (this.route.snapshot.queryParamMap.has('returnUrl')) {
            void this.router.navigateByUrl(this.destination, { replaceUrl: true });
          }
        }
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
      const requiredFields = this.requiredConsentFields({
        bio: this.bio.trim() || null,
        location: this.location.trim() || null,
        interests: this.lineValues(this.interestsText),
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
      .update({
        expected_updated_at: current.updated_at,
        active,
        ...(active && this.removeLinks ? { links: [] } : {}),
        publication_consent,
      })
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: (profile) => {
          this.applyVisibilityChange(profile);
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
          this.storeProfile(profile);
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
          this.storeProfile(profile);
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

  protected toggleLinkRemoval(remove: boolean): void {
    this.removeLinks = remove;
    this.toggleConsentField(
      'links',
      !remove && !!this.profile()?.publication_consent_fields.includes('links'),
    );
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
          this.applyVisibilityChange(profile);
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
    this.removeLinks = false;
    this.consentConfirmed = false;
    this.consentFields.clear();
  }

  private storeProfile(profile: OwnerPublicProfile): void {
    this.profile.set(profile);
    this.access.record(this.viewerId, profile.status);
  }

  private applyProfile(profile: OwnerPublicProfile): void {
    this.storeProfile(profile);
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
    this.storeProfile(profile);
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
    this.removeLinks = false;
    this.applyConsent(profile);
  }

  private applyVisibilityChange(profile: OwnerPublicProfile): void {
    // Visibility changes do not submit the form or the pending conversation preference.
    this.storeProfile(profile);
    this.directoryDiscoverable.set(profile.directory_discoverable);
    if (!profile.links.length) this.removeLinks = false;
    this.applyConsent(profile);
  }

  private applyConsent(profile: OwnerPublicProfile): void {
    this.consentConfirmed = false;
    this.consentFields.clear();
    for (const field of profile.publication_consent_fields ?? []) {
      if (field === 'links' && (this.removeLinks || !profile.links.length)) continue;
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
      removeLinks: this.removeLinks,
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
      current.removeLinks === submitted.removeLinks &&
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

  private requiredConsentFields(input: {
    bio: string | null;
    location: string | null;
    interests: string[];
  }): PublicationField[] {
    const fields: PublicationField[] = ['handle', 'display_name'];
    if (input.bio) fields.push('bio');
    if (input.location) fields.push('location');
    if (input.interests.length) fields.push('interests');
    if (this.profile()?.links.length && !this.removeLinks) fields.push('links');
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
