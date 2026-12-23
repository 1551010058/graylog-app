// node test_call_tree.cjs — exercise the same tree functions as the embedded UI.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname,'graylog_app','gl-explorer.js'),'utf8');
const context = {};
vm.runInNewContext(source.slice(source.indexOf('function preferTree('),source.indexOf('function treeLabel(')), context);
function build(...logs) {
  const t = {logs, id:'bus', entry:logs.find(x=>x.root)};
  context.buildCallTree(t);
  context.cur = t;
  return t;
}
function depths(t) {
  return Array.from(context.callRows(t.logs.map((x,i)=>[x,i])), ([x])=>x.depth);
}
function call(sv,span,parent,start,ms,url='POST /demo') {
  return {sv,span,parent,start,ms,k:(start+ms)/1000,api:{URL:url}};
}
const pos = {...call('POS','a','',0,2060),root:true};
const inventory = call('Inventory','b','a',40,310);
const pricing = call('Pricing','c','a',410,690);
const rule = call('Rule Engine','d','c',510,490);
const promo = call('Promotion','e','a',1120,175);
const cache = call('InCache','f','a',1720,11);
const t = build(rule,cache,pricing,pos,promo,{m:'raw log'},inventory);
assert.deepEqual(depths(t),[0,1,1,2,1,1]);
assert.equal(t.estimated,0);
assert.equal(rule.caller,pricing);
pricing.folded=true;
assert.deepEqual(depths(t),[0,1,1,1,1]);
pricing.folded=false;
assert.equal(context.preferTree(build(rule,pricing)),true);
assert.equal(build(pos,pricing,{...pricing},rule).unlinked,1);
assert.equal(rule.caller,null);
build(pos,{...pricing,trace:'other'},rule);
assert.equal(rule.caller,null);
const cycle=build(call('a','p','q',0,5),call('b','q','p',0,2));
assert.deepEqual(depths(cycle),[0,0]);
const root={...call('bus','','',0,376),root:true};
const client=call('bus','','',1,375,'POST /som/api/search?x=1');
const server=call('som','','',27,363,'POST /api/search');
const som=build(server,root,client);
assert.deepEqual(depths(som),[0,1,2]);
assert.equal(som.estimated,2);
assert.equal(server.caller,client);
for(const other of [{...client},{...server}]) {
  build(root,client,server,other);
  assert.equal(server.caller,null);
}
for(const variant of [{role:'CLIENT'},{api:{URL:'GET /api/search'}},{parent:'missing'},{k:1,start:637}]) {
  const x={...server,...variant};
  build(root,client,x);
  assert.equal(x.caller,null);
}
const parallel=call('bus','','',10,230);
build(root,client,parallel);
assert.equal(parallel.caller,root);
// Log thật không có span: xếp cấp theo chiều request (in = log ở phía nhận), đường dẫn đích và thời gian.
{
  const on=(x)=>({...x,in:true});
  const web={...on(call('web','','',0,300,'POST /web/api/pending')),root:true};
  const permit=call('web','','',1,100,'POST /permit/api/load');
  const list=on(call('engine','','',200,0,'POST /engine/api/lists'));
  const mine=on(call('engine','','',210,60,'POST /engine/api/me'));
  const store=call('engine','','',235,33,'GET http://cache.demo/api/key');
  const slow=on(call('engine','','',205,80,'POST /engine/api/parallel'));
  assert.deepEqual(depths(build(web,permit,list,mine,store)),[0,1,1,1,2]);
  build(web,mine,slow);
  assert.equal(mine.caller,web);assert.equal(slow.caller,web);   // gọi song song: không lồng vào nhau
  const out=call('pos','','',0,124,'POST http://demo/engine/api/resolve');
  const engine=on(call('engine','','',3,115,'POST /api/resolve'));
  const ruleOut=call('engine','','',36,85,'POST http://demo/rule/api/run');   // ghi log trễ 3 ms so với API cha
  const ruleIn=on(call('rule','','',122,11,'POST /api/run'));                 // đồng hồ máy rule lệch
  assert.deepEqual(depths(build(out,engine,ruleOut,ruleIn)),[0,1,2,3]);
}
// Thời gian riêng: 221 ms = POS 1 + đường truyền 12 + SOM 208; con chạy song song chỉ trừ một lần.
{
  const pos={...call('pos','','',0,221,'POST /pos/api/pos/quotation'),root:true,in:true};
  const out=call('pos','','',1,220,'POST http://demo/som/api/search');
  const som={...call('som','','',6,208,'POST /som/api/search'),in:true};
  const t=build(pos,out,som);
  assert.deepEqual([pos,out,som].map(x=>[context.ownLabel(x),x.own]),[['tự xử lý',1],['đường truyền',12],['tự xử lý',208]]);
  assert.equal(t.hot,som);
  build(pos,call('pos','','',10,100,'POST http://demo/a/api/x'),call('pos','','',50,100,'POST http://demo/b/api/y'));
  assert.equal(pos.own,81);
}
{
  // định dạng log: JSON nằm sau nhãn, JSON lồng trong chuỗi, số dài không bị làm tròn, chuỗi quá dài chỉ rút gọn khi hiện
  const ui=fs.readFileSync(path.join(__dirname,'graylog_app','gl-ui.py'),'utf8'),f={};
  vm.runInNewContext(ui.slice(ui.indexOf('const precisionRisk='),ui.indexOf('function code(s)')).replace(/^const (\w+)=/gm,'$1='),f);
  const inner=JSON.stringify({extra:{response:'(return) a.b.ResponseEntity: [{"id":12345678901234567890,"note":"x: [1"}]',
    params:'(request) java.lang.String : ["A"]\n\r(request) java.lang.String : ["B"]\n\r(request) a.b.User : []',remote:'HTTP 200 {\n "ok": true\n}'}});
  const text=f.dj(JSON.stringify({payload:inner}));
  assert.match(text,/"id": 12345678901234567890,/);
  const extra=JSON.parse(text).payload.extra;
  assert.equal(extra.response['(return) a.b.ResponseEntity'][0].note,'x: [1');
  assert.deepEqual(extra.params,{'(request) java.lang.String':['A'],'(request) java.lang.String #2':['B'],'(request) a.b.User':[]});
  assert.deepEqual(extra.remote,{'HTTP 200':{ok:true}});
  for(const plain of ['retry [3]','OrderDto: {id=1}','a: [1]\nxong','12345678901234567890',''])assert.equal(f.dj(plain),plain);
  assert.equal(f.djt('{"a":[1,'),'{\n  "a": [\n    1,\n    ');
  const long=f.dj(JSON.stringify({html:'<p>'.repeat(2000),b:1}));
  assert(f.brief(long).length<1200 && f.brief(long).includes('"b": 1'));
}
{
  // nhận ra ID trong thứ vừa dán
  const ui=fs.readFileSync(path.join(__dirname,'graylog_app','gl-ui.py'),'utf8'),f={};
  const start=ui.indexOf('function spotIds(');
  vm.runInNewContext(ui.slice(start,ui.indexOf('function idHint(',start)),f);
  const spot=text=>Array.from(f.spotIds(text),x=>x.act+' '+x.id);
  const hex='0123456789abcdef0123456789abcdef', guid='01234567-89ab-cdef-0123-456789abcdef', other='ffffffff-89ab-cdef-0123-456789abcdef', code='QT-DEMO-2612-00005';
  for(const text of [hex,`"${guid}"`,`trace_id:${hex}`,`Lỗi rồi em ơi, Trace: ${hex}, xem giúp`,`{"requestId":"${hex}"}`])
    assert.equal(spot(text).length,1,text);
  assert.deepEqual(spot(`curl 'https://demo.invalid/api' -H 'x-device-id: ${other}' -H 'X-Request-ID: ${hex}' --data '{"a":1}'`),['process '+hex]);
  assert.deepEqual(spot(`traceparent: 00-${hex}-0123456789abcdef-01`),['process '+hex]);
  assert.deepEqual(spot(`Báo giá ${code} bị lỗi, request id = ${guid}`),['process '+guid,'search '+code]);
  assert.deepEqual(spot(`curl https://demo.invalid/api/quotation/${code}/send`),['search '+code]);
  // tìm bình thường: đúng một mã, cú pháp Graylog, link log, từ khoá, ngày giờ, tên service, chuỗi hex dài hơn
  for(const text of ['',code,`"${code}"`,`level:3 AND trace_id:"${hex}"`,`url_path:"/api/${guid}"`,`https://demo.invalid/messages/graylog_1/${guid}`,'connection reset','2026-12-23T10:36:02','order-service',hex+'00'])
    assert.deepEqual(spot(text),[],text);
}
console.log('Call tree OK');
