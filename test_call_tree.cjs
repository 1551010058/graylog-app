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
console.log('Call tree OK');
