import { Component, inject, Input } from '@angular/core';
import { articlesSummary } from '../../utils/all-articles-summary';
import { LanguageService } from '../../services/language/language.service';
import { NavigationService } from '../../services/navigation/navigation.service';

// Set to false to hide the temporary controls everywhere.
// To remove permanently, delete this file and its import/template usage in DetailsComponent.
export const SHOW_TEMPORARY_ARTICLE_NAVIGATION = true;

const articleIds = new Set(articlesSummary.map(article => article.id));
// This catalogue entry currently has no article-content JSON file.
const missingContentIds = new Set(['Article446']);

@Component({
  selector: 'app-temporary-article-navigation',
  standalone: true,
  template: `
    @if (enabled) {
      <nav class="temporary-article-navigation"
           [attr.aria-label]="language.lang() === 'hi' ? 'लेख संख्या से नेविगेशन' : 'Navigate by article number'">
        <button type="button" (click)="step(-1)" [disabled]="!target(-1)"
                [attr.aria-label]="language.lang() === 'hi' ? 'एक लेख पीछे' : 'Previous article number'"
                [title]="target(-1) || (language.lang() === 'hi' ? 'पिछला लेख उपलब्ध नहीं है' : 'Previous article unavailable')">−1</button>
        <span aria-live="polite">{{ articleId }}</span>
        <button type="button" (click)="step(1)" [disabled]="!target(1)"
                [attr.aria-label]="language.lang() === 'hi' ? 'एक लेख आगे' : 'Next article number'"
                [title]="target(1) || (language.lang() === 'hi' ? 'अगला लेख उपलब्ध नहीं है' : 'Next article unavailable')">+1</button>
      </nav>
    }
  `,
  styles: `
    :host { display: block; }
    .temporary-article-navigation {
      display: flex; align-items: center; justify-content: center; gap: 16px;
      width: fit-content; max-width: 100%; margin: 0 auto 20px; padding: 8px 12px;
      border: 1px solid #d6b866; border-radius: 10px; background: #fff8e6; color: #352b16;
      font: 600 15px/1.4 system-ui, sans-serif;
    }
    button {
      min-width: 44px; min-height: 44px; padding: 8px 12px; border: 1px solid #80651e;
      border-radius: 6px; background: #fff; color: #352b16; font: inherit; cursor: pointer;
    }
    button:hover:not(:disabled) { background: #f5df9d; }
    button:focus-visible { outline: 3px solid #705415; outline-offset: 3px; }
    button:disabled { opacity: .4; cursor: not-allowed; }
  `
})
export class TemporaryArticleNavigationComponent {
  @Input({ required: true }) articleId!: string;
  readonly enabled = SHOW_TEMPORARY_ARTICLE_NAVIGATION;
  readonly language = inject(LanguageService);
  private readonly navigation = inject(NavigationService);

  target(offset: -1 | 1): string | null {
    const match = /^Article(\d+)$/.exec(this.articleId ?? '');
    if (!match) return null;
    const id = `Article${Number(match[1]) + offset}`;
    return articleIds.has(id) && !missingContentIds.has(id) ? id : null;
  }

  step(offset: -1 | 1): void {
    const id = this.target(offset);
    if (id) this.navigation.toLangAwareArticle(id);
  }
}
