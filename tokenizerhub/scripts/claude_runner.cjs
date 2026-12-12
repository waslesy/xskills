// JSON-lines bridge; all tokenization is local.
require('../vendor/ai-tokenizer/claude-engine.js');
const readline = require('node:readline');
const reader = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
reader.on('line', line => {
  try {
    const {text, tokenizer_id} = JSON.parse(line);
    console.log(JSON.stringify({token_count: TokenizerHubClaude.count(text, tokenizer_id)}));
  } catch (error) { console.log(JSON.stringify({error: error.message})); }
});
