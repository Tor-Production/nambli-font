// Offline DOM stub only. No browser, server or page navigation.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path'),crypto=require('node:crypto');
const folder=path.resolve(process.argv[2]||path.join(__dirname,'review'));
const manifest=JSON.parse(fs.readFileSync(path.join(folder,'change-manifest.json'),'utf8'));
const indexContext={window:{}};vm.runInNewContext(fs.readFileSync(path.join(folder,'data/index.js'),'utf8'),indexContext);
const data=indexContext.window.REVISION_INDEX;
assert.equal(JSON.stringify(data),JSON.stringify(manifest),'Packaged browser index must match the manifest exactly');
const source=fs.readFileSync(path.join(folder,'review.js'),'utf8');
const template=fs.readFileSync(path.join(folder,'Nambli-Corrected-Comparison.html'),'utf8');
class Matrix{constructor(a=1,d=1,e=0,f=0){Object.assign(this,{a,b:0,c:0,d,e,f})}inverse(){return new Matrix(1/this.a,1/this.d,-this.e/this.a,-this.f/this.d)}}
class Point{constructor(x,y){Object.assign(this,{x,y})}matrixTransform(m){return new Point(m.a*this.x+m.c*this.y+m.e,m.b*this.x+m.d*this.y+m.f)}}
class Element{
 constructor(id){Object.assign(this,{id,value:({peer:'auto',scope:'global',kind:'all',script:'all',search:'',pageSize:'48',view:'side',zoom:'100'})[id]||'',innerHTML:'',textContent:'',attrs:{},handlers:{},dataset:{},clientWidth:1400,checked:id==='guides'})}
 insertAdjacentHTML(_,s){this.innerHTML+=s}addEventListener(k,f){this.handlers[k]=f}querySelectorAll(){return []}setAttribute(k,v){this.attrs[k]=v}
 getScreenCTM(){const [x,y,w,h]=(this.attrs.viewBox||'0 0 1400 600').split(' ').map(Number),s=Math.min(1400/w,600/h);return new Matrix(s,s,(1400-w*s)/2-x*s,(600-h*s)/2-y*s)}
 setPointerCapture(){}showModal(){this.open=true}close(){this.open=false;this.handlers.close?.()}
}
const tick=()=>new Promise(setImmediate);
async function setup(mode,hash){
 const els=Object.fromEntries([...template.matchAll(/id="([^"]+)"/g)].map(x=>[x[1],new Element(x[1])]));
 const events={};const window={REVISION_INDEX:data,REVISION_GLYPHS:{},location:{hash},addEventListener:(k,f)=>events[k]=f};
 const document={title:'',body:{dataset:{mode}},getElementById:id=>els[id],createElement:()=>new Element('script'),head:{append(){throw Error('Expected preloaded fonts')}}};
 const ctx=vm.createContext({console,window,document,DOMPoint:Point});
 for(const m of data.faces.concat(data.previousCandidate?.faces||[]))vm.runInContext(fs.readFileSync(path.join(folder,'data',m.id+'.js'),'utf8'),ctx);
 vm.runInContext(source.replace(/refresh\(\);\s*\}\)\(\);\s*$/,'globalThis.TEST={cells,open,filter,zoomTo,pointerPoint,getrecords:()=>records,getcamera:()=>({...camera}),getpair:()=>pair};refresh();\n})();'),ctx);
 await tick();return {els,window,document,ctx,events};
}
(async()=>{
 const tests=[];const ok=(name,value)=>{assert(value,name);tests.push(name)};
 ok('Actual packaged index.js matches the manifest',JSON.stringify(data)===JSON.stringify(manifest));
 const latest=await setup('changed','#latest');const {els,ctx}=latest;
 ok('Hash latest selects the previous-candidate filter',els.scope.value==='latest');
 ok('Exact real latest set',ctx.TEST.getrecords().map(r=>r.key).sort().join(',')==='U+00F0,U+03AC,U+03B1');
 ok('Versioned page title',latest.document.title==='Nambli 1.006 — перевірка правок');
 for(const p of data.pairs){els.face.value=p.id;els.face.onchange();await tick();ok('Latest set in '+p.id,ctx.TEST.getrecords().length===3&&ctx.TEST.getpair().id===p.id)}

 function glyph(meta,r){const name=r.cp===null?r.glyph:meta.cmap[String(r.cp)];return latest.window.REVISION_GLYPHS[meta.id]?.[name]}
 function diff(a,b){if(!a&&!b)return 'unchanged';if(!a)return 'added';if(!b)return 'removed';return ['d','p','e','b','w','lsb','a'].some(k=>JSON.stringify(a[k])!==JSON.stringify(b[k]))?'changed':'unchanged'}
 function countsAgainst(family){const counts={changed:0,added:0,unchanged:0};for(const r of data.records.filter(r=>r.cp!==null)){const states=data.pairs.map(pair=>{const before=data.faces.find(m=>m.id===pair.before),after=family==='Previous'?data.previousCandidate.faces.find(m=>m.weight===pair.weight&&m.italic===pair.italic):data.faces.find(m=>m.id===pair.after);return diff(glyph(before,r),glyph(after,r))});counts[states.every(s=>s==='unchanged')?'unchanged':states.every(s=>s==='added')?'added':'changed']++}return counts}
 const previousCounts=countsAgainst('Previous'),currentCounts=countsAgainst('After');
 ok('Independent 1.005 counts: 507 changed, 29 added, 537 unchanged',JSON.stringify(previousCounts)===JSON.stringify({changed:507,added:29,unchanged:537}));
 ok('Independent 1.006 counts: 510 changed, 29 added, 534 unchanged',JSON.stringify(currentCounts)===JSON.stringify({changed:510,added:29,unchanged:534}));
 const recomputedLatest=data.records.filter(r=>data.pairs.some(pair=>{const pm=data.previousCandidate.faces.find(m=>m.weight===pair.weight&&m.italic===pair.italic),am=data.faces.find(m=>m.id===pair.after);return diff(glyph(pm,r),glyph(am,r))!=='unchanged'})).map(r=>r.key).sort();
 ok('Independent latest diff is exactly eth and alpha with/without tonos',recomputedLatest.join(',')==='U+00F0,U+03AC,U+03B1');
 ok('Eta and eta-tonos unchanged from 1.005',data.records.filter(r=>[0x3B7,0x3AE].includes(r.cp)).every(r=>data.pairs.every(pair=>{const pm=data.previousCandidate.faces.find(m=>m.weight===pair.weight&&m.italic===pair.italic),am=data.faces.find(m=>m.id===pair.after);return diff(glyph(pm,r),glyph(am,r))==='unchanged'})));

 const record=ctx.TEST.getrecords()[0],cells=ctx.TEST.cells(record);
 ok('Latest before switches to previous 1.005',cells[0].label==='До · 1.005'&&cells[0].m.family==='Previous');
 ok('Latest before uses actual previous glyph data',cells[0].g===latest.window.REVISION_GLYPHS[cells[0].m.id][cells[0].name]);
 ok('Latest main and inspector legends agree',els.beforeLegend.textContent==='● До: Nambli 1.005'&&els.inspectBeforeLegend.textContent==='До · 1.005');
 ok('After is versioned 1.006',cells[1].label==='Після · 1.006');
 ok('Latest annotations identify 1.005',els.grid.innerHTML.includes('Останні правки від 1.005'));
 ok('All existing scope options retained',['global','selected','added','latest','latest-selected'].every(x=>els.scope.innerHTML.includes('value="'+x+'"')));
 els.scope.value='added';els.scope.onchange();ok('Added filter unchanged',ctx.TEST.getrecords().length===data.counts.added);
 els.scope.value='selected';els.scope.onchange();ok('Selected filter unchanged',ctx.TEST.getrecords().length===data.records.filter(r=>r.faces[ctx.TEST.getpair().id].status!=='unchanged').length);
 els.scope.value='latest-selected';els.scope.onchange();ok('Latest selected filter',ctx.TEST.getrecords().length===3);
 els.scope.value='global';els.scope.onchange();ok('All original-baseline changes retained',ctx.TEST.getrecords().length===data.records.filter(r=>r.status!=='unchanged').length);
 const originalCell=ctx.TEST.cells(record)[0];ok('All changes restore actual original before data',originalCell.label==='До · 1.004'&&originalCell.m.family==='Before'&&originalCell.g===latest.window.REVISION_GLYPHS[originalCell.m.id][originalCell.name]);
 ok('Original before legend restored',els.beforeLegend.textContent==='● До: Nambli 1.004');
 latest.events.hashchange();ok('Hash-change shortcut works',els.scope.value==='latest'&&ctx.TEST.getrecords().length===3);
 const normal=await setup('changed','');ok('Default is all changes, not latest',normal.els.scope.value==='global'&&normal.ctx.TEST.getrecords().length===data.records.filter(r=>r.status!=='unchanged').length);
 const unchanged=await setup('unchanged','#latest');ok('Unchanged page remains original-baseline partition',unchanged.els.scope.value==='global'&&unchanged.ctx.TEST.getrecords().length===data.records.filter(r=>r.status==='unchanged').length&&unchanged.ctx.TEST.cells(record)[0].m.family==='Before');
 const previous=data.previousCandidate;delete data.previousCandidate;
 const legacy=await setup('changed','#latest');ok('No previous candidate keeps legacy default and filters',legacy.els.scope.value==='global'&&!legacy.els.scope.innerHTML.includes('value="latest"')&&legacy.ctx.TEST.getrecords().length===data.records.filter(r=>r.status!=='unchanged').length);
 data.previousCandidate=previous;
 ctx.TEST.open(record);els.view.value='overlay';els.view.onchange();const canvas=els.canvas,event={clientX:870,clientY:235,currentTarget:canvas,pointerId:1};
 const anchor=ctx.TEST.pointerPoint(event);ctx.TEST.zoomTo(400,anchor);const pos=anchor.matrixTransform(canvas.getScreenCTM());ok('Zoom retains pointer under letterboxing',Math.abs(pos.x-870)<1e-7&&Math.abs(pos.y-235)<1e-7);
 const before=ctx.TEST.getcamera(),scale=canvas.getScreenCTM().a;canvas.handlers.pointerdown(event);canvas.handlers.pointermove({...event,clientX:970,clientY:285});const after=ctx.TEST.getcamera();ok('Pan still follows pixels',Math.abs((before.x-after.x)*scale-100)<1e-7&&Math.abs((before.y-after.y)*scale-50)<1e-7);
 const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');const report={status:'PASS',reviewDirectory:folder,baseline:data.baseline,candidate:data.candidate,previousCandidate:data.previousCandidate.version,previousCounts,currentCounts,recomputedLatest,inputSha256:{script:sha(__filename),ui:sha(path.join(folder,'review.js')),manifest:sha(path.join(folder,'change-manifest.json')),index:sha(path.join(folder,'data/index.js'))},assertions:tests,scope:'Actual packaged final review assets, Node VM DOM stub, no browser or localhost access; not a browser layout inspection'};
 fs.writeFileSync(path.join(__dirname,'review-dom-validation.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
})().catch(e=>{console.error(e);process.exitCode=1});
