const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const ts = require('typescript');

const source = fs.readFileSync('src/app/services/pipes/capitalize/capitalize.pipe.ts', 'utf8');
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, experimentalDecorators: true }
}).outputText;
const sandbox = { exports: {}, require: () => ({ Pipe: () => component => component }) };
vm.runInNewContext(compiled, sandbox);
const pipe = new sandbox.exports.CapitalizePipe();

for (const [input, expected] of [
  ['‘DILLI CHUPPI TODO’', '‘Dilli Chuppi Todo’'],
  ['“BREAKING SILENCES”', '“Breaking Silences”'],
  ['(WOMEN’S RIGHTS)', '(Women’s Rights)'],
  ['10th INTERNATIONAL MEET (IWHM)', '10th International Meet (IWHM)'],
  ['#WomenOfTheWorldStandWithKashmir', '#WomenOfTheWorldStandWithKashmir'],
  ['#metoo in Kashmir', '#metoo in Kashmir'],
  ['महिला अधिकार', 'महिला अधिकार']
]) assert.equal(pipe.transform(input), expected);

const catalogueSource = fs.readFileSync('src/app/utils/all-articles-summary.ts', 'utf8');
const catalogue = JSON.parse(catalogueSource.split('export const articlesSummary: articleList[] = ')[1].trim().replace(/;$/, ''));
for (const article of catalogue) {
  const title = article.title.en;
  // Hashtags retain their original campaign spelling, including intentional lowercase.
  if (title.startsWith('#')) continue;
  assert.ok(!/^[^\p{L}\p{N}]*[a-z]/u.test(pipe.transform(title)), article.id);
}
console.log(`Passed capitalization regression checks and ${catalogue.length} catalogue titles (hashtags preserved).`);
console.log('Article1: ' + pipe.transform(catalogue.find(a => a.id === 'Article1').title.en));
