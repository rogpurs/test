const {chromium}=require('playwright');const http=require('http');const fs=require('fs');const path=require('path');
const root=__dirname;const types={'.html':'text/html','.js':'text/javascript','.stl':'application/octet-stream'};
const srv=http.createServer((q,s)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0].split('#')[0]));fs.readFile(f,(e,d)=>{if(e){s.writeHead(404);s.end();return;}s.writeHead(200,{'Content-Type':types[path.extname(f)]||'application/octet-stream'});s.end(d);});}).listen(8765,async()=>{
 const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 const out=process.argv[2];
 for(const v of ['ext','inside','explode','section']){
  const p=await b.newPage({viewport:{width:1000,height:1100},deviceScaleFactor:2});
  p.on('console',m=>console.log(v,m.text()));
  await p.goto('http://localhost:8765/index.html#'+v);
  await p.waitForFunction(()=>document.title==='done',null,{timeout:120000});
  await p.screenshot({path:path.join(out,'r30_'+v+'.png')}); await p.close(); console.log('shot',v);
 }
 await b.close(); srv.close();});
