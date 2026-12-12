import json,sys,random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.counter import TokenizerCounter
from src.registry import canonical_tokenizers
from tests.test_tokenizer_audit import AUDIT_CORPUS
c=TokenizerCounter(ROOT,False)
texts=list(AUDIT_CORPUS)+[
 '中文长段落。保留空格、标点与换行，用于验证本地计数。'*100,
 'Hello  world!\r\nSecond line.\n第三行\rEnd',
 *[' '*n+'hello'+'\n'*k for n in (0,1,2) for k in (0,1,2,3,8)],
]+['</script><script>alert(1)</script>', '<|endoftext|> <bos> <eos> [MASK] <|im_start|>', 'a\u0085b\u00a0c\u2028d', "I'M WE'RE Don't DON'T won't WON'T", 'hello '*2000]
r=random.Random(42)
chars='abcXYZ0123你好世界😀é\u0301 \t\r\n!?.,_+-<>|'
texts+=[''.join(r.choices(chars,k=r.randint(1,180))) for _ in range(50)]
from dataclasses import asdict
from scripts.verify_new_tokenizers import MATRIX
texts += list(MATRIX.values())
community=ROOT/'tests/fixtures/community'
texts += [r['text'] for r in json.loads((community/'claude-count-tokens.json').read_text(encoding='utf-8'))['cases']]
texts += [r['text'] for r in json.loads((community/'corpus.json').read_text(encoding='utf-8'))['samples']]
rows=[{'text':t,'expected':{s.id:c.count_with_tokenizer(t,s.id) for s in canonical_tokenizers()}} for t in texts]
for row in rows:
 if row['text'] in MATRIX.values(): row['results']=[asdict(r) for r in c.count_featured(row['text'])]
target=ROOT/'.cache/offline-fixtures.json'
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
print(f'{len(rows)} fixtures prepared')
