import { Pipe, PipeTransform } from '@angular/core';
import { linkifyArticleText } from './article-links';

@Pipe({ name: 'articleLinks', standalone: true })
export class ArticleLinksPipe implements PipeTransform {
  transform(value: unknown): string {
    return linkifyArticleText(value);
  }
}
