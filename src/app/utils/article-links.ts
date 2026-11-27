const escapeHtml = (value: string): string => value.replace(/[&<>"']/g, char =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]!));

/** Link only explicit web addresses and email addresses; never trust source HTML. */
export function linkifyArticleText(value: unknown): string {
  if (value === null || value === undefined) return '';
  const text = String(value);
  const pattern = /(?:https?:\/\/|www\.)[\t ]*[^\s<>"'“”‘’।॥]+|[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/gi;
  let result = '';
  let position = 0;
  for (const match of text.matchAll(pattern)) {
    let label = match[0].replace(/[.,;:!?]+$/, '');
    while (/[)\]}]$/.test(label)) {
      const close = label.at(-1)!;
      const open = ({ ')': '(', ']': '[', '}': '{' } as Record<string, string>)[close];
      if (label.split(close).length <= label.split(open).length) break;
      label = label.slice(0, -1);
    }
    const address = label.replace(/^(https?:\/\/|www\.)[\t ]+/i, '$1');
    const href = /^https?:\/\//i.test(address) ? address
      : /^www\./i.test(address) ? `https://${address}` : `mailto:${address}`;
    result += escapeHtml(text.slice(position, match.index));
    result += `<a class="article-content-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`;
    position = match.index! + label.length;
  }
  return result + escapeHtml(text.slice(position));
}
