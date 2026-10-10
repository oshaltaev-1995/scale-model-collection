import { provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { CommunityPost } from '../core/community.service';
import { CommunityPostCard } from './community-post-card';

function post(): CommunityPost {
  return {
    id: 'post-a',
    author: { state: 'active', handle: 'collector', display_name: 'Collector' },
    body: 'A plain-text collector note.',
    audience: 'public',
    created_at: '2026-10-09T12:00:00Z',
    updated_at: '2026-10-09T12:00:00Z',
    edited_at: null,
    linked_objects: [
      {
        kind: 'catalogue_item',
        role: 'subject',
        state: 'available',
        title: 'Model reference',
        subtitle: 'Maker',
        route: '/catalogue/items/catalogue-a',
        image: null,
      },
      {
        kind: 'collection_item',
        role: 'reference',
        state: 'unavailable',
        title: null,
        subtitle: null,
        route: null,
        image: null,
      },
    ],
    media: [],
    is_owner: false,
    reaction_count: 2,
    comment_count: 1,
    viewer_reacted: false,
    viewer_saved: false,
  };
}

describe('CommunityPostCard', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CommunityPostCard],
      providers: [provideRouter([])],
    }).compileComponents();
  });

  it('renders safe structured links and a detail-free unavailable state', () => {
    const fixture = TestBed.createComponent(CommunityPostCard);
    fixture.componentRef.setInput('post', post());
    fixture.detectChanges();
    const content = fixture.nativeElement.textContent;
    expect(content).toContain('A plain-text collector note.');
    expect(content).toContain('Model reference');
    expect(content).toContain('Linked collectible unavailable');
    expect(content).not.toContain('owner_user_id');
  });

  it('uses the localized erased-author semantic without a dead profile link', () => {
    const fixture = TestBed.createComponent(CommunityPostCard);
    fixture.componentRef.setInput('post', {
      ...post(),
      author: { state: 'erased', handle: null, display_name: null },
    });
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Deleted collector');
    expect(fixture.nativeElement.querySelector('.author').tagName).toBe('SPAN');
  });

  it('keeps quiet interaction counts secondary and emits explicit actions', () => {
    const fixture = TestBed.createComponent(CommunityPostCard);
    fixture.componentRef.setInput('post', post());
    const reaction = vi.fn();
    const save = vi.fn();
    const report = vi.fn();
    fixture.componentInstance.reactionRequested.subscribe(reaction);
    fixture.componentInstance.saveRequested.subscribe(save);
    fixture.componentInstance.reportRequested.subscribe(report);
    fixture.detectChanges();
    const buttons = Array.from(
      fixture.nativeElement.querySelectorAll('.quiet-action'),
    ) as HTMLButtonElement[];
    buttons[0].click();
    buttons[2].click();
    buttons[3].click();
    expect(fixture.nativeElement.textContent).toContain('2');
    expect(fixture.nativeElement.textContent).toContain('1');
    expect(reaction).toHaveBeenCalledOnce();
    expect(save).toHaveBeenCalledOnce();
    expect(report).toHaveBeenCalledOnce();
  });
});
