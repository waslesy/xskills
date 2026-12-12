/* Local snapshot export. No provider calls or external font requests. */
(() => {
  function titleFor(text) {
    const first = text.split(/\r\n|\r|\n/).find(line => line.trim() !== '');
    if (first === undefined) return 'TokenizerHub 分词结果';
    const points = Array.from(first.trim());
    return points.slice(0, 40).join('') + (points.length > 40 ? '…' : '');
  }
  function fileName(title) {
    let name = title.replace(/[<>:"/\\|?*\u0000-\u001f\u007f]/g, '_').replace(/[. ]+$/g, '');
    if (/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)/i.test(name)) name = '_' + name;
    return name || 'TokenizerHub 分词结果';
  }
  const rowName = row => row.model_name + ' / ' + row.tokenizer_name;
  const kind = row => row.count_type === 'approximate' ? '近似' : '精确';
  const count = row => row.status === 'ready' ? String(row.token_count) : '失败：' + (row.error || '未完成');
  function cell(value) {
    return String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/\|/g, '\\|').replace(/\r\n|\r|\n/g, '<br>');
  }
  function markdown(snapshot) {
    const title = titleFor(snapshot.text);
    const tick = String.fromCharCode(96);
    const runs = snapshot.text.match(new RegExp(tick+'+', 'g')) || [];
    const fence = tick.repeat(Math.max(3, ...runs.map(s => s.length + 1)));
    return [
      '# ' + title.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/([\\`*_{}\[\]()#+.!|])/g,'\\$1'), '', '导出时间：' + snapshot.exported_at, '',
      '字符数：' + snapshot.text_length, '', '## 完整待测文本', '',
      fence + '\n' + snapshot.text + '\n' + fence, '', '## 当前展示的分词结果', '',
      '| 分词器 | 版本 | token 数 | 标记 | 误差备注 | 来源 |',
      '|---|---|---:|---|---|---|',
      ...snapshot.results.map(row => '| ' + [
        cell(rowName(row)), cell(row.version), cell(count(row)), kind(row),
        cell(row.accuracy_note || '无；使用已发布的本地分词器'),
        row.implementation_source ? '[来源](' + row.implementation_source.replace(/\)/g, '%29') + ')' : ''
      ].join(' | ') + ' |'),
      '', '计数口径：不添加固定消息开销；近似实现保留其已说明的正文边界规则。', ''
    ].join('\n');
  }
  function definition(snapshot) {
    const title = titleFor(snapshot.text);
    const body = [[
      {text:'分词器与版本', color:'#ffffff'}, {text:'tokens / 标记', color:'#ffffff'}, {text:'误差备注与来源', color:'#ffffff'}
    ]];
    for (const row of snapshot.results) {
      body.push([
        {stack:[{text:rowName(row), margin:[0,0,0,5]}, {text:row.version || '', fontSize:8}]},
        count(row) + '\n' + kind(row),
        {stack:[{text:row.accuracy_note || '无；使用已发布的本地分词器', fontSize:8.5},
          {text:'来源链接', link:row.implementation_source || '', color:'#00677d', decoration:'underline', margin:[0,5,0,0]}]}
      ]);
    }
    return {
      pageSize:'A4', pageMargins:[44,46,44,44],
      defaultStyle:{font:'NotoSansSC', fontSize:9.5, lineHeight:1.3, preserveLeadingSpaces:true, preserveTrailingSpaces:true},
      info:{title, author:'TokenizerHub', creator:'TokenizerHub', TokenizerHubSnapshot:JSON.stringify(snapshot)},
      footer:(page,pages)=>({text:page+' / '+pages, alignment:'right', fontSize:8, color:'#657178', margin:[44,14,44,0]}),
      content:[
        {text:title, fontSize:20, margin:[0,0,0,12]},
        {text:'导出时间：'+snapshot.exported_at+'\n字符数：'+snapshot.text_length, color:'#48565d', fontSize:9, margin:[0,0,0,20]},
        {text:'完整待测文本', fontSize:13, margin:[0,0,0,10]},
        {text:snapshot.text.replace(/\r\n|\r/g,'\n'), preserveLeadingSpaces:true, preserveTrailingSpaces:true,
          margin:[0,0,0,22], fontSize:9},
        {text:'当前展示的分词结果', fontSize:13, margin:[0,0,0,10]},
        {table:{headerRows:1, dontBreakRows:true, widths:[150,62,'*'], body},
          layout:{
            hLineWidth:(i,node)=>(i===0||i===node.table.body.length?0.5:0),
            vLineWidth:()=>0, hLineColor:()=>'#bdc9cd',
            fillColor:(i)=>(i===0?'#00677d':i%2===0?'#edf6f9':null),
            paddingLeft:()=>7, paddingRight:()=>7, paddingTop:()=>9, paddingBottom:()=>9
          }},
        {text:'计数口径：不添加固定消息开销；近似实现保留其已说明的正文边界规则。',
          fontSize:8, color:'#48565d', margin:[0,16,0,0]}
      ]
    };
  }
  function download(blob, name) {
    const url = URL.createObjectURL(blob), anchor = document.createElement('a');
    anchor.href = url; anchor.download = name;
    document.body.append(anchor); anchor.click(); anchor.remove();
    setTimeout(()=>URL.revokeObjectURL(url), 60000);
  }
  async function save(snapshot, format) {
    const name = fileName(titleFor(snapshot.text));
    if (format === 'md') {
      download(new Blob([markdown(snapshot)], {type:'text/markdown;charset=utf-8'}), name+'.md');
    } else {
      const blob = await new Promise((resolve,reject)=>{
        try { pdfMake.createPdf(definition(snapshot)).getBlob(resolve); } catch(error) { reject(error); }
      });
      download(blob, name+'.pdf');
    }
  }
  globalThis.TokenizerHubExport = {titleFor, fileName, markdown, definition, save};
})();
