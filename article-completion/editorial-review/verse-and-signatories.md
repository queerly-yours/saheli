# Bilingual verse and signatory review

Reviewed the English and Hindi branches of 513 numbered article files. The catalogue contains 514 entries. Article446 has no article JSON. The unused Article331 copy was excluded.

57 JSON files changed. The shared styling covers 73 verse sections in 35 articles, including boxed songs, chants and one two-column translation. Counts include the English and Hindi versions separately. Articles 7 and 471 already used the shared verse layout.

Verse is italic with 1.8 line spacing. Signatory paragraphs and list entries use the same leading without paragraph-sized gaps. Credits are upright, left-aligned and start with a hyphen. The 111 credits include sources and testimony bylines. Interview questions and ordinary quotations in Articles 81, 102, 109 and 271 were removed from the author category.

## Article9

Both versions contain a four-line Faiz excerpt and a separate credit following the opening paragraph. The song has 20 lines in six stanzas. Three Hindi refrains were separated from the preceding lines. The existing placard image follows the excerpt. The photo of the singers follows the complete song. It was extracted from page 9 of the [newsletter](https://drive.google.com/file/d/1BqPYgo5-s6tehWPTC2buBNBWq6F1HgsF/view) and is bundled under src/assets/article-images/Article9/2.jpg. The [Hindi Word source](https://docs.google.com/document/d/1alWrlhnd5FZw_rnpp-IiJYZHr3ysAfGx/edit) was used for the lyric boundaries.

## Coverage and exceptions

The review used existing markup, short-line patterns, repeated refrains, source cues, and manual review of candidate passages. It was not a page-by-page transcription of every newsletter. A reference to a song in prose was left in prose. Only passages present in the respective language were styled.

Article465 has an English song. Its [Hindi Word file](https://docs.google.com/document/d/11W-Cgx4yfo2vmAIuaN9qbZUqbvsTkiYZ/edit) has four rows of dashes after the introduction. No replacement lyrics were supplied.

## Checks

The production build passed with a component stylesheet warning at 11.81 kB against a 10 kB warning threshold. Verse, link, capitalization and list tests passed. The original image URLs were retained. Visible text was compared with the previous files ignoring whitespace, commas and dash formatting. Article9 moves the excerpt and Article169 moves an author name. The source wording was preserved.

Local Chromium checks covered 94 language versions with verse, credits or signatories. English pages were checked at 1280 px and Hindi pages at 390 px. Focused checks also covered Article4 at the reverse widths. Remote images were excluded from the local rendering checks. The bundled Article9 photo loaded in both languages.

## Article breakdown

V counts verse sections, C counts author or source credits, and S identifies signatory formatting. A blank entry means no matching section. The table also includes corrected quotation markup.

| Article | English | Hindi | JSON changed |
|---|---|---|---|
| Article4 | 1V · 1C | 1V · 1C | Yes |
| Article5 | S | S | Yes |
| Article7 | 1V | 1V | No |
| Article8 | 1V | 1V | Yes |
| Article9 | 2V · 1C | 2V · 1C | Yes |
| Article11 |  | 1V · 1C | Yes |
| Article15 | S | S | Yes |
| Article23 | S | S | Yes |
| Article36 | 1V · 1C | 1V · 1C | Yes |
| Article47 |  | 1V | Yes |
| Article60 |  | 1V | Yes |
| Article62 | 1V · S |  | Yes |
| Article81 | Quotation markup |  | Yes |
| Article88 | S | S | Yes |
| Article102 | Quotation markup |  | Yes |
| Article106 | S | S | Yes |
| Article109 | Quotation markup |  | Yes |
| Article122 | 1V | 1V | Yes |
| Article128 | S | S | Yes |
| Article131 |  | 1V | Yes |
| Article139 | S |  | Yes |
| Article146 |  | S | Yes |
| Article159 | S | S | Yes |
| Article169 | 3V · 14C | 3V · 17C | Yes |
| Article223 | S | S | Yes |
| Article224 | 1V · 1C | 1V · 1C | Yes |
| Article245 |  | 1V | Yes |
| Article250 |  | 2V · 4C | Yes |
| Article251 |  | 2V · 4C | Yes |
| Article269 | S | S | Yes |
| Article271 | Quotation markup |  | Yes |
| Article280 | S | S | Yes |
| Article284 | S | 1V · S | Yes |
| Article289 | 2V | 2V | Yes |
| Article295 | S | S | Yes |
| Article299 | 2V · 1C | 1V · 1C | Yes |
| Article303 | 1V · 1C | 1V · 1C | Yes |
| Article325 | 1V | 1V | Yes |
| Article326 |  | 1V | Yes |
| Article331 | 1V | 1V | Yes |
| Article335 | S | S | Yes |
| Article336 | 1V | 1V | Yes |
| Article350 | S | S | Yes |
| Article366 | 1V · 1C | 1V · 1C | Yes |
| Article386 | 1V | 1V | Yes |
| Article404 | 2V | 5V | Yes |
| Article424 | S | S | Yes |
| Article447 | 1V · 1C |  | Yes |
| Article451 | 1V · 1C |  | Yes |
| Article452 | S | S | Yes |
| Article453 | 1V · 1C | 1V | Yes |
| Article454 | 11C | 11C | Yes |
| Article465 | 1V |  | Yes |
| Article471 | 1V | 1V | No |
| Article473 |  | 1V | Yes |
| Article474 |  | 1V | Yes |
| Article488 | 16C | 16C | Yes |
| Article502 | 2V | 2V | Yes |
| Article512 | S | S | Yes |
