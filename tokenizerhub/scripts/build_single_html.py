import base64,gzip,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.counter import TokenizerCounter
from src.registry import canonical_tokenizers,public_registry

def packed(x):
 if not isinstance(x,bytes): x=json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()
 return base64.b64encode(gzip.compress(x,mtime=0)).decode()
def safe(x): return json.dumps(x,ensure_ascii=False).replace('<','\\u003c')
def main():
 c=TokenizerCounter(ROOT,False); assets={}
 for s in canonical_tokenizers():
  if s.backend=='ctok-local':
   assets[s.id]={'kind':'claude'}
  elif s.backend=='gemma4-alias':
   assets[s.id]={'kind':'alias','target':'gemma4'}
  elif s.backend=='huggingface-tokenizers':
   p=c.hf_asset(s,s.filename or 'tokenizer.json')
   d=json.loads(p.read_text(encoding='utf-8')); d.pop('post_processor',None)
   assets[s.id]={'kind':'hf','data':packed(d)}
  else:
   t=c._load(s)
   ranks='\n'.join(base64.b64encode(k).decode()+' '+str(v) for k,v in t._mergeable_ranks.items())
   assets[s.id]={'kind':'tiktoken','data':packed({'ranks':ranks,'pattern':t._pat_str})}
 worker=(ROOT/'vendor/oniguruma-to-es/dist/index.min.js').read_text(encoding='utf-8')+'\nconst module={exports:{}};\n'+(ROOT/'vendor/tiktoken/lite/tiktoken_bg.cjs').read_text(encoding='utf-8')+'\n'+(ROOT/'vendor/ai-tokenizer/claude-engine.js').read_text(encoding='utf-8')+'\n'+(ROOT/'scripts/offline-worker.js').read_text(encoding='utf-8')
 bundle={'registry':public_registry(),'assets':assets,'wasm':packed((ROOT/'vendor/tiktoken/lite/tiktoken_bg.wasm').read_bytes())}
 logos={p.name:'data:image/svg+xml;base64,'+base64.b64encode(p.read_bytes()).decode() for p in (ROOT/'logo').glob('*.svg')}
 app=(ROOT/'web/app.js').read_text(encoding='utf-8').replace('/logo/${encodeURIComponent(item.logo)}','${OFFLINE_LOGOS[item.logo]}').replace('/logo/${encodeURIComponent(vendor.logo)}','${OFFLINE_LOGOS[vendor.logo]}').replace("fetch('/api/registry')","offlineRequest('/api/registry')").replace("fetch('/api/count',","offlineRequest('/api/count',")
 html=(ROOT/'web/index.html').read_text(encoding='utf-8').replace('<link rel="stylesheet" href="/styles.css">','<style>'+(ROOT/'web/styles.css').read_text(encoding='utf-8')+'</style>')
 boot='const OFFLINE_LOGOS='+safe(logos)+';\nconst OFFLINE_BUNDLE='+safe(bundle)+';\nconst OFFLINE_WORKER='+safe(worker)+';\n'+(ROOT/'scripts/offline-bridge.js').read_text(encoding='utf-8')
 for resource in ('/vendor/pdfmake/pdfmake.min.js','/vendor/pdfmake/fonts.js','/export.js'):
  source=(ROOT/resource.lstrip('/')) if resource.startswith('/vendor/') else (ROOT/'web'/resource.lstrip('/'))
  javascript=source.read_text(encoding='utf-8').replace('</script','<\\/script')
  html=html.replace(f'<script src="{resource}" defer></script>','<script>'+javascript+'</script>')
 html=html.replace('<script src="/app.js" defer></script>','<script>\n'+boot+'\n'+app+'\n</script>')
 html=html.replace('</head>', '<!--\n'+(ROOT/'vendor/oniguruma-to-es/LICENSE').read_text(encoding='utf-8')+'\n-->\n</head>')
 html=html.replace('</head>', '<!--\n'+(ROOT/'vendor/ai-tokenizer/LICENSE').read_text(encoding='utf-8')+'\n-->\n</head>')
 for license_file in ('vendor/pdfmake/LICENSE','vendor/pdfmake/OFL-NotoSansSC.txt'):
  html=html.replace('</head>', '<!--\n'+(ROOT/license_file).read_text(encoding='utf-8')+'\n-->\n</head>')
 html=html.replace('</head>', '<!-- Offline engine: tiktoken 1.0.22 (MIT), https://github.com/dqbd/tiktoken; oniguruma-to-es 3.1.1 (MIT), https://github.com/slevithan/oniguruma-to-es. Tokenizer sources and pinned revisions are included in OFFLINE_BUNDLE.registry. -->\n</head>')
 target=ROOT/'TokenizerHub.html';target.write_text(html,encoding='utf-8');print(f'{target.name}: {target.stat().st_size/1024/1024:.1f} MiB')
if __name__=='__main__': main()
