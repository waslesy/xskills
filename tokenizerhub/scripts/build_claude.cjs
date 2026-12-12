// Bundle pinned upstream TypeScript using Node's built-in type stripper.
const fs = require('node:fs');
const path = require('node:path');
const {stripTypeScriptTypes} = require('node:module');
const root = path.resolve(__dirname, '..'), base = path.join(root, 'vendor/ai-tokenizer');
const names = ['claude_v3', 'claude_v4_7', 'claude_v4_8', 'claude_v5'];
const files = ['unicode', 'normalize', 'codec', 'vocab_v3', 'vocab_v4_7'].map(x => 'src/claude/' + x).concat(names.map(x => 'src/encoding/' + x));
let bundle = '/* Pinned coder/ai-tokenizer ctok port; see vendor/ai-tokenizer/NOTICE.md and LICENSE. */\n(() => {\nconst definitions = {}, cache = {};\n';
for (const id of files) {
  let code = stripTypeScriptTypes(fs.readFileSync(path.join(base, id + '.ts'), 'utf8'));
  const exported = [...code.matchAll(/export (?:const|let|function|class) (\w+)/g)].map(m => m[1]);
  code = code.replace(/import\s*\{([\s\S]*?)\}\s*from\s*["']([^"']+)["'];?/g,
    (_, fields, source) => 'const {' + fields + '} = require(' + JSON.stringify(path.posix.normalize(path.posix.join(path.posix.dirname(id), source))) + ');')
    .replace(/export (?=const|let|function|class)/g, '');
  bundle += 'definitions[' + JSON.stringify(id) + '] = (exports, require) => {\n' + code + '\nObject.assign(exports, {' + exported.join(',') + '});\n};\n';
}
bundle += "function require(id) { if (!cache[id]) { cache[id] = {}; definitions[id](cache[id], require); } return cache[id]; }\n";
bundle += 'const codecs = Object.fromEntries(' + JSON.stringify(names) + ".map(name => [name, require('src/encoding/' + name).codec]));\n";
bundle += "globalThis.TokenizerHubClaude = {count(text, name) { if (!codecs[name]) throw new Error('Unknown Claude tokenizer: ' + name); return codecs[name].encode(text).length; }};\n})();\n";
fs.writeFileSync(path.join(base, 'claude-engine.js'), bundle);
console.log('Claude local engine bundled:', Buffer.byteLength(bundle), 'bytes');
