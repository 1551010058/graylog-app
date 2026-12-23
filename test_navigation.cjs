// Offline UI regression. Run with node test_navigation.cjs and Playwright Chromium installed.
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');

const pages = JSON.parse(execFileSync('python3', ['-B','-c',`
from test_process import ui, response, row, main, RID, json
ui.get_streams=lambda *a, **kw: [('POS','s1')]
ui.partners=lambda: [('demo','https://demo.invalid','demo')]
ui.usage=lambda *a, **kw: {}
ui.favs=lambda *a: []
ui.searches=lambda *a: []
def render(rows, process=''):
    ui.gl=lambda *a: response(rows)
    return ui.search_page('demo','s1','POS','','1 giờ',process,process)+ui.FIND+ui.VFT
items=[row(timestamp='2026-12-19T03:24:%02d.240Z' % (59-i),
           trace_id=RID if i==30 else 'request-demo-%03d'%i) for i in range(55)]
print(json.dumps(dict(index=render(items),detail=render([main(),row('pricing')], RID))))
`], {cwd:__dirname, maxBuffer: 4*1024*1024}));

(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    const page=await browser.newPage({offline:true,viewport:{width:1200,height:720}});
    page.setDefaultTimeout(3000);
    const errors=[], requests=[];let slow=0;
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/*',route=>{
      const req=route.request();
      if(req.url()==='http://demo.invalid/results')
        return route.fulfill({contentType:'text/html;charset=utf-8',body:pages.index});
      if(req.url().endsWith('/ask')&&req.method()==='POST'){
        requests.push(new URLSearchParams(req.postData()));
        return route.fulfill({contentType:'text/html;charset=utf-8',body:pages.detail});
      }
      if(req.url().endsWith('/slow')){
        slow++;
        return route.fulfill({contentType:'application/json',body:JSON.stringify({total:10,errors:[],logs:{},read:2,partial:false,
          points:[{lk:'a',time:'',sv:'pricing',title:'render',status:'',ms:5,how:'cùng Trace ID',hot:true}]})});
      }
      return route.fulfill({body:''});
    });
    await page.addInitScript(()=>{localStorage.glslow=1});
    await page.goto('http://demo.invalid/results');
    await page.selectOption('#statusFilter','missing');
    await page.click('#tpx');
    const action=page.locator('[data-row]').filter({has:page.locator('[title^="order.1:request-abc"]')}).locator('.openTrace');
    await action.evaluate(b=>b.scrollIntoView({block:'center'}));
    const snapshot=()=>page.evaluate(()=>['tl','tpn','statusFilter'].map(id=>{
      const el=document.getElementById(id);
      return id==='tl'?el.scrollTop:id==='tpn'?el.textContent:el.value;
    }));
    const initial=await snapshot();
    assert(initial[0]>0 && initial[1].includes('21–40'));
    await page.click('#navSearch');
    assert.deepEqual(await snapshot(),initial);
    assert.equal(requests.length,0);
    await action.click();
    await page.locator('#detailStatus:not(.loading)').waitFor();
    assert.equal(await page.innerText('#detailLabel'),'Chi tiết luồng');
    assert.equal(requests[0].get('q'),'order.1:request-abc');
    assert.equal(requests[0].get('act'),'process');
    assert.equal(requests[0].get('sid'),'');
    // Tìm chỗ chậm: thu gọn, mở lại, ra vào lại request đều không phải tìm lại
    const why=page.locator('#ll [data-why]').first(), fold=page.locator('.slowHead'), point=page.locator('.slowRow');
    await why.click();
    await point.waitFor();
    await fold.click();
    assert.equal(await point.isVisible(),false);
    assert(await fold.isVisible());
    await fold.press('Enter');
    assert(await point.isVisible());
    await why.click();
    assert.equal(await point.isVisible(),false);
    await page.click('#navSearch');
    await page.click('#indexBack');
    await page.waitForSelector('.lastOpened');
    assert.deepEqual(await snapshot(),initial);
    await action.click();
    await page.locator('#detailStatus:not(.loading)').waitFor();
    await why.click();
    await point.waitFor();
    assert.equal(slow,1);
    assert.deepEqual(errors,[]);
    console.log('Request navigation OK');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
