import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  OwnerPublicProfile,
  PublicProfileLink,
  PublicProfileService,
} from '../core/public-profile.service';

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
  protected readonly error = signal('');
  protected readonly notice = signal('');

  protected handle = '';
  protected displayName = '';
  protected bio = '';
  protected location = '';
  protected interestsText = '';
  protected linksText = '';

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
    const current = this.profile();
    const request = current
      ? this.profiles.update({ expected_updated_at: current.updated_at, ...common })
      : this.profiles.create({ handle: this.handle.trim(), ...common });
    this.saving.set(true);
    request.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: (profile) => {
        this.applyProfile(profile);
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
    this.saving.set(true);
    this.profiles
      .update({ expected_updated_at: current.updated_at, active })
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
  }

  private applyProfile(profile: OwnerPublicProfile): void {
    this.profile.set(profile);
    this.handle = profile.handle;
    this.displayName = profile.display_name;
    this.bio = profile.bio ?? '';
    this.location = profile.location ?? '';
    this.interestsText = profile.interests.join('\n');
    this.linksText = profile.links.map((link) => `${link.label} | ${link.url}`).join('\n');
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
}
