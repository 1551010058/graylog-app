// Keep the request index separate from the selected request and the cross-stream query.
let detail=null;
const traceData=()=>detail?.data||D;
let indexMode=!D.process && D.T.length>0;
const inScope=()=>!detail?.data&&(SC.sid.length||SC.app);
function setIndex(on){
  indexMode=on;
  $('g3').classList.toggle('indexMode',on);
  $('indexBack').hidden=on||cur===ALL||(!D.process&&!D.T.length);
  const showingTrace=!on&&!!cur?.id;
  document.body.classList.toggle('showTrace',showingTrace);
  $('indexBack').textContent=detail?.logs?'← Tất cả log':D.process?'← Quay lại':'← Kết quả tìm kiếm';
  $('traceActions').hidden=!showingTrace;
  $('logTools').hidden=on||!cur;
  $('requestFilter').hidden=!on;
  $('resultTotal').hidden=!on;
  (on?$('resultTabs'):$('logTabs')).append(document.querySelector('.mdt'));
  if(!showingTrace)$('logTabs').append($('indexBack'));
  if(showingTrace){
    const line=document.querySelector('.returnLine');
    line.prepend($('indexBack'));
    line.append($('flow'),$('ma'));
    detailHeading();
  }
  const controls=showingTrace?$('extras'):document.querySelector('.hr3');
  controls.append($('fv'));
  (DSH?toolbar:controls).append($('aiResults'),$('rb'));
  (showingTrace||on?$('extras'):$('logTabs')).append($('tapp'));
  $('rc').hidden=on;
  $('index').hidden=!on;
  $('indexTitle').textContent=cur===LOOSE&&!on?'Log không có Trace ID':'Kết quả tìm kiếm';
}
function statusClass(t){
  const http=Number(t.entry?.http);
  if(['ERROR','BUSINESS_ERROR'].includes(t.st)||http>=400)return 'bad';
  if(t.st==='SUCCESS'||(http>=200&&http<300))return 'ok';
  return 'unk';
}
function statusLabel(t){
  if(!t.entry)return '<span class="bd warn">'+(t.name==='Nhiều API đầu vào'?'Nhiều đầu vào':'Thiếu log đầu vào')+'</span>';
  const http=t.entry.http;
  const failure=['ERROR','BUSINESS_ERROR'].includes(t.st);
  const style=statusClass(t);
  const label=[http==='200'?'200 OK':http,!http||failure?t.st:''].filter(Boolean).join(' · ');
  return '<span class="bd '+style+'">'+esc(label||'Chưa rõ')+'</span>';
}
function durationOf(t){return t.entry?.ms??null}
function resultRows(items,total,maxMs){
  $('resultTotal').textContent=total+' request';
  $('tc').textContent=total+'/'+D.T.length+' request';
  const body=items.map(([t,i])=>{
    const ms=durationOf(t), path=t.entry?t.path:(t.svs.length===1?t.svs[0]:t.name);
    const method=path.match(/^(GET|POST|DELETE|PUT|PATCH|HEAD|OPTIONS) /);
    const api=method?('<span class="verb '+method[1]+'">'+method[1]+'</span> '+hl(path.slice(method[0].length))):hl(path);
    return `<div class=traceRow data-row="${i}">
      <time title="Bắt đầu ≈ giờ ghi log trừ thời lượng">${MD?day(t.at)+' ':''}${clock(t.at)}</time>
      <div class=traceName><button type=button data-detail="${i}" title="${esc(path)}">${api}</button>
      <button type=button class=copyTrace data-copy="${i}" title="${esc(t.id)} · Sao chép ID">${hl(short(t.id))} ${IC('copy')}</button></div>
      <div>${statusLabel(t)}${t.issue&&t.issue!='Đang lọc service'?'<small>Chưa đủ log</small>':''}</div>
      <div class=duration data-speed="${speed(ms)}" title="${ms==null?'Thiếu thời lượng':'Ngưỡng chậm ≥ '+fmtMs(dsl)}">${ms==null?'—':`<i style="--percent:${100*ms/maxMs}%"></i>${fmtMs(ms)}`}</div>
      <span title="${esc(t.svs.join(', '))}">${t.svs.length}</span>
      <span class="${t.nb?'errCount':''}">${t.nb}</span>
      <button type=button class=openTrace data-process="${i}" title="Tìm ID trên mọi dịch vụ">Xem luồng →</button></div>`;
  });
  $('tl').innerHTML=body.join('')||'<div class=emp>Không có request khớp bộ lọc. <button type=button data-clear>Đặt lại</button></div>';
}
$('tl').onclick=e=>{
  const node=e.target.closest('button,[data-row]');
  if(!node)return;
  const d=node.dataset;
  if('clear' in d){$('statusFilter').value='all';$('tq').value='';$('durationFilter').value='';tf='all';ta='';prep();rt(0);return}
  if('copy' in d)return cp(D.T[d.copy].id,node);
  const t=D.T[d.process??d.detail??d.row];
  if(t)openDetail(t,'process' in d);
};
$('durationFilter').onchange=()=>rt(0);
function showResults(){
  setIndex(!!D.T.length&&!D.process);
  lasc=1;treeView=true;timeline=!!D.process&&preferTree(D.T[0]);
  serviceOnly='';
  pick(D.T[0]||(D.L.length?LOOSE:null),1);
}
// The search owns the request list. A process lookup may replace only the
// selected trace, never the list or its filters.
function openDetail(t,full,remember=true){
  const logs=cur===ALL?{pg,li,lf,lasc,query:$('lq').value,top:$('ll').scrollTop}:null;
  detail={id:t.id,top:$('tl').scrollTop,full,logs};
  if(remember)history.pushState({trace:t.id,full},'', '#detail');
  lasc=1;treeView=true;timeline=preferTree(t);indexMode=false;
  pg=0;serviceOnly='';
  pick(t,timeline?1:0);
  $('indexBack').focus({preventScroll:true});
  if(full)loadFlow();
  else if(t.id&&t.issue&&t.issue!=='Đang lọc service')loadScoped(t);
}
// Danh sách chỉ tải các log mới nhất. Mở một request thì lấy đủ log của nó trong đúng các dịch vụ đang chọn.
async function loadScoped(t){
  const view=detail;
  try{
    const body=new URLSearchParams(new FormData(af));
    body.set('q',t.id);body.set('act','process');body.set('auto','1');body.set('scoped','1');
    const found=(await fetchData(body)).T.find(x=>x.id===t.id);
    if(!found)return;
    prepareTrace(found);
    Object.assign(t,found);
    if(detail===view&&!view.full&&cur===t){timeline=preferTree(t);pick(t,timeline?1:0)}
  }catch(err){}   // lỗi mạng: giữ log đã có, nhãn "Mới tải …" vẫn hiện
}
async function loadFlow(){
  if(!detail||detail.pending)return;
  const view=detail;
  view.pending=new AbortController();
  view.full=true;
  history.replaceState({...history.state,full:true},'');
  view.error='';
  detailHeading();
  try{
    const body=new URLSearchParams(new FormData(af));
    body.set('q',view.id);body.set('act','process');body.set('auto','1');
    body.set('sid','');body.set('app','');
    const data=await fetchData(body,view.pending.signal);
    if(detail!==view)return;
    const trace=data.T.find(t=>t.id===view.id);
    if(!trace||data.process!==view.id){
      view.error='Không tìm thấy thêm log đúng ID trong khoảng đã chọn.';
      return;
    }
    prepareTrace(trace);
    view.data=data;
    serviceOnly='';pg=0;timeline=preferTree(trace);treeView=true;
    pick(trace,1);
    showNotes();
  }catch(err){
    if(detail===view)view.error='Không tải được luồng. Đang giữ dữ liệu đã có.';
  }finally{
    view.pending=null;
    if(detail===view)detailHeading();
  }
}
function detailHeading(){
  const loading=!!detail?.pending, error=detail?.error;
  const full=!!traceData().process;
  $('detailLabel').textContent=full||loading?'Chi tiết luồng':'Chi tiết request';
  $('detailStatus').textContent=error||(loading?'Đang tìm trên mọi dịch vụ…':full?'Mọi dịch vụ · '+SC.tm:'');
  $('detailStatus').classList.toggle('failed',!!error);
  $('detailStatus').classList.toggle('loading',loading);
  $('flow').hidden=loading||(!error&&full&&cur.full&&!!cur.entry);
  $('flow').textContent=error?'Thử lại':full?'Tải lại luồng':'Xem luồng →';
}
function closeDetail(){
  const view=detail;
  if(!view)return;
  detail=null;
  view.pending?.abort();
  showNotes();
  if(view.logs){
    const saved=view.logs;
    cur=ALL;timeline=false;serviceOnly='';
    pg=saved.pg;li=saved.li;lf=saved.lf;lasc=saved.lasc;
    $('lq').value=saved.query;
    rt();rh();rl();rd();
    $('ll').scrollTop=saved.top;
    return;
  }
  showResults();
  $('tl').scrollTop=view.top;
  const i=D.T.findIndex(t=>t.id===view.id);
  const row=$('tl').querySelector('[data-row="'+i+'"]');
  row?.classList.add('lastOpened');
  row?.querySelector(view.full?'.openTrace':'[data-detail]')?.focus({preventScroll:true});
}
addEventListener('popstate',e=>{
  if(detail&&!e.state?.trace)closeDetail();
  else if(!detail&&e.state?.trace){
    const t=D.T.find(t=>t.id===e.state.trace);
    if(t)openDetail(t,e.state.full,false);
  }
});
$('indexBack').onclick=()=>{
  if(detail){
    // AI iframe navigations can also add joint history entries.
    if(history.state?.trace&&!$('aiFrame'))return history.back();
    history.replaceState(null,'',location.pathname+location.search);
    return closeDetail();
  }
  if(!D.process)return showResults();
  if(history.length>1)history.back();
  else location.assign($('navSearch').href);
};
// Keep the additional search and diagnostic actions accessible in every view.
const toolbarSlot=document.querySelector('.hr3');
toolbarSlot.insertAdjacentHTML('afterend','<div id=logTabs></div>');
const menu=document.createElement('details');
menu.id='more';
menu.innerHTML='<summary aria-label="Thao tác khác" title="Lọc nhanh, thống kê và phân tích">•••</summary><div id=extras><div id=requestFilter></div><div id=logTools></div><div id=traceActions></div></div>';
$('tools').append(menu);
const newSearch=document.createElement('a');
newSearch.id='newSearch';
newSearch.href=$('navSearch').href;
newSearch.textContent='Tra cứu mới';
$('extras').prepend(newSearch);
document.querySelector('.brand').after(document.querySelector('.c0'));
$('requestFilter').append(document.querySelector('.indexControls .fi'));
$('logTools').append(document.querySelector('.tb .fi'),$('axisnote'));
$('traceActions').append($('msum'),$('proof'));
$('extras').append($('lc'),$('cnt'),document.querySelector('.up'),$('ar'));
$('statusFilter').onchange=()=>{
  const value=$('statusFilter').value;
  tf=['e','w'].includes(value)?value:'all';rt(0);
};
$('treeTab').onclick=()=>switchView('tree');
$('timeTab').onclick=()=>switchView('time');
$('listTab').onclick=()=>switchView('list');
$('otherLogs').onclick=()=>{lf='all';serviceOnly='';$('lq').value='';switchView('list')};
$('mf').append($('mr'));
$('mr').lastChild.data=' Sao chép báo cáo';
document.querySelector('.bottomLinks').append($('original'),$('around'));
$('original').textContent='Log gốc ↗';
$('dx').before($('fs'));
$('zone').textContent=Intl.DateTimeFormat().resolvedOptions().timeZone.replaceAll('_',' ')+' · UTC'+(-new Date().getTimezoneOffset()>=0?'+':'')+(-new Date().getTimezoneOffset()/60);
document.addEventListener('click',ev=>{
  if(!menu.contains(ev.target)||ev.target.closest('#extras button:not([data-keep])'))menu.open=false;
});
document.addEventListener('keydown',ev=>{if(ev.key==='Escape')menu.open=false});
if(!inScope())document.querySelector('.c1 b').textContent='Mọi dịch vụ';
else if(SC.app)document.querySelector('.c1 b').textContent=SC.app;
else{   // nhãn theo đúng thứ tự các ô đang tích trong danh sách
  const names=[...$('sl').querySelectorAll('input:checked')].map(x=>x.parentNode.textContent.trim());
  if(names.length)document.querySelector('.c1 b').textContent=names[0]+(names.length>1?' +'+(names.length-1):'');
}
const toolbar=document.querySelector('.hr2');
toolbar.insertBefore(document.querySelector('.c1'),$('sqf').nextElementSibling);
toolbar.insertBefore(document.querySelector('.c2'),document.querySelector('.c1').nextElementSibling);
$('navDash').onclick=e=>{e.preventDefault();setd(1)};
$('navSearch').onclick=e=>{
  if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
  e.preventDefault();
  if(DSH){setd(0);rt()}
};
$('index').querySelector('.tableHead').onclick=e=>{
  if(e.target.id==='sortTime'){$('durationFilter').value='';tdesc=!tdesc;rt(0)}
};
function emptyState(){
  if($('serr')){
    $('ll').innerHTML='<div class="emp emptyResult"><h3>Chưa tải được dữ liệu</h3><button id=retryFetch>Thử lại</button></div>';
    $('retryFetch').onclick=()=>post(D.q,D.process?'process':'search');
    return;
  }
  const valid=/^[A-Za-z0-9._:-]{1,128}$/.test(D.q);
  $('ll').innerHTML='<div class="emp emptyResult"><h3>Không có log trong phạm vi này</h3>'+
    (inScope()?'Đang giới hạn theo dịch vụ. ':'')+'Thử mở rộng thời gian hoặc tìm trên mọi dịch vụ.<p>'+
    (valid?'<button class=p id=retryId>Tìm ID trên mọi dịch vụ →</button> ':'')+
    (inScope()?'<button id=retryAll>Bỏ giới hạn dịch vụ</button> ':'')+
    '<button id=retryRange>Đổi thời gian</button></p></div>';
  if($('retryId'))$('retryId').onclick=()=>post(D.q,'process');
  if($('retryAll'))$('retryAll').onclick=()=>rescope({sid:'',app:''});
  $('retryRange').onclick=()=>openp($('tpop'),$('stm'));
}
// Thu gọn khung chỉ ẩn các mốc: dòng kết luận còn đó, mở lại không phải tìm lại.
function foldSlow(x){x.shut=!x.shut;rl()}
const slowSeen=new Map();   // kết quả đã tìm, giữ tới khi tải lại trang: vào lại request thì hiện ngay
// "part=PDF pdfBytes=14983671 render=5150ms" -> từng dòng dễ đọc: đổi byte ra MB, tách hàng nghìn.
function logParams(text){
  const out=[];
  for(const [,k,v] of (text||'').matchAll(/(?:^|\s)([A-Za-z][\w.]*)=((?:(?!\s[A-Za-z][\w.]*=).)+)/gs)){
    const n=Number(v), ms=v.match(/^(\d+(?:\.\d+)?) ?ms$/);
    out.push([k,ms?fmtMs(+ms[1]):/^\d{4,15}$/.test(v)?n.toLocaleString('vi-VN')+(/bytes$/i.test(k)?' ('+(n/1048576).toLocaleString('vi-VN',{maximumFractionDigits:1})+' MB)':''):v.trim()]);
  }
  return out.length>1?out.filter(([k])=>!/^(requestId|guid)$/i.test(k)):[];
}
// Lỗi của bước khác cùng guid: đưa lý do lên trước, chỉ giữ tên file.
function briefIssue(text){
  const why=text.match(/\breason=(.+)$/s)?.[1], file=text.match(/\bsrc=(\S+)/)?.[1].split('/').slice(-2).join('/');
  return (why?why+(file?' · '+file:''):text).replace(/(\d{7,}) bytes/g,(_,n)=>Math.round(n/1048576)+' MB');
}
const slowRows=()=>[...$('ll').querySelectorAll(`.slowBox[data-of="${cur.logs.indexOf(shown.of)}"] .slowRow`)];
// Bấm một mốc: mở log của mốc đó trong khung Chi tiết bước như mọi log khác.
function showPoint(of,row){
  const p=of.points[+row.dataset.n], log=of.found[p.lk];
  if(!log)return;
  li=-1;
  $('ll').querySelectorAll('.on').forEach(el=>el.classList.remove('on'));
  row.classList.add('on');
  shown={of,n:+row.dataset.n,log:{...log,tid:p.how==='cùng Trace ID'?cur.id:log.keys[0]||'',ti:p.ms==null?log.ti:p.title,ms:p.ms??log.ms,how:p.how,
    start:log.api&&log.ms!=null?Math.round(log.k*1000)-log.ms:null}};
  rd();row.scrollIntoView({block:'nearest'});
}
// Mỗi API chậm có nút riêng trên dòng của nó; kết quả xổ ngay dưới dòng đó, mở được nhiều API cùng lúc.
async function toggleSlow(t,x){
  if(x.why&&!x.failed){foldSlow(x);return}
  x.failed=x.shut=false;
  const head=text=>`<summary class=slowHead title="Thu gọn / mở ra"><b role=status>${esc(text)}</b></summary>`;
  const show=html=>{x.why=html;if(cur===t)rl()};
  const total=Math.round(x.ms), mine=new Set([x]);
  for(const c of mine)for(const child of c.children||[])mine.add(child);   // API này và mọi API con
  const body=String(new URLSearchParams({name:af.elements.namedItem('name').value,id:t.id,from:x.start,to:x.start+total,
    skip:t.calls.filter(c=>!mine.has(c)&&c.lk).map(c=>c.lk).join()}));
  let d=slowSeen.get(body);
  if(!d){
    show(head('Đang lần theo Trace ID, mã chứng từ và guid trên mọi dịch vụ…'));
    try{
      d=await (await fetch(af.action.replace(/ask$/,'slow'),{method:'POST',body:new URLSearchParams(body)})).json();
    }catch(err){d={error:'Không kết nối được. Bấm lại Tìm chỗ chậm để thử.'}}
    if(d.error){x.failed=true;return show(head(d.error))}
    if(!d.partial)slowSeen.set(body,d);
  }
  const hot=d.points.find(p=>p.hot), found=hot&&hot.ms<total*.97;
  x.points=[...d.points,...d.errors];x.found=d.logs;
  const line=(p,n)=>`<button type=button class="slowRow${p.hot&&found?' hot':''}" data-n="${n}" title="Xem chi tiết log này"${p.ms==null?'':` style="--part:${Math.min(100,100*p.ms/total)}%"`}>
    <span class="bd ${p.ms==null?'bad':p.hot&&found?'warn':'inf'}">${p.ms==null?'Lỗi':fmtMs(p.ms)}</span>
    <span><b>${esc(p.title)}</b><small>${esc(p.sv+' · '+p.how)}</small></span></button>`;
  show(head(found?`Chậm ở ${hot.sv} · ${hot.title}: ${fmtMs(hot.ms)} / ${fmtMs(total)} (${Math.round(100*hot.ms/total)}%)`
      :'Chưa thấy đoạn nào chiếm quá nửa thời gian: service không ghi log chi tiết hơn.')
    +`<p>Các mốc lồng nhau nên không cộng lại · đã đọc ${d.read} log${d.partial?' · kết quả chưa đầy đủ':''}</p>`
    +x.points.map(line).join(''));
}
function metrics(t){
  const holder=$('metrics');
  holder.hidden=!t.id;
  if(!t.id){holder.replaceChildren();return}
  const fields=[['API chính',fmtMs(durationOf(t))]];
  if(!t.entry)fields.push(['Khoảng quan sát',t.dur?t.dur.replace(/^Khoảng quan sát /,'').replace(/\d+(?= ms)/,v=>Number(v).toLocaleString('vi-VN')):'—']);
  else fields.push(['Dịch vụ',t.svs.length]);
  const childErrors=t.nb-(t.entry?.lv==='e'?1:0);
  fields.push(['Log',t.logs.length],[t.entry?'Lỗi bước con':'Lỗi',childErrors,childErrors?'error':'']);
  if(!t.entry)fields.push(['Cảnh báo',t.nw,t.nw?'warn':'']);
  holder.innerHTML=fields.map(([title,v,c],i)=>`<div><small>${title}</small><strong${i===0?' data-speed="'+speed(durationOf(t))+'"':''} class="${c||''}">${esc(v)}</strong></div>`).join('');
}

