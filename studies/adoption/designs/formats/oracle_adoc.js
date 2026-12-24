const A=require(process.argv[2]+'/node_modules/@asciidoctor/core')();const fs=require('fs');
const lg=A.MemoryLogger?A.MemoryLogger.create():null; if(lg)A.LoggerManager.setLogger(lg);
for(const f of process.argv.slice(3)){const s=fs.readFileSync(f,'utf8');
 const d=A.load(s,{safe:'secure',sourcemap:true,attributes:{}});const out={f,title:d.getDocumentTitle?d.getDocumentTitle():null,heads:[],lit:[]};
 (function w(n){for(const b of n.getBlocks?n.getBlocks():[]){if(Array.isArray(b)){for(const x of b.flat(3))if(x&&x.getBlocks)w(x);continue}
  const c=b.getContext&&b.getContext();if(c==='section')out.heads.push([b.getLineNumber(),b.getLevel()+1,b.getTitle(),b.getId()]);
  if(['listing','literal','pass','stem'].includes(c))out.lit.push([b.getLineNumber(),(b.getSourceLines()||[]).length]);
  if(b.getBlocks)w(b)}})(d);console.log(JSON.stringify(out));}
