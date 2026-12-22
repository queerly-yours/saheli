import { JsonPipe, NgClass, NgStyle, NgTemplateOutlet } from '@angular/common';
import { Component, DestroyRef, effect, inject, Input, OnChanges } from '@angular/core';
import { LanguageService } from '../../services/language/language.service';
import { ContentService } from '../../services/content/content.service';
import { contentElement, r2FetchArticleImgURL } from '../../utils/constants';
import { PopoverDirective } from '../../services/directives/popover/popover.directive';
import { LightboxComponent } from '../shared/lightbox/lightbox.component';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ArticleLinksPipe } from '../../utils/article-links.pipe';
import { CapitalizePipe } from '../../services/pipes/capitalize/capitalize.pipe';
import { ArticleCitationsComponent } from './article-citations.component';

@Component({
  selector: 'app-article',
  imports: [NgClass, NgTemplateOutlet, PopoverDirective, LightboxComponent, ArticleLinksPipe, CapitalizePipe, ArticleCitationsComponent],
  templateUrl: './article.component.html',
  styleUrl: './article.component.scss'
})
export class ArticleComponent implements OnChanges {

  @Input() articleId!: string;
  private destroyRef = inject(DestroyRef);
  currentLang = 'en';
  private articleData: any;
  get articleContent(): any[] | null {
    return this.articleData?.sectionsByLanguage?.[this.currentLang]
      ?? this.articleData?.sections
      ?? null;
  }
  elements = contentElement;
  readonly boxVariantClasses: Record<string, string> = {
    manifesto: 'newsletter-manifesto',
    poem: 'newsletter-poem'
  };
  imageURL = r2FetchArticleImgURL;

  articleImageUrl(path: string | undefined): string {
    if (!path) return '';
    if (path.startsWith('/assets/article-images/')) return path;
    if (/^https?:\/\//i.test(path)) return path;
    return `${this.imageURL}${this.articleId}/${path.replace(/^\/+/, '')}`;
  }

  imageRows(images: any[]): any[][] {
    const rows: any[][] = [];
    for (let i = 0; i < images.length; i += 2) rows.push(images.slice(i, i + 2));
    return rows;
  }

  setImageAspectRatio(item: any, event: Event): void {
    const image = event.target as HTMLImageElement;
    if (image.naturalHeight > 0) {
      item.imageAspectRatio = image.naturalWidth / image.naturalHeight;
    }
  }

  modalOpen: boolean = false;
  modalData!: any;


  constructor(private languageService: LanguageService, private contentService: ContentService) {
    effect(() => {
      this.currentLang = this.languageService.lang();
    });
  }

  ngOnChanges(): void {
    this.contentService.getArticleContent(this.articleId).pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe({
      next: (data) => {
        this.articleData = data;
      },
      error: (err) => {
        this.articleData = null;
      }
    })
  }

  openLightbox(item: any) {
    const lightboxContent = item[this.currentLang];

    this.modalData = lightboxContent;

    this.modalOpen = true;
  }

  closeLightbox() {
    this.modalOpen = false;
  }
}