// Risk of counting the same call twice: keep both client and server records,
// never add their durations. A missing or conflicting parent stays unresolved.
function preferTree(t){
  return !!t?.entry||!!t?.calls?.some(x=>x.caller);
}
function buildCallTree(t){
  const calls=t.logs.filter(x=>x.api), spans=new Map(), byService=new Map();
  const key=(x,id)=>JSON.stringify([x.trace||t.id,id]);
  for(const [i,x] of t.logs.entries()){
    x.logIndex=i;
    if(!x.api)continue;
    x.caller=null;x.basis='';x.children=[];
    if(x.span){
      const id=key(x,x.span);
      spans.set(id,spans.has(id)?null:x);
    }
    const parts=(x.api.URL||'').trim().split(/\s+/);
    x.verb=parts.length>1?parts[0].toUpperCase():'';
    x.route=parts.at(-1).split(/[?#]/)[0].replace(/^https?:\/\/[^/]+/i,'').replace(/\/$/,'');
    x.end=x.k?Math.round(x.k*1000):null;
    if(!byService.has(x.sv))byService.set(x.sv,[]);
    byService.get(x.sv).push(x);
  }
  // Only unique links in the same trace are authoritative.
  for(const x of calls){
    if(x.root||!x.parent||x.parent===x.span)continue;
    x.caller=spans.get(key(x,x.parent))||null;
    if(x.caller)x.basis='Parent span';
  }
  const sameTrace=(x,p)=>!x.trace||!p.trace||x.trace===p.trace;
  const hasDuration=x=>x.start!=null&&x.ms>0;
  const incoming=new Set(t.entry?[t.entry]:[]);
  for(const x of calls){
    if(x.role==='SERVER'||x.in)incoming.add(x);
    if(x.caller&&x.caller.sv!==x.sv)incoming.add(x);
  }
  // Only match a client to a server when both directions have a unique match.
  // Index by target service and path so unrelated calls never need comparing.
  const outgoing=new Map(), matches=new Map(), ambiguous=new Set();
  const routeKey=(sv,x)=>JSON.stringify([sv,x.verb,x.route.startsWith('/'+sv+'/')?x.route.slice(sv.length+1):x.route]);
  for(const p of calls){
    if(p.root||p.role==='SERVER'||!hasDuration(p)||!p.route||!p.verb||p.verb==='API')continue;
    const host=p.api.URL.match(/https?:\/\/([^/:?#]+)(?::\d+)?\//i)?.[1];
    const target=p.route.split('/')[1];
    const sv=byService.has(target)?target:host;
    if(!sv||!byService.has(sv)||sv===p.sv)continue;
    const id=routeKey(sv,p);
    if(!outgoing.has(id))outgoing.set(id,[]);
    outgoing.get(id).push(p);
  }
  const servers=calls.filter(x=>!x.root&&x.role!=='CLIENT'&&x.sv&&hasDuration(x)&&x.route);
  const received=new Map();
  for(const x of servers){const id=routeKey(x.sv,x);received.set(id,(received.get(id)||0)+1)}
  for(const x of servers){
    const id=routeKey(x.sv,x), bucket=outgoing.get(id);
    if(!bucket)continue;
    // Một lời gọi ra và một log nhận duy nhất cho đường dẫn này: chấp nhận đồng hồ lệch nhiều hơn.
    const only=bucket.length===1&&received.get(id)===1;
    const candidates=bucket.filter(p=>{
      if(!sameTrace(x,p))return false;
      // Clocks can drift across services. Allow at most 30 ms, with overlap.
      const slack=only?100:Math.min(30,Math.ceil(p.ms*.1));
      return x.ms<=p.ms+1&&x.start>=p.start-slack&&x.end<=p.end+slack&&(only||x.start<p.end&&x.end>p.start);
    });
    if(!candidates.length)continue;
    incoming.add(x);
    for(const p of candidates){
      if(x.parent||candidates.length>1||matches.has(p))ambiguous.add(p);
      else matches.set(p,x);
    }
  }
  for(const [p,x] of matches){
    if(ambiguous.has(p))continue;
    x.caller=p;x.basis='Cùng phương thức, đường dẫn đích và khoảng thời gian';
  }
  const within=(x,p)=>{const slack=Math.max(1,Math.min(30,p.ms*.1));return p.start<=x.start+slack&&p.end>=x.end-slack};
  // Parallel child calls often overlap. Never nest siblings just because one is slower.
  for(const x of calls){
    if(x.parent||x.caller||incoming.has(x)||!x.sv||!hasDuration(x))continue;
    const candidates=byService.get(x.sv).filter(p=>incoming.has(p)&&sameTrace(x,p)&&hasDuration(p)&&
      p.ms>x.ms&&within(x,p));
    if(candidates.length===1){x.caller=candidates[0];x.basis='Cùng dịch vụ, nằm trong thời gian xử lý của API đầu vào'}
  }
  // Service nhận request mà bên gọi không ghi log: chỉ chắc là nằm dưới API đầu vào, không đoán service trung gian.
  for(const x of calls){
    if(!x.in||x.parent||x.caller||x===t.entry||!t.entry||t.entry.sv===x.sv)continue;
    if(sameTrace(x,t.entry)&&x.start!=null&&hasDuration(t.entry)&&within(x,t.entry)){   // gồm cả API 0 ms
      x.caller=t.entry;x.basis='Cùng trace, nằm trong thời gian xử lý của API đầu vào';
    }
  }
  const checked=new Set();
  for(const x of calls){
    const path=new Set();let y=x;
    while(y&&!checked.has(y)&&!path.has(y)){path.add(y);y=y.caller}
    if(y&&path.has(y)){
      let p=y;
      do{const next=p.caller;p.caller=null;p.basis='';p=next}while(p!==y);
    }
    for(const item of path)checked.add(item);
  }
  const roots=[];
  for(const x of calls){
    x.estimated=!!x.caller&&x.basis!=='Parent span';
    (x.caller?x.caller.children:roots).push(x);
  }
  roots.sort(callOrder);
  for(const x of calls)x.children.sort(callOrder);
  t.calls=calls;t.roots=roots;t.hot=null;
  for(const x of calls){
    x.own=ownTime(x);
    if(x.own>(t.hot?.own||0))t.hot=x;
  }
  t.estimated=calls.filter(x=>x.estimated).length;
  t.unlinked=roots.filter(x=>!x.root).length;
}
// Phần thời gian của riêng một API = thời lượng trừ khoảng các API con đang chạy (con chạy song song chỉ trừ một lần).
function ownTime(x){
  if(x.start==null||x.ms==null)return null;
  let busy=0,at=x.start;
  const end=x.start+x.ms;
  for(const c of x.children.filter(c=>c.start!=null&&c.ms>0).sort((a,b)=>a.start-b.start)){
    const from=Math.max(at,c.start),to=Math.min(end,c.start+c.ms);
    if(to>from){busy+=to-from;at=to}
  }
  return Math.round(x.ms-busy);
}
// Lời gọi ra ngoài: có log bên nhận thì phần dư là đường truyền, không có thì cả đoạn là chờ service kia.
function ownLabel(x){
  if(x.root||x.in||x.role==='SERVER')return 'tự xử lý';
  return x.children.length?'đường truyền':'chờ phản hồi';
}
function callOrder(a,b){return Number(!!b.root)-Number(!!a.root)||(a.start??Infinity)-(b.start??Infinity)||a.logIndex-b.logIndex}
function callRows(matched){
  const show=new Set(matched.map(([x])=>x).filter(x=>x.api));
  const stack=[],rows=[];
  const enqueue=(nodes,depth,rails)=>{
    const visible=nodes.filter(x=>show.has(x));
    for(let i=visible.length-1;i>=0;i--)stack.push([visible[i],depth,rails,i===visible.length-1]);
  };
  enqueue(show.size===cur.calls.length?cur.roots:[...show].filter(x=>!show.has(x.caller)).sort(callOrder),0,[]);
  while(stack.length){
    const [x,depth,rails,last]=stack.pop();
    x.depth=depth;x.rails=rails;x.last=last;
    x.expandable=x.children.some(c=>show.has(c));
    rows.push([x,x.logIndex]);
    if(x.expandable&&!x.folded)enqueue(x.children,depth+1,depth?[...rails,!last].slice(-5):[]);
  }
  return rows;
}
function treeLabel(x,why=''){
  const rails=x.rails.map(on=>'<span class="rail'+(on?' line':'')+'"></span>').join('');
  const elbow=x.depth?'<span class="rail elbow'+(x.last?' end':'')+'"></span>':'';
  const fold=x.expandable?`<span class=fold data-fold title="${x.folded?'Mở':'Thu gọn'} nhánh">${x.folded?'▸':'▾'}</span>`:'';
  const evidence=x.estimated?'<span class=estimate title="'+esc(x.basis)+'">≈</span>':'';
  const label=x.ti||x.route||x.sv;
  const primary=x.root?'API chính · ':'';
  const service=x.sv===label&&x.route?[x.verb,x.route].filter(Boolean).join(' '):x.sv||'Chưa rõ dịch vụ';
  const sub=x.caller&&!x.depth?'Cha · '+x.caller.ti:!x.root&&!x.caller?'Chưa rõ cha · '+service:service;
  return `<span class=svc>${rails}${elbow}${fold}<span class=serviceText><b>${evidence}${primary}${hl(label)}</b><small>${hl(sub)}${why}</small></span></span>`;
}
