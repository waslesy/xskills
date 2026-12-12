// Offline worker: pinned assets, raw-text counting, no network or chat templates.
let bundle,initialized;
const enc=new TextEncoder();
async function unpack(value,json=true){
 const bytes=Uint8Array.from(atob(value),c=>c.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
 const buffer=await new Response(stream).arrayBuffer();
 return json?JSON.parse(new TextDecoder().decode(buffer)):buffer;
}
const byteChars=(()=>{
 const codes=[];for(let i=33;i<=126;i++)codes.push(i);for(let i=161;i<=172;i++)codes.push(i);for(let i=174;i<=255;i++)codes.push(i);
 const chars=codes.slice();let n=0;for(let i=0;i<256;i++)if(!codes.includes(i)){codes.push(i);chars.push(256+n++);}
 return Object.fromEntries(codes.map((b,i)=>[b,String.fromCodePoint(chars[i])]));
})();
function normalize(text,rule){
 if(!rule)return text;
 if(rule.type==='Sequence')return rule.normalizers.reduce((t,r)=>normalize(t,r),text);
 if(rule.type==='NFC')return text.normalize('NFC');
 if(rule.type==='Replace'&&rule.pattern.String!==undefined)return text.split(rule.pattern.String).join(rule.content);
 throw new Error('不支持的 normalizer: '+rule.type);
}
class HfCounter{
 constructor(data){
  this.data=data;this.vocab=data.model.vocab;
  this.ranks=new Map(data.model.merges.map((p,i)=>[Array.isArray(p)?p.join(' '):p,i]));this.cache=new Map();
  this.rules=data.pre_tokenizer.type==='Sequence'?data.pre_tokenizer.pretokenizers:[data.pre_tokenizer];
  for(const r of this.rules)if(r.type==='Split'&&r.pattern.Regex)r.regex=OnigurumaToEs.toRegExp(r.pattern.Regex,{global:true,accuracy:'strict'});
  this.added=data.added_tokens.slice().sort((a,b)=>b.content.length-a.content.length);
  this.addedRegex=this.added.length?new RegExp(this.added.map(t=>t.content.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|'),'gu'):null;
  delete data.model.merges;
 }
 pretokenize(text){
  let parts=[text];
  for(const r of this.rules){
   if(r.type==='ByteLevel')parts=parts.map(t=>Array.from(enc.encode(t),b=>byteChars[b]).join(''));
   else if(r.type==='Split')parts=parts.flatMap(t=>{
    if(!r.regex){if(!t.includes(r.pattern.String))return [t];throw new Error('意外的字符串切分输入');}
    const output=[];let last=0;r.regex.lastIndex=0;
    for(const m of t.matchAll(r.regex)){
     if(m.index>last&&!(r.behavior==='Removed'&&r.invert))output.push(t.slice(last,m.index));
     if(r.behavior!=='Removed'||r.invert)output.push(m[0]);last=m.index+m[0].length;
    }
    if(last<t.length&&!(r.behavior==='Removed'&&r.invert))output.push(t.slice(last));return output;
   });else throw new Error('不支持的 pre-tokenizer: '+r.type);
  }return parts;
 }
 bpe(text){
  if(!text)return 0;if(this.cache.has(text))return this.cache.get(text);
  if(this.data.model.ignore_merges&&Object.hasOwn(this.vocab,text))return 1;
  const symbols=[];
  for(const char of text){
   if(Object.hasOwn(this.vocab,char))symbols.push(char);
   else if(this.data.model.byte_fallback)for(const b of enc.encode(char))symbols.push('<0x'+b.toString(16).toUpperCase().padStart(2,'0')+'>');
   else throw new Error('词表缺少字符');
  }
  const nodes=symbols.map((s,i)=>({s,prev:i-1,next:i+1<symbols.length?i+1:-1,version:0,alive:true}));
  const heap=[],less=(a,b)=>a.rank<b.rank||(a.rank===b.rank&&a.i<b.i);
  function push(item){let i=heap.length;heap.push(item);while(i){const p=(i-1)>>1;if(!less(item,heap[p]))break;heap[i]=heap[p];i=p;}heap[i]=item;}
  function pop(){const top=heap[0],end=heap.pop();if(heap.length){let i=0;while(2*i+1<heap.length){let c=2*i+1;if(c+1<heap.length&&less(heap[c+1],heap[c]))c++;if(!less(heap[c],end))break;heap[i]=heap[c];i=c;}heap[i]=end;}return top;}
  const offer=i=>{if(i<0||!nodes[i].alive||nodes[i].next<0)return;const a=nodes[i],b=nodes[a.next],rank=this.ranks.get(a.s+' '+b.s);if(rank!==undefined)push({i,j:a.next,rank,av:a.version,bv:b.version});};
  nodes.forEach((_,i)=>offer(i));let count=nodes.length;
  while(heap.length){
   const it=pop(),a=nodes[it.i],b=nodes[it.j];
   if(!a.alive||!b.alive||a.next!==it.j||a.version!==it.av||b.version!==it.bv)continue;
   a.s+=b.s;a.next=b.next;a.version++;b.alive=false;if(b.next>=0)nodes[b.next].prev=it.i;
   count--;offer(a.prev);offer(it.i);
  }
  if(this.cache.size>12000)this.cache.clear();this.cache.set(text,count);return count;
 }
 countPlain(text){return this.pretokenize(normalize(text,this.data.normalizer)).reduce((n,p)=>n+this.bpe(p),0);}
 count(text){
  if(!this.addedRegex)return this.countPlain(text);let count=0,last=0;
  for(const m of text.matchAll(this.addedRegex)){
   const t=this.added.find(t=>t.content===m[0]);
   if(t.single_word&&((m.index&&/[\p{L}\p{N}_]/u.test(text[m.index-1]))||/[\p{L}\p{N}_]/u.test(text[m.index+m[0].length]||'')))continue;
   let start=m.index,end=start+m[0].length;
   if(t.lstrip)while(start>last&&/\s/u.test(text[start-1]))start--;
   if(t.rstrip)while(end<text.length&&/\s/u.test(text[end]))end++;
   if(start<last)continue;count+=this.countPlain(text.slice(last,start))+1;last=end;
  }return count+this.countPlain(text.slice(last));
 }
}
const loaded=new Map();
async function load(id){
 if(loaded.has(id))return loaded.get(id);
 const a=bundle.assets[id];
 if(a.kind==='claude')return TokenizerHubClaude;
 if(a.kind==='alias')return load(a.target);
 const d=await unpack(a.data);
 const tok=a.kind==='hf'?new HfCounter(d):new module.exports.Tiktoken(d.ranks,{},d.pattern);
 loaded.set(id,tok);return tok;
}
let queue=Promise.resolve(),latestRequest=0;
self.onmessage=({data})=>{
 if(data.init){bundle=data.init;initialized=unpack(bundle.wasm,false).then(bytes=>WebAssembly.instantiate(bytes,{'./tiktoken_bg.js':module.exports})).then(r=>module.exports.__wbg_set_wasm(r.instance.exports));return;}
 latestRequest=data.id;
 queue=queue.then(async()=>{
  try{
   await initialized;const results=[];
   for(const s of bundle.registry.tokenizers){
    if(data.id!==latestRequest){self.postMessage({id:data.id,results:[]});return;}
    self.postMessage({id:data.id,progress:'正在离线计算 '+s.name+'…'});
    try{const t=await load(s.id),kind=bundle.assets[s.id].kind,n=kind==='claude'?t.count(data.text,s.id):['hf','alias'].includes(kind)?t.count(data.text):t.encode_ordinary(data.text).length;results.push({tokenizer_id:s.id,token_count:n,status:'ready'});}
    catch(e){results.push({tokenizer_id:s.id,status:'error',error:e.message});}
   }self.postMessage({id:data.id,results});
  }catch(e){self.postMessage({id:data.id,error:e.message});}
 });
};

