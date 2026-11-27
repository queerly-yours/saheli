const fs = require('node:fs');
const assert = require('node:assert/strict');
const ts = require('typescript');
const vm = require('node:vm');
const source = fs.readFileSync('src/app/utils/article-links.ts', 'utf8');
const compiled = ts.transpileModule(source, {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const scope = {exports:{}};
vm.runInNewContext(compiled, scope);
const linkify = scope.exports.linkifyArticleText;
assert.match(linkify('देखें https://example.org/page।'), /href="https:\/\/example.org\/page"/);
assert.match(linkify('www.example.org, email: saheliwomen@gmail.com'), /href="https:\/\/www.example.org"/);
assert.match(linkify('saheliwomen@gmail.com'), /href="mailto:saheliwomen@gmail.com"/);
assert.match(linkify('(https://example.org/test),'), /test<\/a>\),$/);
assert.match(linkify('https://example.org/wiki/Test_(item).'), /href="https:\/\/example.org\/wiki\/Test_\(item\)"/);
assert.match(linkify('https://example.org/?a=1&b=2'), /a=1&amp;b=2/);
assert.equal(linkify('<script>alert(1)</script>'), '&lt;script&gt;alert(1)&lt;/script&gt;');
assert.equal(linkify('javascript:alert(1)'), 'javascript:alert(1)');
assert.equal(linkify(null), '');
let linkedStrings = 0;
function scan(value) {
  if (Array.isArray(value)) value.forEach(scan);
  else if (value && typeof value === 'object') {
    for (const [key, text] of Object.entries(value)) {
      if (typeof text === 'string' && ['en','hi','text','content'].includes(key) && /https?:\/\/|www\.|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/i.test(text)) {
        const rendered = linkify(text);
        assert.match(rendered, /<a class="article-content-link" href="(?:https?:|mailto:)/);
        assert(!/href="(?:javascript|data):/i.test(rendered));
        linkedStrings++;
      }
      scan(text);
    }
  }
}
for (const name of fs.readdirSync('src/assets/content/article-content').filter(n=>/^Article\d+\.json$/.test(n))) {
  scan(JSON.parse(fs.readFileSync('src/assets/content/article-content/'+name, 'utf8')));
}
console.log(`Link tests passed, including ${linkedStrings} article text values containing URLs/email addresses.`);
