import { Component, Input } from '@angular/core';
import { ArticleLinksPipe } from '../../utils/article-links.pipe';

interface Citation {
  content: Record<string, string[]>;
  author: Record<string, string>;
}

@Component({
  selector: 'app-article-citations',
  imports: [ArticleLinksPipe],
  template: `
    <section [attr.lang]="lang">
      <h3>{{ lang === 'hi' ? 'एकजुटता के संदेश' : 'Messages of solidarity' }}</h3>
      @for (item of items; track $index) {
        <figure>
          <span class="quote-mark" aria-hidden="true">“</span>
          <blockquote>
            @for (paragraph of item.content[lang]; track $index) {
              <p [innerHTML]="paragraph | articleLinks"></p>
            }
          </blockquote>
          <figcaption>- {{ item.author[lang] }}</figcaption>
        </figure>
      }
    </section>
  `,
  styleUrl: './article-citations.component.scss'
})
export class ArticleCitationsComponent {
  @Input({ required: true }) items!: Citation[];
  @Input({ required: true }) lang!: string;
}
