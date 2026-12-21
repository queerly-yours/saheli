import { Pipe, PipeTransform } from '@angular/core';

@Pipe({
  name: 'customCapitalize'
})
export class CapitalizePipe implements PipeTransform {

  allLowerCase = ['a', 'an', 'of', 'to', 'the', 'on', 'in', 'and', 'from', 'its', 'by', 'at', 'for', 'is', 'was', 'with', 'it', 'it\'s'];
  allupperCase = ['FAOW', 'AMU', 'NET-EN', 'UCC', 'UAPA', 'IIJ', 'IIJ.', 'DAVSS', 'AFSPA', 'NPR-CAA-NRC', 'WSS', 'KG', 'NGO', 'IAWS', 'EP', 'HPV', 'CAA-NRC-NPR'];
  sentenceEndPunctuations = ['.', '?', '!', '-']

  transform(value: string | undefined, exceptionWords: string[] = []): string {
    return this.transformvalue(value ?? '', exceptionWords);
  }

  transformvalue(value: string, exceptionWords: string[] = []) {
    const splittedValue = value.split(' ');
    const transformedValues: string[] = [];
    splittedValue.forEach((word, index) => {
      if (exceptionWords.includes(word)) {
        transformedValues.push(word);
        return;
      }
      if (index === 0) {
        this.allupperCase.includes(word.toUpperCase()) ? transformedValues.push(word.toUpperCase()) : transformedValues.push(this.capitalizeValue(word));
      } else {
        if (this.allupperCase.includes(word.toUpperCase())) transformedValues.push(word.toUpperCase());
        else if (this.allLowerCase.includes(word.toLowerCase().replace(/’/g, "'"))) {
          if (!this.sentenceEndPunctuations.includes(splittedValue[index - 1].charAt(splittedValue[index - 1].length - 1)))
            transformedValues.push(word.toLowerCase());
          else transformedValues.push(this.capitalizeValue(word));
        }
        else transformedValues.push(this.capitalizeValue(word));
      }
    });

    return transformedValues.join(' ');
  }

  capitalizeValue(value: string) {
    if (value.startsWith('#')) return value;
    const acronym = value.replace(/^[^a-zA-Z]+|[^a-zA-Z]+$/g, '');
    const preserved = [...this.allupperCase, 'IWHM', 'NGOs', 'NGO', 'UN', 'CEDAW', 'BJP', 'CPI', 'CPM', 'AIIMS', 'LGBT', 'LGBTQ', 'LGBTQI', 'HIV', 'AIDS', 'RTI', 'PIL', 'IPC', 'PCPNDT', 'NFIW', 'AIDWA', 'NRC', 'CAA', 'NPR', 'IWD', 'WHO', 'ICMR', 'DNA', 'USA', 'UK', 'MP'];
    const match = preserved.find(item => item.toLowerCase() === acronym.toLowerCase());
    if (match) return value.replace(acronym, match);
    // Quotes and brackets are prefixes, not the first letter of the word.
    // Stop at numbers so ordinal titles such as "10th" remain unchanged.
    return value.toLowerCase().replace(
      /^([^\p{L}\p{N}]*)(\p{L})/u,
      (_, prefix: string, letter: string) => prefix + letter.toUpperCase()
    );
  }

}
