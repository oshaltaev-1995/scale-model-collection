import { DOCUMENT } from '@angular/common';
import { Component, inject, OnDestroy, OnInit } from '@angular/core';
import { Meta, Title } from '@angular/platform-browser';
import { RouterLink } from '@angular/router';

import { LocaleService } from '../core/locale.service';
import { APP_PLATFORM_RELEASES, AppPlatformRelease } from './apps-platform.config';

@Component({
  imports: [RouterLink],
  selector: 'app-apps-page',
  styleUrl: './apps-page.scss',
  templateUrl: './apps-page.html',
})
export class AppsPage implements OnInit, OnDestroy {
  private readonly document = inject(DOCUMENT);
  private readonly meta = inject(Meta);
  private readonly title = inject(Title);
  protected readonly locale = inject(LocaleService);
  protected readonly releases = APP_PLATFORM_RELEASES;

  ngOnInit(): void {
    const isRussian = this.locale.current === 'ru';
    const title = isRussian
      ? 'Приложения OMA VERSTAS — macOS, Windows, iPhone и Android'
      : 'OMA VERSTAS apps — macOS, Windows, iPhone and Android';
    const description = isRussian
      ? 'Бесплатный веб-каталог и анонс приложения для macOS и Windows. Ведите коллекцию без интернета. Одна покупка для обеих платформ.'
      : 'Explore the free web catalogue and upcoming offline apps for macOS and Windows. One purchase covers both platforms.';
    const canonical = `https://omaverstas.com/${this.locale.current}/apps`;
    const image = 'https://omaverstas.com/brand/oma-verstas-social-preview.png';

    this.title.setTitle(title);
    this.updateMeta('name', 'description', description);
    this.updateMeta('property', 'og:title', title);
    this.updateMeta('property', 'og:description', description);
    this.updateMeta('property', 'og:url', canonical);
    this.updateMeta('property', 'og:image', image);
    this.updateMeta('name', 'twitter:title', title);
    this.updateMeta('name', 'twitter:description', description);
    this.updateMeta('name', 'twitter:image', image);
    this.canonicalLink().href = canonical;
  }

  ngOnDestroy(): void {
    const isRussian = this.locale.current === 'ru';
    const title = isRussian
      ? 'OMA VERSTAS — Каталог масштабных моделей автомобилей'
      : 'OMA VERSTAS — Scale Model Car Catalogue';
    const description = isRussian
      ? 'Независимый каталог масштабных моделей автомобилей. Изучайте производителей, серии и модели и сохраняйте понравившееся в избранное.'
      : 'An independent catalogue of scale model cars. Explore manufacturers, series and models, and save your favourites.';
    const canonical = `https://omaverstas.com/${this.locale.current}/`;
    this.title.setTitle(title);
    this.updateMeta('name', 'description', description);
    this.updateMeta('property', 'og:title', title);
    this.updateMeta('property', 'og:description', description);
    this.updateMeta('property', 'og:url', canonical);
    this.updateMeta('name', 'twitter:title', title);
    this.updateMeta('name', 'twitter:description', description);
    this.canonicalLink().href = canonical;
  }

  protected hasPublicAction(release: AppPlatformRelease): boolean {
    return release.status === 'available' && Boolean(release.publicUrl);
  }

  private updateMeta(attribute: 'name' | 'property', key: string, content: string): void {
    this.meta.updateTag({ [attribute]: key, content }, `${attribute}='${key}'`);
  }

  private canonicalLink(): HTMLLinkElement {
    let link = this.document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!link) {
      link = this.document.createElement('link');
      link.rel = 'canonical';
      this.document.head.append(link);
    }
    return link;
  }
}
