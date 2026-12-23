#!/usr/bin/python3
# Giao diện web của gl: server tạm trên 127.0.0.1, mọi việc thật đều gọi lại script gl.
# Chạy: gl-ui.py <đường dẫn gl> app — Graylog.app khởi động, in URL ra stdout, thoát khi app thoát.
from concurrent.futures import ThreadPoolExecutor
import glob, threading
import datetime, html, http.server, json, os, re, secrets, subprocess, sys, time, urllib.parse, urllib.request, uuid

WIN = os.name == 'nt'
if WIN and not sys.flags.utf8_mode:   # Windows mặc định không phải UTF-8 -> chạy lại ở chế độ UTF-8
    sys.exit(subprocess.call([sys.executable, '-X', 'utf8'] + sys.argv))
PY = sys.executable
if WIN and os.path.basename(PY).lower() == 'pythonw.exe': PY = os.path.join(os.path.dirname(PY), 'python.exe')
# mọi việc thật do gl.py nằm cạnh file này làm (tham số đầu của dòng lệnh là đường dẫn gl cũ, không còn dùng)
GL = [PY] + (['-X', 'utf8'] if WIN else []) + [os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gl.py')]
NOWIN = {'creationflags': 0x08000000} if WIN else {}   # không nháy cửa sổ đen trên Windows
VERSION = '2.0.2'   # số phiên bản duy nhất: pyproject đọc dòng này; ra bản mới = sửa số ở đây rồi tạo release v<số> trên GitHub
CONF = os.path.expanduser('~/.config/gl')
SEP = '   —   '
SECS = {'15 phút': 900, '1 giờ': 3600, '2 giờ': 7200, '6 giờ': 21600, '24 giờ': 86400, '7 ngày': 604800}
TIMES = list(SECS)
WIDE, WIDE_SECS = '30 ngày', 30 * 86400   # tìm theo ID mà khoảng đang chọn không có thì tìm rộng tới mức này
RANGE = re.compile(r'(\d{4}-\d\d-\d\dT\d\d:\d\d)~(\d{4}-\d\d-\d\dT\d\d:\d\d)')   # "từ~đến" theo giờ máy, từ ô datetime-local
UUID = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'


def span(tm):
    m = RANGE.fullmatch(tm)
    try: a, b = (datetime.datetime.fromisoformat(x) for x in m.groups())
    except (AttributeError, ValueError): return None
    return (a, b) if a < b else None


def rng(tm):   # tham số thời gian cho gl _search: số giây gần đây, hoặc "từ~đến" đổi sang UTC
    if tm in SECS: return str(SECS[tm])
    return '~'.join(x.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z') for x in span(tm))


def tml(tm):   # chữ hiển thị của khoảng thời gian, kèm múi giờ
    if tm in SECS: return tm
    a, b = span(tm)
    return '%s → %s (GMT%s)' % (a.strftime('%d/%m/%Y %H:%M'), b.strftime('%H:%M' if a.date() == b.date() else '%d/%m/%Y %H:%M'), a.astimezone().strftime('%z')[:3])
TOK = secrets.token_urlsafe(16)   # nằm trong mọi đường dẫn: trang web khác không gọi được server này
B = '/' + TOK
E = html.escape


def save(path, obj):
    # hai tab ghi cùng lúc: mỗi luồng một file tạm, không giành nhau
    tmp = '%s.%d.tmp' % (path, threading.get_ident())
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def js(obj):
    # JSON nhúng trong <script>. Log có "<!--" rồi "<script" (trang lỗi HTML bị cắt) khiến trình duyệt
    # không đóng thẻ script nữa và cả trang kết quả trắng trơn, nên thoát mọi dấu <.
    return json.dumps(obj, ensure_ascii=False).replace('<', '\\u003c')

CSS = """<meta charset=utf-8><style>
:root{color-scheme:light dark}
body{background:var(--bg);font:15px/1.5 -apple-system,sans-serif;max-width:760px;margin:40px auto;padding:0 20px}
a{color:var(--bl)}
.card{display:flex;align-items:center;gap:12px;border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:10px 0}
.card .i{flex:1;min-width:0}.card small{display:block;opacity:.65;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card form{margin:0}
button,.btn{font:inherit;padding:7px 14px;border:1px solid var(--edge);border-radius:8px;background:none;color:inherit;cursor:pointer;text-decoration:none;white-space:nowrap}
.p{background:var(--action);border-color:var(--action);color:var(--ink);font-weight:600}.d{color:var(--rd)}
.nav .r{margin-left:auto}.nav{position:sticky;top:0;z-index:9;display:flex;gap:8px;padding:10px 0;margin:-40px 0 10px;background:var(--bg);border-bottom:1px solid var(--line)}
.flash{white-space:pre-wrap;border-left:4px solid var(--bl);background:var(--tint);padding:10px 14px;border-radius:6px}
label{display:block;margin:14px 0 5px;font-weight:600}
input,select,textarea{font:inherit;width:100%;box-sizing:border-box;padding:9px 12px;border:1px solid var(--edge);border-radius:8px;background:none;color:inherit}
.box{border:1px solid var(--line);border-radius:10px;padding:4px 16px 16px;margin:18px 0}
summary{cursor:pointer;font-weight:600;padding:10px 0}
.row{margin-top:18px;display:flex;gap:10px}
#l{border:1px solid var(--edge);border-radius:8px;margin-top:4px;box-shadow:0 6px 18px #0003}#l:empty{display:none}
#l div{padding:8px 12px;cursor:pointer}#l div:hover{background:var(--tint)}#l .a{color:var(--bl);border-top:1px solid var(--line)}
.m{border-top:1px solid var(--line);padding:8px 0}.m .h{display:flex;justify-content:space-between;font-weight:700}.m .h span{font-weight:400;opacity:.7}
.m pre{margin:4px 0 0;font:12.5px/1.5 ui-monospace,Menlo,monospace;white-space:pre-wrap;word-break:break-word;max-height:22em;overflow:auto}
.wide{max-width:1200px}
#ld{position:fixed;top:0;left:0;z-index:99;height:3px;width:30vw;background:var(--bl);border-radius:3px;display:none;animation:ld 1s linear infinite}
@keyframes ld{from{transform:translateX(-30vw)}to{transform:translateX(100vw)}}@keyframes sp{to{transform:rotate(360deg)}}
html.ld #ld{display:block}html.ld{cursor:progress}html.ld .btn,html.ld button{pointer-events:none;opacity:.55}html.ld .going{opacity:1}
#ait{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);z-index:99;padding:12px 20px;border-radius:12px;background:var(--action);color:var(--ink);font-weight:600;font-size:14px;box-shadow:0 8px 30px #000a;white-space:nowrap}
.going::after{content:"";display:inline-block;width:.75em;height:.75em;margin-left:8px;vertical-align:-1px;border:2px solid currentColor;border-right-color:transparent;border-radius:9px;animation:sp .6s linear infinite}
.ctx{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:14px 0 4px;font-size:13px}
.ctx span{padding:3px 11px;border-radius:99px;background:var(--hover);border:1px solid var(--line);white-space:nowrap}
.ctx span:first-child{background:var(--action);border-color:var(--action);color:var(--ink);font-weight:600}
</style><div id=ld></div><script>
(()=>{const H=document.documentElement;let tm,iv;
const on=(el,ai)=>{H.classList.add('ld');el&&el.classList.add('going');clearTimeout(tm);tm=setTimeout(off,ai?600000:60000);
if(ai){const t=document.createElement('div'),t0=Date.now();t.id='ait';document.body.append(t);(t.f=()=>{t.textContent='AI đang đọc log và phân tích… '+Math.round((Date.now()-t0)/1000)+' giây (thường 30 giây – vài phút, cứ để yên)'})();iv=setInterval(t.f,1000)}};
const off=()=>{clearInterval(iv);document.querySelectorAll('#ait').forEach(e=>e.remove());H.classList.remove('ld');document.querySelectorAll('.going').forEach(e=>e.classList.remove('going'))};
addEventListener('pageshow',off);
// Keep the log DOM and its scroll position alive. All AI posts reuse one named
// frame in this workspace. Only the outer page owns the navigation bar.
const embedded=window.frameElement?.id==='aiFrame';
if(embedded)H.classList.add('aiEmbedded');
let pane,frame,waiting,previous;
const nav=()=>document.getElementById('navAI');
function showAI(load=false){
  if(!pane){
    pane=document.createElement('section');
    pane.id='aiPane';pane.setAttribute('aria-label','Hội thoại AI');
    pane.innerHTML='<div role=status id=aiPending>Đang mở hội thoại AI…</div><iframe id=aiFrame title="Hội thoại AI"></iframe>';
    frame=pane.querySelector('iframe');
    frame.name='glAI_'+crypto.getRandomValues(new Uint32Array(3)).join('_');
    waiting=pane.firstElementChild;
    frame.onload=()=>{
      const doc=frame.contentDocument;
      if(!doc){waiting.textContent='Không tải được hội thoại. Hãy quay về Tra log và thử lại.';return}
      if(frame.contentWindow.location.href==='about:blank')return;
      waiting.hidden=true;
      if(doc.querySelector('.conversation'))sessionStorage[nav().href]=frame.contentWindow.location.pathname;
      else sessionStorage.removeItem(nav().href);
      if(!pane.hidden)frame.contentWindow.focus();
    };
    document.body.append(pane);
    new MutationObserver(()=>{
      if(frame.contentDocument)frame.contentDocument.documentElement.style.colorScheme=H.style.colorScheme;
    }).observe(H,{attributes:true,attributeFilter:['style']});
  }
  if(!document.body.classList.contains('inAI')){
    previous=document.querySelector('.workspace .active');
    previous?.classList.remove('active');
    nav().classList.add('active');
    nav().setAttribute('aria-current','page');
    document.body.classList.add('inAI');
    document.getElementById('more')?.removeAttribute('open');
    pane.hidden=false;
    for(const el of document.querySelectorAll('body > :is(.hd,.lay,.library,#g3,#dash,.top,.pop,#gf)'))el.inert=true;
  }
  if(load){waiting.textContent='Đang mở hội thoại AI…';waiting.hidden=false}
  else frame.contentWindow.focus();
  return frame;
}
function leaveAI(){
  pane.hidden=true;
  document.body.classList.remove('inAI');
  nav().classList.remove('active');
  nav().removeAttribute('aria-current');
  previous?.classList.add('active');
  for(const el of document.querySelectorAll('body > :is(.hd,.lay,.library,#g3,#dash,.top,.pop,#gf)'))el.inert=false;
}
addEventListener('click',e=>{
  if(embedded||e.metaKey||e.ctrlKey||e.shiftKey||e.defaultPrevented)return;
  const link=e.target.closest('a,button');
  if(!link)return;
  if(link===nav()){
    e.preventDefault();
    if(frame){showAI();return}
    const recent=sessionStorage[link.href];
    const base=link.pathname.slice(0,-4)+'/c/'+new URL(link.href).searchParams.get('name')+'/';
    showAI(true).contentWindow.location.replace(recent?.startsWith(base)?recent:link.href);
    return;
  }
  if(frame&&!pane.hidden&&link.closest('.workspace')&&link.matches('#navSearch,#navDash,#navSaved')){
    leaveAI();
    if(link===previous){
      e.preventDefault();e.stopImmediatePropagation();link.focus();
      return;
    }
  }
  if(link.tagName==='A'&&link.origin===location.origin&&link.pathname.split('/')[2]==='c'&&nav()){
    e.preventDefault();
    showAI(true).contentWindow.location.replace(link.href);
  }
},true);
addEventListener('click',e=>{
  const a=e.target.closest('a[href]');
  if(!a||(e.defaultPrevented&&!a.getAttribute('onclick')))return;
  if(a.target!=='_blank'&&!e.metaKey&&!e.ctrlKey)on(a);
});
addEventListener('submit',e=>{
  if(e.defaultPrevented)return;
  const form=e.target,s=e.submitter;
  const act=s?.name==='act'?s.value:form.elements.namedItem('act')?.value;
  let stamp=form.elements.namedItem('_t');
  if(!stamp){stamp=document.createElement('input');stamp.type='hidden';stamp.name='_t';form.append(stamp)}
  stamp.value=Date.now();
  if(act==='ai'&&!embedded&&nav()){
    form.target=showAI(true).name;
    return;
  }
  // A trace link in an answer still opens its own log workspace.
  if(act==='process'&&form.id==='sf'){
    if(embedded){
      e.preventDefault();
      const copy=parent.document.importNode(form,true);
      copy.querySelector('button').value='process';
      copy.elements.q.value=form.elements.q.value;
      parent.document.body.append(copy);
      copy.requestSubmit(copy.querySelector('button'));
      copy.remove();
      return;
    }
    form.target='_blank';
    return;
  }
  form.target='_self';
  on(s,act==='ai');
});
})();
</script>"""


def gl(*args, stdin=''):
    r = subprocess.run(GL + list(args), input=stdin, capture_output=True, text=True, encoding='utf-8', errors='replace', **NOWIN)
    return r.returncode, (r.stdout + r.stderr).strip()


def partners():
    rows = []
    try:
        for line in open(os.path.join(CONF, 'partners'), encoding='utf-8'):
            p = line.rstrip('\n').split('\t')
            if len(p) == 3: rows.append(p)
    except FileNotFoundError:
        pass
    return rows


def ico(n):   # icon nét mảnh, dùng chung cho trang đối tác
    d = {'search': '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
         'out': '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
         'dots': '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
         'edit': '<path d="m4 20 1-4L16 5l3 3L8 19z"/>', 'trash': '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
         'plus': '<path d="M12 5v14M5 12h14"/>', 'eye': '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
         'plug': '<path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/>', 'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
         'x': '<path d="M5 5l14 14M19 5 5 19"/>', 'spark': '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7z"/>',
         'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', 'arrow': '<path d="M5 12h14M13 6l6 6-6 6"/>', 'back': '<path d="M19 12H5M11 6l-6 6 6 6"/>',
         'copy': '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>', 'link': '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
         'sort': '<path d="M7 4v16M3 16l4 4 4-4M17 20V4M13 8l4-4 4 4"/>', 'full': '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>', 'box': '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
         'layers': '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"/>', 'cal': '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>', 'refresh': '<path d="M20 11a8 8 0 1 0-2.3 6.3M20 4v7h-7"/>'}[n]
    return '<svg class=ic viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">%s</svg>' % d


PCSS = """<style>
body{max-width:1240px}.ic{width:1.15em;height:1.15em;vertical-align:-.2em;flex:none}
.lay{display:grid;gap:18px;align-items:start}.lay.on{grid-template-columns:minmax(0,1fr) 370px}
@media(max-width:860px){.lay.on{grid-template-columns:1fr}}
.ls,.pn{border:1px solid var(--line);border-radius:14px;background:var(--sf);padding:24px}
.ey{font-size:12px;font-weight:600;letter-spacing:.08em;opacity:.6;text-transform:uppercase}
.ls h1,.pn h2{margin:4px 0 2px;font-size:28px}.pn h2{font-size:22px;margin-top:0}.sub{margin:0;opacity:.65}
.pill{display:inline-block;margin:12px 0 0;padding:3px 12px;border-radius:99px;background:var(--hover);border:1px solid var(--line);font-size:13px;font-weight:600}
.bar{display:flex;gap:12px;margin:16px 0}.bar .sw{flex:1;position:relative}.bar .sw .ic{position:absolute;left:12px;top:11px;opacity:.6}.bar input{padding-left:38px}
.tbl{border:1px solid var(--line);border-radius:12px}.tr{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr) auto;gap:16px;align-items:center;padding:12px 16px;border-top:1px solid var(--line)}
.tr.hd{border:0;background:var(--hover);border-radius:12px 12px 0 0;font-size:12px;font-weight:600;letter-spacing:.06em;opacity:.65;text-transform:uppercase}.tr[hidden]{display:none}
.nm{display:flex;align-items:center;gap:12px;font-weight:600;min-width:0}.nm span:last-child{overflow:hidden;text-overflow:ellipsis}
.av{width:36px;height:36px;border-radius:8px;background:var(--tint);color:var(--bl);display:grid;place-items:center;font-size:13px;flex:none}
.cn{min-width:0;font:13px ui-monospace,Menlo,monospace}.cn div{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.cn small{display:block;font:13px -apple-system,sans-serif;opacity:.6;margin-top:2px}
.ac{display:flex;gap:8px;align-items:center;min-width:262px}.ac form{margin:0}.ac .btn,.ac button{display:inline-flex;gap:7px;align-items:center}
.mn{position:relative}.mn summary{list-style:none;padding:7px 12px;font-weight:400}.mn summary::-webkit-details-marker{display:none}.mn[open] summary{border-color:var(--bl)}
.mnu{position:absolute;right:0;top:calc(100% + 6px);z-index:5;min-width:190px;padding:6px;border:1px solid var(--edge);border-radius:10px;background:var(--sf);box-shadow:0 10px 30px #0006}
.mnu a,.mnu button{display:flex;gap:10px;align-items:center;width:100%;padding:8px 10px;border:0;border-radius:6px;color:inherit;text-decoration:none;box-sizing:border-box}
.mnu a:hover,.mnu button:hover{background:var(--hover)}.mnu .d{color:var(--rd)}
.ft{padding:12px 16px;border-top:1px solid var(--line);font-size:13px;opacity:.6}
.pn{position:sticky;top:16px}.pn .x{float:right;border:0;padding:4px;opacity:.7}.pn small.h{display:block;margin-top:5px;font-size:12.5px;opacity:.6}
.pw{position:relative}.pw input{padding-right:44px}.pw button{position:absolute;right:4px;top:4px;border:0;padding:6px 8px;opacity:.7}
.ck{display:flex;gap:12px;align-items:center;margin-top:18px;font-size:13.5px}.ck button{display:inline-flex;gap:8px;align-items:center}.ck span{opacity:.75}.ck .ok{color:var(--gn);opacity:1}.ck .no{color:var(--rd);opacity:1}
.end{display:flex;justify-content:flex-end;gap:10px;margin-top:24px;padding-top:16px;border-top:1px solid var(--line)}
</style>"""


def partner_form(old):
    cur = next((p for p in partners() if p[0] == old), ['', '', '']) if old else ['', '', '']
    close = ('<a class="btn%s" href="@B@"%s>%s</a>' if old else '<button type=button class="%s" onclick="panel(0)"%s>%s</button>')
    h = """<aside class=pn id=pn@HID@>@X@<h2>@TITLE@</h2><p class=sub>Thông tin kết nối Graylog</p>
<form method=post action="@B@/save" id=pf><input type=hidden name=old value="@OLD@">
<label>Tên đối tác</label><input name=name value="@N@" placeholder="vd: shop-prod" required onchange="this.value=this.value.toLowerCase().replace(/ /g,'-').replace(/[^a-z0-9._-]/g,'')"><small class=h>Chữ thường, số và dấu . _ -</small>
<label>Địa chỉ Graylog</label><input name=url value="@U@" placeholder="http://10.0.0.1:9000" required>
<label>Tài khoản</label><input name=user value="@USER@" placeholder="Nhập tên đăng nhập" required>
<label>Mật khẩu</label><div class=pw><input name=pw type=password @PW@><button type=button title="Hiện / ẩn mật khẩu" onclick="(async()=>{const i=this.previousElementSibling,o=pf.elements.old.value;if(!i.value&&o){i.value=await(await fetch('@B@/pw',{method:'POST',body:new URLSearchParams({name:o})})).text();i.type='text'}else i.type=i.type=='password'?'text':'password'})()">@EYE@</button></div>
<div class=ck><button type=button id=tb>@PLUG@ Kiểm tra kết nối</button><span id=ts>Chưa kiểm tra kết nối</span></div>
<div class=end>@CANCEL@<button class=p>Lưu thay đổi</button></div></form></aside>
<script>tb.onclick=async()=>{ts.className='';ts.textContent='Đang kiểm tra…';tb.disabled=true;
try{const t=await(await fetch('@B@/test',{method:'POST',body:new URLSearchParams(new FormData(pf))})).text();ts.textContent=t;ts.className=t[0]=='✓'?'ok':'no'}
catch(e){ts.textContent='✕ Không gọi được app';ts.className='no'}tb.disabled=false}</script>"""
    for k, v in [('@X@', close % ('x', '', ico('x')) if not old else close % (' x', '', ico('x'))),
                 ('@CANCEL@', close % ('', '', 'Hủy')), ('@HID@', '' if old or not partners() else ' hidden'),
                 ('@TITLE@', 'Sửa kết nối' if old else 'Thêm đối tác'), ('@OLD@', E(old)), ('@N@', E(cur[0])), ('@U@', E(cur[1])),
                 ('@USER@', E(cur[2])), ('@PW@', 'placeholder="để trống = giữ nguyên"' if old else 'required'),
                 ('@EYE@', ico('eye')), ('@PLUG@', ico('plug')), ('@B@', B)]:
        h = h.replace(k, v)
    return h



def asset(filename):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), filename), encoding='utf-8') as f:
        return f.read()


THEME = '<style>' + asset('gl-workspace.css') + '</style>'
EXPLORER = asset('gl-explorer.js')
# Ô tìm ở trang bắt đầu và trang kết quả: nhận ra ID trong thứ vừa dán (lệnh cURL, tin nhắn, JSON…).
IDJS = r"""
function spotIds(text){
  const s=text.trim(), hex='[0-9a-f]{32}|[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', idName=/(?:trace|request|correlation)[-_]?id$/i;
  if(!s||/^https?:\/\/\S+\/messages\/\S+$/.test(s))return [];   // link log Graylog: máy chủ đã biết cách mở
  // Câu viết theo cú pháp Graylog là chủ ý tìm như vậy, không đoán.
  const field=s.match(/^[(\s]*(?:NOT\s+)?([A-Za-z_][\w.]*):(?!\/\/|\s)/);
  if(/\s(?:AND|OR|NOT)\s/.test(s)||field&&!idName.test(field[1]))return [];
  const all=(re,n=1)=>[...new Set([...s.matchAll(re)].map(m=>m[n]))];
  // Trong lệnh cURL còn có mã thiết bị, mã phiên…: có ID mang nhãn trace / request thì chỉ lấy ID đó.
  let ids=all(new RegExp('(?:trace|request|correlation)[-_ ]?id\\W{1,8}('+hex+')(?![\\w-])','gi')).concat(all(/00-([0-9a-f]{32})-[0-9a-f]{16}-/gi));
  if(!ids.length)ids=all(new RegExp('(?:^|[^\\w-])('+hex+')(?![\\w-])','gi'));
  const docs=all(/(?:^|[^\w-])((?=[A-Z0-9-]*\d{3})[A-Z]{2,}[A-Z0-9]*(?:-[A-Z0-9]+)+)(?![\w-])/g).filter(x=>x!==s.replace(/^"|"$/g,''));   // đúng một mã thì tìm thường đã ra Hành trình
  return [...new Set(ids)].slice(0,3).map(id=>({id,act:'process',name:'Trace ID',does:'Mở thẳng Cây API · mọi dịch vụ, tự tìm rộng tới 30 ngày'}))
    .concat(docs.slice(0,3).map(id=>({id,act:'search',name:'mã chứng từ',does:'Mở Hành trình của mã này'})));
}
function idHint(input,box,submit,enabled=()=>true){
  let found=[], chosen=null;
  const text=s=>{const b=document.createElement('b');b.textContent=s;return b.innerHTML};
  const look=()=>{
    found=enabled()?spotIds(input.value):[];chosen=found[0]||null;box.hidden=!chosen;
    box.innerHTML=found.map((x,i)=>`<button type=button data-n=${i}>${i?'':'<kbd>Enter ↵</kbd>'}Nhận ra ${x.name} <code>${text(x.id)}</code><small>${x.does}</small></button>`).join('')+'<button type=button data-raw>Tìm nguyên văn</button>';
  };
  input.addEventListener('input',look);input.addEventListener('focus',()=>{if(input.value!==input.defaultValue)look()});
  input.addEventListener('blur',()=>box.hidden=true);
  input.addEventListener('keydown',e=>{if(e.key==='Escape'&&!box.hidden){e.stopPropagation();chosen=null;box.hidden=true}});
  box.onmousedown=e=>e.preventDefault();   // giữ con trỏ trong ô tìm, không thì khung ẩn trước khi nhận cú bấm
  box.onclick=e=>{const b=e.target.closest('button');if(!b)return;chosen=found[b.dataset.n]||null;box.hidden=true;submit()};
  return {pick:()=>chosen};
}
"""


def navigation(name='', view='connections'):
    """Thanh điều hướng chung. Mỗi tab giữ nguyên đối tác, không tự chuyển sang máy chủ khác."""
    home = B + '/ask?name=' + urllib.parse.quote(name) if name else B
    links = ''
    if name:
        links = f"""<a class="{'active' if view in ('lookup', 'results') else ''}" id=navSearch href="{home}">Tra log</a>
        <form action="{B}/ask" method=post><input type=hidden name=name value="{E(name)}"><input type=hidden name=act value=dashboard>
        <input type=hidden name=tm value="15 phút"><button id=navDash type=submit>Dashboard</button></form>
        <a class="{'active' if view == 'saved' else ''}" id=navSaved href="{home}&amp;view=saved">Đã lưu</a>
        <a id=navAI class="{'active' if view in ('chat','ai') else ''}" href="{home}&amp;view=ai">{ico('spark')} Hội thoại AI</a>"""
    return THEME + f"""<header class=workspace data-view="{view}">
    <a href="{B}" class=brand title="Quản lý kết nối"><i></i>Graylog</a>
    <a href="{B}" class=host title="Đổi đối tác">{E(name) or 'Kết nối'} ▾</a>
    {links}<span class=spacer></span><span id=tools></span>
    <button type=button id=settings aria-label="Cài đặt" title="Cài đặt" onclick="document.getElementById('cfg').click()">⚙</button></header>"""


def library(name):
    home = B + '/ask?name=' + urllib.parse.quote(name)
    saved = rerun(name, [x + [''] for x in favs(name)], FAVX)
    recent = rerun(name, searches(name))
    chats = ''.join(history(name))
    return CSS + PCSS + ACSS + navigation(name, 'saved') + f"""<title>Graylog — {E(name)}</title>
    <main class=library><div class=sectionTitle><h1>Bộ lọc đã lưu</h1><a class="p btn" href="{home}">+ Tạo bộ lọc</a></div>
    <input type=search id=filterSaved placeholder="Tìm bộ lọc, dịch vụ hoặc hội thoại…" aria-label="Tìm trong thư viện">
    <a class="btn libraryHost" href="{B}">{E(name)} ▾</a>
    <div class=filterHeader><span>Tên bộ lọc</span><span>Dịch vụ</span><span>Thời gian</span></div>
    <div class=savedList>{saved}</div><p class=emptyNote>Chưa có bộ lọc phù hợp. Bấm Lưu bộ lọc trên trang kết quả để lưu.</p>
    <h2>Lịch sử</h2><div class=rt><button class=on id=finds>Tìm kiếm</button><button id=talks>Hội thoại AI</button></div>
    <div id=recent>{recent}</div><p class=emptyNote>Không có tìm kiếm phù hợp.</p>
    <div id=talkList hidden>{chats}</div><p class=emptyNote>Không có hội thoại phù hợp.</p></main>""" + """
    <script>
    const byId=id=>document.getElementById(id);
    for(const key of ['finds','talks'])byId(key).onclick=()=>{
      byId('recent').hidden=key!='finds';byId('talkList').hidden=key!='talks';
      for(const id of ['finds','talks'])byId(id).classList.toggle('on',key==id);
    };
    byId('filterSaved').oninput=e=>{
      for(const item of document.querySelectorAll('.library form,.library a.h'))
        item.hidden=!item.textContent.toLowerCase().includes(e.target.value.trim().toLowerCase())
    };
    </script>"""

def main_page(msg, edit):
    ps = partners()
    rows = ''.join("""<div class="tr %(selected)s"><a class=nm href="%(b)s/ask?name=%(q)s"><span class=av>%(av)s</span><span>%(n)s</span></a>
<div class=cn><div title="%(u)s">%(host)s</div><small>%(iu)s %(user)s</small></div>
<div class=ac><span class=chosen>● Đang chọn</span>
<form method=post action="%(b)s/open"><input type=hidden name=name value="%(n)s"><button title="Mở Graylog trên trình duyệt">%(io)s</button></form>
<details class=mn><summary class=btn title="Thao tác khác">%(id)s</summary><div class=mnu><a href="%(b)s?edit=%(q)s">%(ie)s Chỉnh sửa</a>
<form method=post action="%(b)s/rm" onsubmit="return confirm('Xoá hẳn %(n)s?')"><input type=hidden name=name value="%(n)s"><button class=d>%(it)s Xóa đối tác</button></form></div></details></div>
</div>""" % {'b': B, 'n': E(n), 'u': E(u), 'user': E(user), 'q': urllib.parse.quote(n), 'host': E(re.sub(r'^https?://', '', u).rstrip('/')),
             'av': E(n[:1].upper()), 'selected': 'selected' if n == edit else '',
             'is': ico('search'), 'io': ico('out'), 'id': ico('dots'), 'ie': ico('edit'), 'it': ico('trash'), 'iu': ico('user')} for n, u, user in ps)
    on = bool(edit) or not ps
    return CSS + PCSS + navigation(edit or (ps[0][0] if ps else '')) + '<title>Graylog</title>' + ('<p class=flash>%s</p>' % E(msg) if msg else '') + """<div class="lay%s" id=lay><section class=ls>
<div class=ey>Không gian làm việc</div><h1>Kết nối Graylog</h1><p class=sub>Chọn kết nối để tìm log và phân tích sự cố.</p><span class=pill>%d đối tác</span>
<div class=bar><div class=sw>%s<input id=fq placeholder="Tìm đối tác…" title="Tìm đối tác hoặc dán link Graylog" autocomplete=off></div><button type=button class=p onclick="panel(1)" style="display:inline-flex;gap:8px;align-items:center">%s Thêm đối tác</button></div>
<div class=tbl><div class="tr hd"><div>Đối tác</div><div>Kết nối</div><div style="min-width:262px">Thao tác</div></div>%s<div class=ft>%s</div></div>
</section>%s</div><script>
const chosen=document.querySelector('.tr.selected .nm');
if(chosen){
 const link=document.createElement('a');
 link.className='btn p launch';link.href=chosen.href;
 link.textContent='Mở '+chosen.lastElementChild.textContent+' →';
 document.querySelector('#lay .ls').append(link)
}
function panel(o){%spn.hidden=!o;lay.classList.toggle('on',!!o);if(o)pf.elements.name.focus()}
const lk=()=>/^https?:[/][/][^ ]+[/]messages[/][^ /]+[/][0-9a-f-]{36}[/]?$/.test(fq.value.trim()),go=()=>{if(!lk())return;const f=document.createElement('form');f.method='post';f.hidden=true;f.action='/'+location.pathname.split('/')[1]+'/ask';f.innerHTML='<input name=q><input name=name><input name=tm value="15 phút"><input name=act value=search>';f.elements.q.value=fq.value.trim();f.elements.name.value=(document.querySelector('.tr input[name=name]')||{}).value||'';document.body.append(f);f.requestSubmit();};fq.onkeydown=e=>{if(e.key=='Enter')go()};fq.parentNode.onclick=e=>{if(e.target!=fq)go()};fq.oninput=()=>{const k=lk()?'':fq.value.trim().toLowerCase();document.querySelectorAll('.tr:not(.hd)').forEach(r=>r.hidden=!(r.children[0].textContent+r.children[1].textContent).toLowerCase().includes(k))};
if(location.hash=='#add')panel(1);
addEventListener('click',e=>document.querySelectorAll('.mn[open]').forEach(m=>{if(!m.contains(e.target))m.open=false}));
</script>""" % (' on' if on else '', len(ps), ico('search'), ico('plus'), rows,
                '%d kết nối đã lưu' % len(ps) if ps else 'Chưa có đối tác nào — điền form bên cạnh để thêm.',
                partner_form(edit), "if(o&&%s){location='%s#add';return}" % ('true' if edit else 'false', B))


def usage(name, key=None):
    # đếm số lần mỗi stream ("s:<id>") / application ("a:<tên>") được dùng, theo từng đối tác -> xếp cái hay dùng lên đầu
    f = os.path.join(CONF, 'usage.json')
    try: d = json.load(open(f))
    except (OSError, ValueError): d = {}
    u = d.setdefault(name, {})
    if key:
        u[key] = u.get(key, 0) + 1
        save(f, d)
    return u


KEEP = 30 * 86400   # lịch sử (hội thoại AI, lần tìm) chỉ giữ 30 ngày


def prune():
    # xoá hội thoại AI không có câu hỏi mới nào trong 30 ngày (tính theo lần hỏi cuối của cả cuộc hội thoại)
    d, cut, keep = os.path.join(CONF, 'ask'), time.time() - KEEP, set()
    try:
        for t in glob.glob(os.path.join(d, '*.thread')):
            if os.path.getmtime(t) >= cut: keep |= {os.path.basename(t)[:-7]} | {f.split('.')[0] for f in open(t).read().split()}
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if re.match(r'\d{8}-\d{6}\.', f) and f.split('.')[0] not in keep and os.path.getmtime(p) < cut: os.remove(p)
        for f in os.listdir(os.path.join(d, 'att')) if os.path.isdir(os.path.join(d, 'att')) else []:   # file đính kèm của hội thoại đã xoá
            if f not in keep and os.path.getmtime(os.path.join(d, 'att', f)) < cut: __import__('shutil').rmtree(os.path.join(d, 'att', f), True)
    except OSError: pass


def history(name):
    prune()
    # các cuộc trò chuyện AI của đối tác này (file <tid>.who ghi tên đối tác), mới nhất trước
    d, out = os.path.join(CONF, 'ask'), []
    for w in sorted(glob.glob(os.path.join(d, '*.who')), reverse=True):
        try:
            if open(w).read().strip() != name: continue
            tid = os.path.basename(w)[:-4]
            files = open(os.path.join(d, tid + '.thread')).read().split()
            meta = open(os.path.join(d, files[0][:-5] + '.meta'), encoding='utf-8').read().split('\n')
        except (OSError, IndexError): continue
        out.append('<a class=h href="%s/c/%s/%s"><b>%s</b><small>%s/%s %s:%s · %s · %d câu</small></a>' % (
            B, urllib.parse.quote(name), tid, E(meta[4][:90]), tid[6:8], tid[4:6], tid[9:11], tid[11:13], E(meta[2]), len(files)))
        if len(out) == 200: break
    return out


def searches(name, item=None):
    # các lần tìm log gần đây của từng đối tác: [sid, tên stream, app, tm, q, lúc tìm], mới nhất trước, giữ 30
    f = os.path.join(CONF, 'searches.json')
    try: d = json.load(open(f))
    except (OSError, ValueError): d = {}
    l = d[name] = [x for x in d.get(name, []) if len(x) < 7 or x[6] > time.time() - KEEP]
    if item:
        d[name] = l = ([item + [datetime.datetime.now().strftime('%d/%m %H:%M'), time.time()]] + [x for x in l if x[:5] != item])[:30]
        save(f, d)
    return [x[:6] for x in l]

def favs(name, item=None):
    # mục ưa thích của từng đối tác: [sid, tên stream, app, tm, q], mới nhất trước, không tự xoá; có item -> bật / tắt mục đó
    f = os.path.join(CONF, 'favorites.json')
    try: d = json.load(open(f))
    except (OSError, ValueError): d = {}
    l, k = d.get(name, []), lambda x: [x[0]] + x[2:5]   # so khớp không tính tên stream (stream có thể bị đổi tên)
    if item:
        d[name] = l = [x for x in l if k(x) != k(item)] if any(k(x) == k(item) for x in l) else [item] + l
        os.makedirs(CONF, exist_ok=True); save(f, d)
    return l


def rerun(name, rows, rm=''):   # rm: thêm nút ✕ gỡ khỏi Ưa thích; mỗi dòng [sid, tên stream, app, tm, q, ghi chú] -> 1 nút bấm là tìm lại đúng phạm vi + câu tìm đó
    return ''.join('<form method=post action="%s/ask" style="display:flex;align-items:center;gap:2px"><input type=hidden name=name value="%s"><input type=hidden name=sid value="%s"><input type=hidden name=app value="%s">'
                   '<input type=hidden name=tm value="%s"><input type=hidden name=q value="%s"><button class=h title="Tìm lại"><b>%s</b><small><span class=scopeName>%s</span><span class=scopeTime>%s</span><span class=savedAt>%s</span></small></button>%s</form>'
                   % (B, E(name), E(sid), E(app), E(tm), E(q), E(q) or '(mọi log)', E(title or app or 'Mọi dịch vụ'), E(tml(tm) if tm in SECS or span(tm) else tm), E(at), rm)
                   for sid, title, app, tm, q, at in rows)


# nút ✕ trên từng mục Ưa thích: gỡ mục đó; ở Log Explorer thì hỏi lại sao + danh sách của trang đang xem (sự kiện pageshow), ở trang chọn phạm vi thì bỏ dòng đó
FAVX = """<button type=button title="Gỡ khỏi Ưa thích" style="flex:none;border:0;padding:6px 8px;opacity:.6" onclick="const f=this.closest('form');fetch('%s/fav',{method:'POST',body:new URLSearchParams([...new FormData(f),['op','t']])}).then(r=>r.text()).then(()=>{if(window.fv)window.dispatchEvent(new Event('pageshow'));else f.remove()})">✕</button>""" % B

FAVCSS = """<style>#fv{display:inline-flex;gap:6px;align-items:center}#fvb{padding:6px 9px;font-size:16px;line-height:1;color:var(--am)}#fv details{position:relative}
#fv summary{list-style:none;cursor:pointer;padding:6px 9px;border:1px solid var(--edge);border-radius:8px;white-space:nowrap}#fv summary::-webkit-details-marker{display:none}
#fv details>div{position:absolute;z-index:20;top:calc(100% + 6px);right:0;width:340px;max-height:60vh;overflow:auto;background:var(--sf);border:1px solid var(--edge);border-radius:10px;padding:6px;box-shadow:0 4px 16px #0005}
#fv form{margin:0}#fv .h{display:block;flex:1;min-width:0;box-sizing:border-box;text-align:left;white-space:normal;border:0;padding:7px 10px}#fv .h:hover{background:var(--hover)}
#fv .h b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#fv .h small{display:block;opacity:.6;font-weight:400}</style>"""

ACSS = """<style>
[hidden]{display:none!important}
.top{display:flex;align-items:center;gap:10px;margin:-16px 0 14px}.bc{flex:1;opacity:.7}.bc a{color:inherit}.bc b{opacity:1}
.top .btn,.top button,.go{display:inline-flex;gap:8px;align-items:center}
.lay.on{grid-template-columns:minmax(0,1fr) 300px}
.hdr{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end;margin-bottom:6px}.hdr div:first-child{flex:1;min-width:240px}.ls h1{margin-top:0}
.seg{display:inline-flex;gap:3px;padding:3px;border:1px solid var(--line);border-radius:10px}.seg button{border:0;padding:6px 14px;display:inline-flex;gap:7px;align-items:center;opacity:.75}
.seg .on,.tc .on{background:var(--tint);color:var(--bl);box-shadow:inset 0 0 0 1px var(--bl);opacity:1;font-weight:600}
.st{display:flex;gap:10px;align-items:center;font-weight:700;margin:26px 0 4px;padding-top:20px;border-top:1px solid var(--line)}
.st b{width:24px;height:24px;border-radius:99px;background:var(--tint);color:var(--bl);display:grid;place-items:center;font-size:13px}
.g2{display:flex;flex-wrap:wrap;gap:0 18px}.g2>div{flex:1;min-width:200px}
.lb{display:flex;justify-content:space-between;align-items:baseline;margin:14px 0 5px;font-weight:600}.lb button{border:0;padding:0;color:var(--bl);font-weight:400;font-size:13px}
.hint{display:block;margin-top:5px;font-size:12.5px;opacity:.6}
.kw{position:relative}.kw input{padding-right:38px}.kw>button{position:absolute;right:4px;top:4px;border:0;padding:6px 8px;opacity:.7}
#l{position:absolute;left:0;right:0;z-index:6;background:var(--bg)}#l div{display:flex;gap:10px;align-items:center}#l span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#l i{font-style:normal;font-size:11.5px;padding:1px 8px;border-radius:99px;background:var(--hover);border:1px solid var(--line)}#l small{margin-left:auto;opacity:.6;white-space:nowrap}
#ch{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}#ch:empty{display:none}.chip{padding:3px 10px;font-size:13px;border-radius:99px}
.tc{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.tc button{padding:6px 14px}
.ex{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px;font-size:13px}.ex button{padding:3px 10px;font:12.5px ui-monospace,Menlo,monospace;border-radius:6px}
.ex details{flex-basis:100%}.ex summary{padding:2px 0;font-weight:400;color:var(--bl)}.ex pre{margin:6px 0 0;font:12.5px/1.6 ui-monospace,Menlo,monospace;white-space:pre-wrap;opacity:.8}
.fo{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:24px;padding-top:16px;border-top:1px solid var(--line)}
.fo #sum{flex:1;min-width:0;font-size:13px;opacity:.7;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fo kbd{font:12px -apple-system,sans-serif;opacity:.55;border:1px solid var(--line);border-radius:6px;padding:2px 7px}
.sd{display:grid;gap:18px;grid-template-columns:minmax(0,1fr)}.cd{border:1px solid var(--line);border-radius:14px;background:var(--sf);padding:18px}.cd h3{margin:0 0 10px;font-size:15px}.cd p{margin:8px 0 0;font-size:13px;opacity:.65}
.kvs{display:grid;grid-template-columns:auto minmax(0,1fr);gap:7px 14px;font-size:13.5px}.kvs span{opacity:.6}.kvs b{text-align:right;font-weight:600;overflow:hidden;text-overflow:ellipsis}
.rt{display:flex;gap:16px;border-bottom:1px solid var(--line);margin-bottom:10px}.rt button{border:0;border-radius:0;padding:6px 0;opacity:.65;font-size:13.5px}.rt .on{opacity:1;font-weight:600;box-shadow:inset 0 -2px var(--bl)}
.rl{max-height:420px;overflow:auto;margin-top:6px}.rl form{margin:0}.rl .no{font-size:13px;opacity:.6;padding:8px 2px}
.h[hidden]{display:none}.h{display:block;width:100%;min-width:0;box-sizing:border-box;text-align:left;white-space:normal;padding:8px 10px;margin:6px 0;border:1px solid var(--line);border-radius:8px;color:inherit;text-decoration:none;font-size:13.5px}
.h:hover{background:var(--hover)}.h b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.h small{display:block;opacity:.6;margin-top:2px;font-weight:400}
</style>"""


def ask_page(name, streams, ai=False):
    u = usage(name)
    streams = sorted([[t, i, '', u.get('s:' + i, 0)] for t, i in streams] +
                     [[k[2:], '', k[2:], c] for k, c in u.items() if k.startswith('a:')], key=lambda x: -x[3])
    hist = history(name)
    srch = rerun(name, searches(name))
    fav = rerun(name, [x + [''] for x in favs(name)], FAVX)
    t = """<title>Graylog — @n@</title><div class=top><div class=bc><a href="@b@">Đối tác</a> &nbsp;/&nbsp; <b>@n@</b></div><a class=btn id=fw hidden href="javascript:history.forward()">Tới →</a><script>{const S=sessionStorage,fn=()=>+S.fwd||0;addEventListener(`pageshow`,()=>{fw.hidden=!(fn()>0||(window.navigation&&navigation.canGoForward))});addEventListener(`click`,e=>{const a=e.target.closest(`a`);if(!a)return;S.fwd=a.id==`fw`?fn()-1:a.getAttribute(`onclick`)?fn()+1:0},true);addEventListener(`submit`,e=>{if(!e.defaultPrevented)S.fwd=0});}</script><button type=button id=og title="Mở Graylog trên trình duyệt">@io@ Mở Graylog</button></div>
<div class="lay on"><form method=post id=f class=ls><input type=hidden name=name value="@n@"><input type=hidden name=sid id=sid><input type=hidden name=app id=app><input type=hidden name=tm id=tm><input type=hidden name=act id=act>
<div class=hdr><div><h1 id=hh></h1><p class=sub>Tìm log theo phạm vi rõ ràng hoặc đặt câu hỏi cho AI.</p></div>
<div class=seg><button type=button data-m=0>@is@ Tìm log</button><button type=button data-m=1>@ia@ Hỏi AI</button></div></div>
<div class=queryRow>@is@<textarea name=q id=q rows=1 autofocus></textarea><button class="p go" id=go></button><div class=idHint id=idHint hidden></div></div>
<div class=quick><button type=button id=filters aria-expanded=false><span id=sum></span> ▾</button>
<select id=quickTime aria-label="Thời gian">@quickTime@<option value=custom>Tùy chỉnh</option></select>
<button type=button id=advanced>Bộ lọc nâng cao</button>
<details id=tips><summary>Cú pháp</summary><div class=ex id=ex><span style="opacity:.6">Ví dụ</span><button type=button>level:3</button><button type=button>trace_id:</button><button type=button>"cụm từ chính xác"</button>
<details><summary>Hướng dẫn cú pháp</summary><pre>DH000123            tìm chữ này ở mọi trường
"connection reset"    đúng cả cụm từ
level:3               theo trường (3 = lỗi, 4 = cảnh báo)
a AND b · a OR b · NOT a
source:pos-*          dấu * thay cho phần còn lại</pre></details></div>
</details></div>
<div hidden><span id=qt></span><span id=ql></span></div><small class=hint id=qh></small>
<div id=options hidden><div class=st>Phạm vi tìm kiếm</div>
<div class=g2><div><div class=lb>Đối tác</div><select id=pt>@pts@</select></div>
<div><div class=lb>Loại lọc</div><div class=seg><button type=button data-k=s>Stream</button><button type=button data-k=a>Application</button></div><small class=hint>Chọn loại bộ lọc trước khi nhập tên.</small></div></div>
<div class=lb><span id=kl></span><button type=button id=all>Tất cả stream</button></div>
<div class=kw><input id=k autocomplete=off><button type=button id=kx title="Xoá chữ đang gõ" hidden>@ix@</button><div id=l></div></div><div id=ch></div>
<div class=st>Thời gian</div>
<div class=tc>@tcs@<button type=button data-t=custom>Tùy chỉnh</button></div>
<div class=g2><div><div class=lb>Từ</div><input type=datetime-local id=tf></div><div><div class=lb>Đến</div><input type=datetime-local id=tt></div></div>
<small class=hint id=tz></small>
</div></form>
<aside class=sd><div class=cd hidden><h3>Phạm vi đã chọn</h3><div class=kvs><span>Đối tác</span><b>@n@</b><span>Loại lọc</span><b id=v1></b><span id=v2k></span><b id=v2></b><span>Khoảng thời gian</span><b id=v3></b></div><p>Kết quả mở ngay trong cửa sổ này.</p></div>
@fav@<div class=cd><h3>Tìm gần đây <small style="font-weight:400;opacity:.55;font-size:12px">· giữ 30 ngày, cũ hơn tự xoá</small></h3><div class=rt><button type=button data-r=0>Tìm kiếm (@ns@)</button><button type=button data-r=1>Hội thoại AI (@nh@)</button></div>
<input id=hs placeholder="Lọc trong danh sách…" autocomplete=off>
<div class=rl id=r0>@srch@</div><div class=rl id=r1>@hist@</div></div>
<div class=cd id=tip><h3>@ia@ Cần giải thích log?</h3><p style="margin:0 0 12px">Chuyển sang Hỏi AI để mô tả vấn đề bằng ngôn ngữ tự nhiên.</p><button type=button data-m=1>Hỏi AI</button></div></aside></div>
<script>
const S=@s@,SECS=@secs@,NAME=@nj@,B=@bj@,$=i=>document.getElementById(i),QA=(s,f)=>document.querySelectorAll(s).forEach(f);
/*IDJS*/const F=$('f'),k=$('k'),l=$('l'),ch=$('ch'),q=$('q'),tf=$('tf'),tt=$('tt'),go=$('go'),hs=$('hs'),KEY=(window.frameElement?.id==='aiFrame'?'aiForm:':'form:')+NAME;
let sel=[],kind='s',ai=0,tmv='1 giờ',rtab=0;
const el=(t,x,c)=>{const e=document.createElement(t);e.textContent=x;if(c)e.className=c;return e};
const iso=d=>new Date(d-d.getTimezoneOffset()*6e4).toISOString().slice(0,16),fmt=v=>v.slice(8,10)+'/'+v.slice(5,7)+' '+v.slice(11);
function show(){const kw=k.value.trim().toLowerCase();l.replaceChildren();
  S.filter(s=>!!s[2]==(kind=='a')&&s[0].toLowerCase().includes(kw)&&!(kind=='s'&&sel.some(x=>x[1]==s[1]))).slice(0,8).forEach(s=>{
    const d=el('div','');d.append(el('span',s[0]),el('i',kind=='s'?'Stream':'Application'));if(s[3])d.append(el('small','Đã dùng '+s[3]+' lần'));
    d.onmousedown=e=>{e.preventDefault();if(kind=='a')k.value=s[0];else{sel.push([s[0],s[1]]);k.value=''}l.replaceChildren();draw()};l.append(d)})}
function draw(){
  $('sid').value=kind=='s'?sel.map(x=>x[1]).join():'';$('app').value=kind=='a'?k.value.trim():'';$('act').value=ai?'ai':'search';
  ch.replaceChildren(...(kind=='s'?sel:[]).map((x,i)=>{const b=el('button',x[0]+'  ✕','chip');b.type='button';b.title='Bỏ stream này';b.onclick=()=>{sel.splice(i,1);draw()};return b}));
  QA('[data-k]',b=>b.classList.toggle('on',b.dataset.k==kind));QA('[data-t]',b=>b.classList.toggle('on',b.dataset.t==tmv));
  QA('.seg [data-m]',b=>b.classList.toggle('on',+b.dataset.m==ai));QA('[data-r]',b=>b.classList.toggle('on',+b.dataset.r==rtab));
  $('r0').hidden=rtab!=0;$('r1').hidden=rtab!=1;$('kx').hidden=!k.value;$('all').hidden=kind!='s'||!sel.length;
  const kn=kind=='s'?'Stream':'Application',sc=kind=='s'?(sel.length?sel.map(x=>x[0]).join(', '):'Tất cả stream'):($('app').value||'Mọi application');
  const tl=tmv=='custom'?(tf.value&&tt.value?fmt(tf.value)+' → '+fmt(tt.value):'Chưa chọn'):tmv;
  $('kl').textContent=$('v1').textContent=$('v2k').textContent=kn;$('v2').textContent=sc;$('v2').title=sc;$('v3').textContent=tl;$('sum').textContent=sel.length||$('app').value?sc:'Mọi dịch vụ';
  $('quickTime').value=tmv;
  $('quickTime').lastElementChild.textContent=tmv=='custom'?tl:'Tùy chỉnh';
  $('quickTime').title=tl;
  k.placeholder=kind=='s'?'Gõ để tìm, chọn được nhiều stream (không chọn = tất cả stream)':'Gõ tên application (để trống = mọi application)';
  $('hh').textContent=ai?'Phân tích với AI':'Tra cứu log';$('qt').textContent=ai?'Câu hỏi cho AI':'Nội dung tìm kiếm';
  $('ql').textContent=ai?'Mô tả vấn đề bằng lời thường':'Từ khóa, cú pháp Graylog, hoặc link log Graylog';q.placeholder=ai?'Hỏi về lỗi, API hoặc mã giao dịch…':'Dán Trace ID, link Graylog hoặc nhập từ khóa…';
  $('qh').textContent=ai?'AI tự truy vấn log trong phạm vi đã chọn rồi trả lời. Enter để xuống dòng.':'Để trống để xem mọi log trong phạm vi đã chọn. Dán link một log của Graylog để mở cả trace của log đó. Enter để tìm.';
  $('tips').hidden=!!ai;
  $('ex').hidden=$('tip').hidden=!!ai;go.replaceChildren(ai?'Hỏi AI ':'Tìm log ',$('ar').content.cloneNode(true))}
function preset(t){tmv=t;const n=new Date();tt.value=iso(n);tf.value=iso(new Date(n-SECS[t]*1e3));draw()}
k.oninput=()=>{show();draw()};k.onfocus=show;k.onblur=()=>l.replaceChildren();
$('kx').onclick=()=>{k.value='';k.focus();show();draw()};$('all').onclick=()=>{sel=[];draw()};
QA('[data-k]',b=>b.onclick=()=>{kind=b.dataset.k;k.value='';draw();k.focus()});
QA('[data-t]',b=>b.onclick=()=>{if(b.dataset.t=='custom'){tmv='custom';draw();tf.focus()}else preset(b.dataset.t)});
QA('[data-m]',b=>b.onclick=()=>{ai=rtab=+b.dataset.m;draw();q.focus()});QA('[data-r]',b=>b.onclick=()=>{rtab=+b.dataset.r;draw()});
tf.oninput=tt.oninput=()=>{tmv='custom';draw()};
QA('#ex>button',b=>b.onclick=()=>{q.value=(q.value.trim()?q.value.trim()+' AND ':'')+b.textContent;q.focus()});
q.onkeydown=e=>{if(e.key=='Enter'&&!e.isComposing&&(e.metaKey||e.ctrlKey||(!ai&&!e.shiftKey))){e.preventDefault();F.requestSubmit(go)}};
addEventListener('keydown',e=>{if(e.key=='Enter'&&(e.metaKey||e.ctrlKey)&&e.target!=q){e.preventDefault();F.requestSubmit(go)}});
$('pt').onchange=e=>{document.documentElement.classList.add('ld');location=B+'/ask?name='+encodeURIComponent(e.target.value)};
$('og').onclick=()=>{$('og').classList.add('going');fetch(B+'/open',{method:'POST',body:new URLSearchParams({name:NAME})}).finally(()=>$('og').classList.remove('going'))};
hs.oninput=()=>{const w=hs.value.trim().toLowerCase();QA('.rl .h',a=>a.hidden=!a.textContent.toLowerCase().includes(w))};
QA('.rl:empty',d=>d.append(el('div','Chưa có gì.','no')));
const hint=idHint(q,$('idHint'),()=>F.requestSubmit(go),()=>!ai);
q.oninput=draw;
$('quickTime').onchange=e=>{
  if(e.target.value!=='custom')return preset(e.target.value);
  $('options').hidden=false;$('filters').setAttribute('aria-expanded','true');
  tmv='custom';draw();tf.focus()
};
document.getElementById('tools').append($('og'));
$('filters').onclick=$('advanced').onclick=()=>{
  $('options').hidden=!$('options').hidden;
  $('filters').setAttribute('aria-expanded',String(!$('options').hidden));
};

F.onsubmit=e=>{draw();let m='';
  const id=!ai&&hint.pick();
  if(id){q.value=id.id;$('act').value=id.act}
  if(kind=='s'&&k.value.trim()&&!sel.length)m='Chọn stream trong danh sách, hoặc xoá chữ đang gõ để tìm tất cả stream.';
  else if(kind=='a'&&!/^[A-Za-z0-9._-]*$/.test($('app').value))m='Tên application chỉ gồm chữ, số và dấu . _ -';
  else if(ai&&!q.value.trim())m='Gõ câu hỏi cho AI trước.';
  else if(tmv=='custom'&&(!tf.value||!tt.value||tf.value>=tt.value))m='Chọn đủ Từ và Đến; Từ phải trước Đến.';
  if(m){e.preventDefault();$('options').hidden=false;alert(m);return}
  $('tm').value=tmv=='custom'?tf.value+'~'+tt.value:tmv;
  sessionStorage[KEY]=JSON.stringify([k.value,sel,kind,tmv,q.value,tf.value,tt.value,ai])};
{const d=new Date(),o=-d.getTimezoneOffset();$('tz').textContent=Intl.DateTimeFormat().resolvedOptions().timeZone+' · UTC'+(o<0?'−':'+')+Math.abs(o)/60}
const back=()=>{try{const v=JSON.parse(sessionStorage[KEY]);k.value=v[0];sel=Array.isArray(v[1])?v[1]:[];kind=v[2]=='a'?'a':'s';q.value=v[4];ai=rtab=v[7]?1:0;
  if(v[3]=='custom'){tmv='custom';tf.value=v[5];tt.value=v[6]}else if(SECS[v[3]])tmv=v[3]}catch(e){}if(@startAI@){ai=rtab=1;if(window.frameElement?.id==='aiFrame')$('r1').closest('.cd').querySelector('h3').textContent='Hội thoại gần đây'}tmv=='custom'?draw():preset(tmv)};
addEventListener('pageshow',()=>{back();setTimeout(back,0);setTimeout(back,150)});
</script><template id=ar>@iw@</template>"""
    t = t.replace('/*IDJS*/', IDJS)
    for key, v in {'b': B, 'n': E(name), 'io': ico('out'), 'is': ico('search'), 'ia': ico('spark'), 'ix': ico('x'), 'iw': ico('arrow'),
                   'pts': ''.join('<option%s>%s</option>' % (' selected' if p[0] == name else '', E(p[0])) for p in partners()),
                   'quickTime': ''.join('<option value="%s">%s qua</option>' % (v,v) for v in TIMES),
                   'tcs': ''.join('<button type=button data-t="%s">%s</button>' % (x, x) for x in TIMES),
                   'ns': str(len(searches(name))), 'fav': '<div class=cd><h3>Bộ lọc đã lưu</h3><div style="max-height:280px;overflow:auto">%s</div><a class=allSaved href="%s/ask?name=%s&amp;view=saved">Xem tất cả →</a></div>' % (fav or '<p style="margin:0;opacity:.65">Chưa có mục nào. Ở màn hình kết quả (Log Explorer), bấm Lưu bộ lọc để lưu truy vấn và phạm vi tìm kiếm.</p>',B,urllib.parse.quote(name)), 'nh': str(len(hist)), 'srch': srch, 'hist': ''.join(hist),
                   'secs': json.dumps(SECS, ensure_ascii=False), 'startAI': 'true' if ai else 'false', 'nj': json.dumps(name), 'bj': json.dumps(B),
                   's': js(streams)}.items():
        t = t.replace('@%s@' % key, v)
    return CSS + PCSS + ACSS + navigation(name, 'lookup') + t


RCSS = """<style>
body{max-width:none;margin:0;padding:10px 14px;height:100vh;box-sizing:border-box;display:flex;flex-direction:column;gap:10px}
[hidden]{display:none!important}.ic{width:1.15em;height:1.15em;vertical-align:-.2em;flex:none}
.hd{border:1px solid var(--line);border-radius:12px;background:var(--sf);padding:10px 12px;display:flex;flex-direction:column;gap:9px}.hd form{margin:0}
.top,.hr2,.hr3{display:flex;align-items:center;gap:10px;min-width:0}.top>.btn{padding:6px 9px;display:inline-flex}.ttl{font-weight:700;font-size:16px;white-space:nowrap}.vr{flex:none;width:1px;height:22px;background:#8886}
.sx{position:relative;display:inline-flex;align-items:center;gap:8px;border:1px solid var(--edge);border-radius:9px;padding:5px 26px 5px 10px;margin:0;font-size:13.5px;min-height:38px;box-sizing:border-box;cursor:pointer;min-width:0;white-space:nowrap;text-align:left;background:none}.sx:hover{background:var(--hover);border-color:var(--accent)}
.sx::after{content:"";position:absolute;right:10px;top:50%;width:6px;height:6px;border-right:1.5px solid;border-bottom:1.5px solid;transform:translateY(-70%) rotate(45deg);opacity:.7}
.sx select{-webkit-appearance:none;appearance:none;background:none;border:0;color:inherit;font:inherit;font-weight:600;padding:0;margin:0;width:auto;cursor:pointer;outline:0}
.c1,.c2{flex:0 1 auto}.sx{--c:#8b8b8b;border-color:color-mix(in srgb,var(--c) 45%,transparent);background:color-mix(in srgb,var(--c) 11%,transparent)}.sx:hover{border-color:var(--c);background:color-mix(in srgb,var(--c) 20%,transparent)}.sx>svg,.sx::after,.sx .two small{color:var(--c);opacity:1}.sx.c0{--c:var(--bl)}.sx.c1{--c:var(--pu)}.sx.c2{--c:var(--am)}.two{display:flex;flex-direction:column;line-height:1.25;min-width:0}.two small{font-size:11.5px;opacity:.65}.two b{font-weight:600;overflow:hidden;text-overflow:ellipsis}.c2 select{position:absolute;inset:0;width:100%;height:100%;opacity:0}
.pop{position:fixed;z-index:30;background:var(--sf);border:1px solid var(--edge);border-radius:12px;padding:12px;box-shadow:0 14px 44px #000a;width:340px;display:flex;flex-direction:column;gap:10px}.pop label{font-size:13px}#sl{max-height:46vh;overflow:auto;display:flex;flex-direction:column}#sl label{display:flex;gap:8px;padding:6px 4px;font-size:13.5px;cursor:pointer;align-items:center;border-radius:6px}#sl label:hover{background:var(--hover)}#sl input{width:auto;margin:0}.pr2{display:flex;gap:8px;align-items:center}#dash{flex:1;overflow:auto;padding:16px 18px;gap:14px}#dash h3{margin:0;font-size:14px}#dash h3 small{font-weight:400;opacity:.6;margin-left:8px}.dch{display:grid;grid-template-columns:132px 250px minmax(0,1fr);gap:18px;align-items:center}.dn{width:132px}.dn circle{cursor:pointer}.dn text{fill:currentColor;font-size:6.5px;font-weight:700}.dn text.s{font-size:3px;font-weight:400;opacity:.6}.dlg{display:flex;flex-direction:column;gap:2px}.dab{all:unset;display:grid;grid-template-columns:230px minmax(0,1fr) auto;gap:14px;align-items:center;box-sizing:border-box;width:100%;padding:6px 10px;border-radius:8px;cursor:pointer;font-size:13px;border:1px solid transparent}.dab:hover{background:var(--hover)}.dab.on{border-color:var(--accent);background:var(--tint)}.dab b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dab .br{display:flex;height:10px;border-radius:3px;overflow:hidden}.dab u{display:block}.ew{min-width:0;position:relative}.etip{display:none;position:absolute;left:0;top:100%;z-index:20;width:max-content;max-width:min(760px,70vw);grid-template-columns:auto minmax(0,1fr) auto auto;gap:6px 14px;align-items:baseline;padding:10px 14px;background:var(--sf);border:1px solid var(--edge);border-radius:10px;box-shadow:0 10px 30px #0008;font-size:12.5px;cursor:default}.ew:hover .etip{display:grid}.etip i{font-style:normal;font-size:11px;opacity:.55;text-transform:uppercase;letter-spacing:.04em}.etip .ea{color:var(--bl);font-weight:600}.etip .ep{font-family:ui-monospace,Menlo,monospace;font-size:12px;word-break:break-all}.etip .en{font-weight:700;text-align:right;color:var(--am)}.etip .et{opacity:.75;white-space:nowrap;font-variant-numeric:tabular-nums}.etip em{grid-column:1/-1;font-style:normal;opacity:.6}.dab span:last-child{font-variant-numeric:tabular-nums}.dab small{opacity:.6;margin-left:6px}.dsb{all:unset;display:flex;gap:10px;align-items:center;box-sizing:border-box;padding:6px 10px;border-radius:8px;cursor:pointer;font-size:13px;border:1px solid transparent}.dsb:hover{background:var(--hover)}.dsb.on{border-color:var(--c);background:color-mix(in srgb,var(--c) 12%,transparent)}.dsb b{color:var(--c);flex:1}.dsb b::before{content:"";display:inline-block;width:9px;height:9px;border-radius:3px;background:var(--c);margin-right:8px}.dsb span{font-variant-numeric:tabular-nums}.dsb span small{opacity:.6;margin-left:6px}.dtl{display:flex;flex-direction:column;gap:4px;min-width:0}.dtl div{display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted)}.dtl svg{height:104px;width:100%;border-bottom:1px solid var(--line)}.dsl{float:right;font-size:12.5px;font-weight:400;color:var(--muted)}.dsl select{width:auto;font-size:12.5px;padding:2px 6px;margin-left:6px}.dsl input{width:84px;font-size:12.5px;padding:2px 6px;margin:0 4px 0 6px}.dt th i{font-style:normal;opacity:.45}.dt th sup{font-size:9px;margin-left:1px}.dsr{all:unset;float:right;cursor:pointer;color:var(--bl);font-size:12.5px;font-weight:400;margin:3px 16px 0 0}.dsr:hover{text-decoration:underline}.dt{width:100%;border-collapse:collapse;font-size:13px}.dt th{text-align:right;font-size:12px;font-weight:600;color:var(--muted);padding:7px 10px;border-bottom:1px solid var(--line);cursor:pointer;white-space:nowrap;position:sticky;top:-16px;background:var(--sf)}.dt th:first-child,.dt td:first-child{text-align:left}.dt th.on{color:var(--bl)}.dt th:first-child{width:100%}.dt td{padding:7px 10px;border-bottom:1px solid var(--hover);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.dt td:first-child{font:12.5px ui-monospace,Menlo,monospace;white-space:normal;word-break:break-all}.dt tr:hover td{background:var(--hover)}.dt td[data-s]{cursor:pointer}.dt td[data-s]:hover{text-decoration:underline}.dt .z{opacity:.3}.pop.cm{width:auto;padding:5px;gap:0;border-radius:9px}.cm button{all:unset;padding:6px 12px;font-size:13px;border-radius:6px;cursor:pointer;white-space:nowrap}.cm button:hover{background:var(--action);color:var(--ink)}.code .js,.code .jn{cursor:pointer}.code .js:hover,.code .jn:hover{text-decoration:underline}.gh{padding:6px 12px;font-size:12px;color:var(--muted);background:linear-gradient(var(--hover),var(--hover)),var(--sf);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:1}
.sq{flex:1;min-width:160px;position:relative;display:block}.sq .ic{position:absolute;left:12px;top:11px;opacity:.6}.sq input{padding-left:38px;padding-right:40px}.sq input:focus{border-color:var(--accent);outline:0;box-shadow:0 0 0 2px var(--tint)}.sq .sb{position:absolute;left:0;top:0;height:100%;width:38px;min-height:0;background:none;border:0;padding:0;margin:0;cursor:pointer;z-index:1}.sq .sb:hover .ic{opacity:1}
.sq kbd{position:absolute;right:9px;top:50%;transform:translateY(-50%);font:12px ui-monospace,Menlo,monospace;border:1px solid var(--edge);border-radius:5px;padding:1px 6px;opacity:.6;pointer-events:none}
.b,.hd button{display:inline-flex;gap:7px;align-items:center}.hr3{font-size:13.5px}#cnt{white-space:nowrap;opacity:.9}.up{display:inline-flex;gap:6px;align-items:center;opacity:.7;font-size:12.5px;white-space:nowrap}
#ar{width:auto;padding:4px 8px;font-size:13px}#ar.on{background-color:var(--successBg);border-color:var(--gn);color:var(--gn)}
.mdt{border:0;gap:18px}.mdt button{font-size:14px;padding:6px 0;white-space:nowrap}
.fc .on{background:var(--tint);color:var(--bl);box-shadow:inset 0 0 0 1px var(--bl);opacity:1;font-weight:600}
@media(max-width:980px){.ttl,.ttl+.vr{display:none}}
.note{font-size:12.5px;opacity:.65;margin:-4px 2px 0}
.g3{flex:1;min-height:0}
.rc{display:flex;flex-direction:column;min-height:0;min-width:0}.mp{flex:1;min-height:130px}#dp{flex:none;height:44%;min-height:110px;max-height:calc(100% - 150px)}
.spl{flex:none;height:10px;cursor:row-resize;display:flex;align-items:center;justify-content:center;touch-action:none}.spl::after{content:"";width:34px;height:3px;border-top:1px solid var(--edge);border-bottom:1px solid var(--edge)}.spl:hover::after{border-color:var(--accent)}
.pane{border:1px solid var(--line);border-radius:12px;background:var(--sf);display:flex;flex-direction:column;min-height:0;min-width:0;overflow:hidden}
.ph{padding:10px 12px;border-bottom:1px solid var(--line);display:flex;flex-direction:column;gap:8px}.pr{display:flex;gap:8px;align-items:center;flex-wrap:wrap;min-width:0}
.ph h2{margin:0;font-size:17px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0;flex:0 1 auto}#mh>.pr:first-child{flex-wrap:nowrap}#mh .b,#mk,#mk .bd{flex:none}#mk{flex-wrap:nowrap}.ph h3{margin:0;font-size:16px}
.sub{margin:0;font-size:12.5px;opacity:.85;gap:3px 16px}.sub .pth{font-family:ui-monospace,Menlo,monospace;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}.sub .id{display:inline-flex;gap:5px;align-items:center;white-space:nowrap}.sub .id:hover{text-decoration:underline}.sub svg{width:12px;height:12px}
.fi{position:relative;flex:1;min-width:110px}.fi .ic{position:absolute;left:10px;top:8px;opacity:.6}.fi input{padding:5px 10px 5px 34px;font-size:13.5px}
.tb{padding:8px 12px;border-bottom:1px solid var(--line)}.tb>b{white-space:nowrap;font-size:14px}
.sc{flex:1;overflow:auto;min-height:0}.pf{padding:6px 12px;border-top:1px solid var(--line);font-size:12.5px;display:flex;gap:10px;align-items:center;opacity:.9}.pf span{flex:1}
#tpf{justify-content:center}#tpf span{flex:none;font-variant-numeric:tabular-nums}
#pgr{display:flex;gap:4px;align-items:center}#pgr span{flex:none;opacity:.6}#pgr button{padding:2px 8px;min-width:28px;font-size:12.5px}#pgr .on{background:var(--action);border-color:var(--action);color:var(--ink)}
.sm{padding:4px 10px;font-size:13px}.fc{display:flex;gap:6px;flex-wrap:wrap}.fc button{padding:4px 10px;font-size:13px}
.pill{padding:2px 10px;border-radius:99px;background:var(--hover);border:1px solid var(--line);font-size:13px;font-weight:600}
.id{font:12.5px ui-monospace,Menlo,monospace;color:var(--bl);cursor:pointer}
.bd{font-size:11.5px;font-weight:600;padding:2px 8px;border-radius:6px;white-space:nowrap}.bd.ok{background:var(--successBg);color:var(--gn)}.bd.bad{background:var(--errorBg);color:var(--rd)}.bd.warn{background:var(--warnBg);color:var(--am)}.bd.unk,.bd.inf{background:#8883}.bd.inf{color:var(--info);background:var(--infoBg)}
.lr{display:grid;width:100%;box-sizing:border-box;text-align:left;border:0;border-bottom:1px solid var(--line);border-radius:0;white-space:normal;font-size:13.5px}
.lr{grid-template-columns:88px 70px minmax(0,1fr) var(--aw,132px) 72px;gap:0 8px;padding:6px 12px;align-items:center;font-size:13px}.lr>*{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.lr time{font-variant-numeric:tabular-nums;opacity:.85}.lr .lv{display:flex;gap:6px;align-items:center}.lr i{flex:none;width:8px;height:8px;border-radius:9px;background:var(--info)}.lr.w i{background:var(--am)}.lr.e i{background:var(--rd)}.lr.hit{background:var(--warnBg)}
.lr b{font-weight:500}.lr b small{opacity:.55;font:11.5px ui-monospace,Menlo,monospace}.lr .sv{opacity:.75}.lr .du{text-align:right;font-variant-numeric:tabular-nums;opacity:.85}
.lh .ap{position:relative;padding-left:10px;margin-left:-10px}.rz{position:absolute;left:0;top:-4px;bottom:-4px;width:9px;cursor:col-resize;border-left:2px solid var(--edge);touch-action:none}.rz:hover{border-color:var(--accent)}
.lh,.lh:hover{font-size:12px;font-weight:600;opacity:.65;padding:5px 12px;background:none;cursor:default}
.lose{display:flex;gap:8px;align-items:center;width:100%;box-sizing:border-box;border:0;border-top:1px solid var(--line);border-radius:0;padding:9px 12px;font-size:13px;text-align:left}.lose span{flex:1}.lose.on{background:var(--tint)}
.emp{padding:20px 14px;opacity:.6;font-size:13.5px}
.dh{padding:6px 12px;border-bottom:1px solid var(--line);flex-wrap:nowrap}.dh h3{margin:0;font-size:12.5px;letter-spacing:.06em}.dh span{font-size:13px;white-space:nowrap}
#dp .bdy{padding:10px 12px;overflow:auto;flex:1;min-height:0}#dp h2{font-size:16px;margin:0 0 6px;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.ti>.stp{grid-column:1/-1;border-left:3px solid var(--rd);padding-left:8px;font-size:12px;text-align:left;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow-wrap:anywhere}.ti>.stp b{white-space:normal}.stp.rj{border-color:var(--am)}
.sum,.dsum{padding:8px 12px;border-radius:8px;border:1px solid color-mix(in srgb,var(--rd) 46%,transparent);background:var(--errorBg);font-size:13px}.sum{display:grid;grid-template-columns:auto minmax(0,1fr);gap:3px 14px;cursor:pointer}.sum.rj{border-color:color-mix(in srgb,var(--am) 46%,transparent);background:var(--warnBg)}.sum>b{grid-column:1/-1}.sum>span{opacity:.65}.sum>div{overflow-wrap:anywhere}
.dsum{margin:0 0 14px;font-size:14px}.dsum.ok{border-color:color-mix(in srgb,var(--gn) 46%,transparent);background:var(--successBg)}.dsum small{display:block;opacity:.7;margin-top:2px}.dsum button{display:block;margin-top:4px;padding:0;border:0;background:none;color:var(--bl);font:inherit;cursor:pointer;text-align:left}
.al{display:flex;gap:10px;margin:6px 0;padding:7px 10px;border-radius:8px;font-size:13px;overflow-wrap:anywhere;white-space:pre-wrap;max-height:6em;overflow:auto}.al.e{border:1px solid color-mix(in srgb,var(--rd) 46%,transparent);background:var(--errorBg)}.al.w{border:1px solid color-mix(in srgb,var(--am) 46%,transparent);background:var(--warnBg)}
.meta{font-size:12.5px;opacity:.75;margin:4px 0;overflow-wrap:anywhere}
.kv{display:grid;grid-template-columns:auto minmax(0,1fr);gap:0 16px;font-size:13px;margin:0 0 10px}.kv>*{padding:6px 0;border-bottom:1px solid var(--line)}.kv span{opacity:.65}.kv b{font:12.5px ui-monospace,Menlo,monospace;overflow-wrap:anywhere}
.tabs{display:flex;gap:16px;border-bottom:1px solid var(--line)}.tabs button{border:0;border-radius:0;padding:6px 0;opacity:.65;font-size:13.5px}.tabs .on{opacity:1;color:var(--bl);font-weight:600;box-shadow:inset 0 -2px var(--bl)}
.ph .tabs{border:0;margin-bottom:-10px}.tbr{border-bottom:1px solid var(--line);margin:4px 0 8px;gap:6px;flex-wrap:nowrap}.tbr .tabs{border:0;gap:14px}.tbr .b{flex:none}
.code{margin:0;padding:8px 10px 8px 0;font:12.5px/1.5 ui-monospace,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere;counter-reset:l;border:1px solid var(--line);border-radius:8px}
.fo{text-indent:0;position:absolute;left:3em;width:1.1em;text-align:center;cursor:pointer;opacity:.55;text-decoration:none}.fo:hover{opacity:1}.fo::before{content:"▾"}.cl>.fo::before{content:"▸"}.cl::after{content:" … ";opacity:.55}
.code>div{counter-increment:l;--in:min(var(--d,0ch)/2,14ch);padding-left:calc(4.3em + var(--in));text-indent:calc(-1*var(--d,0ch));position:relative;min-height:1.5em}.code>div::before{text-indent:0;content:counter(l);position:absolute;left:0;width:2.8em;text-align:right;opacity:.4;-webkit-user-select:none;user-select:none}
.jk{color:var(--info)}.js{color:var(--bl)}.jn{color:var(--pu)}.jb{color:var(--slow)}
.pl{border:1px solid var(--line);border-radius:8px;margin-bottom:10px}.pl>div:first-child{padding:6px 10px;font-size:12.5px;font-weight:600;border-bottom:1px solid var(--line)}.pl .code{border:0}
.ft{font-size:12.5px;opacity:.8;display:flex;gap:12px;align-items:center;padding:0 4px}.ft a{cursor:pointer;color:var(--bl);font-weight:600}
.top>.btn,.sm:not(.p),.nv button,.da button:not(.p),.fc button,.lose{background:var(--tint);border-color:var(--bl);color:var(--bl);font-weight:600}
.top>.btn:hover,.sm:not(.p):hover,.nv button:hover,.da button:not(.p):hover,.lose:hover{background:var(--tint)}
.fc [data-v=e]{background:var(--errorBg);border-color:color-mix(in srgb,var(--rd) 46%,transparent);color:var(--rd)}.fc [data-v=w]{background:var(--warnBg);border-color:color-mix(in srgb,var(--am) 46%,transparent);color:var(--am)}
.fc [data-v=e].on{background:color-mix(in srgb,var(--rd) 46%,transparent);color:var(--rd);box-shadow:inset 0 0 0 1px var(--rd)}.fc [data-v=w].on{background:color-mix(in srgb,var(--am) 46%,transparent);color:var(--am);box-shadow:inset 0 0 0 1px var(--am)}
#dx{background:var(--errorBg);border-color:color-mix(in srgb,var(--rd) 46%,transparent);color:var(--rd)}
mark{background:#f5c54266;color:inherit;border-radius:3px}
@media(max-width:1000px){.tb>b{display:none}}
/* Trace: co giãn trong cửa sổ mặc định 900 × 720, cả khi mở chi tiết */
#mh{flex:none;gap:5px;padding:9px 12px;max-height:44%;overflow:auto}
#mh>.pr:first-child,#mk{flex-wrap:wrap}
#mh #mn{font-size:15px;max-width:100%;flex:1 1 145px}
#mh .sub{gap:3px 12px}
#mh .id{overflow:hidden;max-width:100%;text-overflow:ellipsis}
#mh #mk{max-width:100%;gap:5px}
#mh #mp .pth{max-width:100%}
#msum{display:flex;align-items:center;gap:5px 10px;flex-wrap:wrap}
#msum button{overflow:hidden;text-overflow:ellipsis;max-width:100%;font-size:12px;padding:3px 8px}
#msum .failure{color:var(--rd);background:var(--errorBg);border-color:color-mix(in srgb,var(--rd) 46%,transparent)}
#msum .cost{color:var(--bl);background:var(--tint);border-color:var(--bl)}
#msum .warn{font-size:12px;color:var(--am);font-weight:500}
#msum .origin{font-size:12px;opacity:.78}
#msum .cost,#msum .failure{flex:0 1 auto;text-align:left}
#mp .total{font-weight:650;font-variant-numeric:tabular-nums;color:var(--bl)}
#flow{font-weight:600}
#timeaxis,.water{display:grid;grid-template-columns:minmax(120px,1fr) minmax(130px,1.18fr) 79px;align-items:center;gap:12px;padding:6px 12px}
#timeaxis{font-size:11.5px;border-bottom:1px solid var(--line);opacity:.78}
#timeaxis>span:last-child,.water .du{text-align:right}
#timeaxis .ruler{display:flex;justify-content:space-between;font-variant-numeric:tabular-nums}
.water .track{background:repeating-linear-gradient(90deg,#8883 0 1px,transparent 1px 25%);height:32px;position:relative}
.water .bar{position:absolute;top:10px;height:12px;min-width:3px;border-radius:3px;background:var(--bl)}
.water.e .bar{background:var(--rd)}.water.w .bar{background:var(--am)}
.water.main{background:var(--tint)}.water.main .bar{height:8px;top:12px}
.water.main.e .bar{background:var(--rd)}.water:hover{background:var(--hover)}.water.on{background:var(--tint)}
.water .svc>small,.water .svc>b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.water .svc>small{font-size:11.5px;opacity:.82}
.water .svc>b{font-weight:600}
.water .du{font-weight:600;font-size:12.5px}
.water.e .du,.water.e small{color:var(--rd);opacity:1}
.water.w .du{color:var(--am)}
.water .unknown{font-size:11px;opacity:.7}
#axisnote{font-size:11px;opacity:.75;padding:4px 12px;border-bottom:1px solid var(--line)}
#mh .b{font-size:12.5px;padding:4px 8px}
#mh .b svg{flex:none}
#ll{min-height:55px}
.tb{gap:6px;padding:6px 12px}
.tb .sm,.tb .fc button{font-size:12.5px;padding:4px 7px}
#mf{flex-wrap:wrap;padding:5px 12px;font-size:12px}
#mf #mfn{flex:1 1 160px}
#mf #more{white-space:normal}
#ll .lr:not(.water),.mp .lh{grid-template-columns:96px 68px minmax(0,1fr) minmax(60px,min(var(--aw,132px),22%)) 71px}
.tbr{flex-wrap:wrap}
#dp{max-height:calc(100% - 275px)}
#dp .bdy{padding-top:6px}
#dp h2{font-size:14px}
#dp .al{max-height:3em;overflow:auto}
#dp .meta{margin-bottom:4px}
.hr3{flex-wrap:wrap;gap:7px}
.hr3 #tapp{min-width:0;max-width:150px!important}
#mh #cid{display:inline-block;vertical-align:bottom}
@media(max-width:1080px){
 .hr3 .up svg,.hr3 #rb svg,#mh .b svg,.hr3 .vr{display:none}
 .hr3 .mdt{gap:10px}.hr3,.hr3 .mdt button,#ar,.hr3 #rb{font-size:12px}
 .hr3 #tapp{max-width:105px!important;font-size:12px;padding:5px}
}
@media(max-height:760px){
 .hd{gap:5px;padding:7px 10px}
 body{gap:6px;padding:6px 9px}
 #dp{height:40%}
 #mh{max-height:39%}
}
/* Tên và trạng thái chung một hàng, thu gọn thao tác phụ ở khung hẹp. */
#mh #fs svg{display:block}
#mh #fs{padding:4px}
#mh #mn{flex:1 1 90px}
#mh #mk{gap:3px}
#mh>.pr:first-child{gap:6px}
#mh #mp{flex-wrap:nowrap;gap:9px}
#mh #mp .pth{flex:0 1 auto;min-width:0}
#mh #mp .id{flex:0 1 auto;min-width:95px}
#mh #mp>span:last-child{flex:none}
#mh #msum{flex-wrap:nowrap;gap:5px}
#msum .warn{flex:none}
#msum button{min-width:0}
.mp{container-type:inline-size}
@container (max-width:720px){
  #mh #mr,#mh #ma{font-size:0;padding:6px;gap:0}
  #mh #ma svg,#mh #mr svg{display:block;font-size:13px}
  #mh .pr:first-child>span[style]{display:none}
  #mh #mp .id{max-width:135px}
  #mh #msum .origin{display:none}
  #mh #mp .pth{flex:1 1 auto}
  #mh #mk .bd+.bd{display:none}
  #mh #mk .bd{padding:3px 5px}
  #mh #mn{font-size:14px}
  #msum .origin,#msum .warn{font-size:11.5px}
  #msum .warn{flex:0 1 auto;max-width:40%}
  #msum .cost{max-width:38%}
  #axisnote{font-size:10.5px}
}
#dp .tbr{gap:5px}
#dp .tbr .tabs{gap:10px}
#dp .tbr button{font-size:12.5px}
#dp .tbr .b{padding:4px 7px;gap:4px}
#dp .al{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:4px 8px;margin:3px 0;font-size:12px}
#dp .al span{overflow:hidden;text-overflow:ellipsis}
#dp h2{margin-bottom:2px}
#dp .meta{margin:2px 0;overflow-wrap:anywhere}
#dp .tbr .b svg{display:none}
@media(max-width:800px){#dp .tbr .b svg{display:block;font-size:13px}#dp .tbr .b{font-size:0;gap:0}}
#inspect{width:min(1000px,92vw);height:min(780px,87vh);box-sizing:border-box;border:1px solid var(--edge);border-radius:14px;background:var(--sf);color:var(--text);padding:0;box-shadow:0 16px 60px #0004}
#inspect[open]{display:flex;flex-direction:column}
#inspect::backdrop{background:#10182866}
#inspect h3{font-size:16px;margin:0}
.insHead,.insBar{padding:10px 14px;border-bottom:1px solid var(--line)}
.insBar select,.insBar input{width:auto;font-size:13px;padding:6px 9px}
#insFilter{flex:1;min-width:165px}
#insStatus{font-size:13px;padding:6px 14px;overflow-wrap:anywhere;background:var(--hover)}
#insStatus:empty{display:none}
#insCount{font-size:12.5px;font-variant-numeric:tabular-nums}
#insList,#insRaw{flex:1;min-height:0;overflow:auto}
#insRaw{white-space:pre-wrap;overflow-wrap:anywhere;padding:12px 16px;font:12.5px/1.6 ui-monospace,Menlo,monospace;margin:0;user-select:text;-webkit-user-select:text}
#insList .insRow{display:grid;align-items:start;grid-template-columns:100px minmax(105px,22%) minmax(0,1fr);gap:12px;width:100%;border:none;border-radius:0;border-bottom:1px solid var(--line);white-space:normal;text-align:left;font-size:13px;padding:9px 14px;overflow-wrap:anywhere}
#insList .insRow:hover{background:var(--hover)}
#insList .insRow.sel{background:var(--tint);box-shadow:inset 3px 0 var(--bl)}
.insRow time{font-variant-numeric:tabular-nums}
.insRow small{display:block;color:var(--bl)}
#proof{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:center;color:inherit;font-size:12px;line-height:1.35;font-variant-numeric:tabular-nums}
#proof button{padding:1px 6px;font-size:12px;border-color:var(--am);color:var(--am)}
#proof strong{color:var(--bl)}
#proof .pending{color:var(--am)}
#dp .dh{flex-wrap:wrap;gap:5px}
#dp .dh .sm{font-size:12.5px;padding:4px 8px}
#dp .tabs{flex-wrap:wrap}
#mh{max-height:48%}
#mh #msum .warn{max-width:100%;white-space:normal}
#mh #msum{flex-wrap:wrap}
#mh #msum .cost,#mh #msum .failure{max-width:45%}
#mh #msum .warn{flex-basis:100%}
#proof .read{font-weight:600}
@media(max-width:1040px){
#dp .dh h3{font-size:11px}
#dp .dh .sm{padding:3px 5px;font-size:12px}
#dp .dh #dpn{font-size:11px}
#mh #msum .cost,#mh #msum .failure{min-width:0;flex:0 1 auto}
#mh #msum{flex-wrap:nowrap}
#mh #msum .warn{flex-basis:auto}
}
#ll .lr time{font-variant-numeric:tabular-nums;font-size:12px}
#mh.partial #mp{flex-wrap:wrap;gap:3px 12px}
#mh.partial #mp .pth{font-family:inherit;flex:none}
#mh.partial #mp .total{color:inherit}
#mh.partial #msum{flex-wrap:wrap}
#mh #msum .later{color:inherit;background:var(--hover);border-color:#8885}
#proof .byService{display:flex;flex:1 1 auto;min-width:0;gap:5px;overflow-x:auto;max-width:100%}
#proof .byService button{flex:none;font-size:12px;color:var(--bl);border-color:var(--bl);padding:2px 8px;background:var(--tint)}
#proof .byService [aria-pressed=true]{background:var(--action);color:var(--ink)}
#proof .byService [aria-pressed=true]::after{content:" ×"}
</style>"""

RJS = r"""<script>
const $=i=>document.getElementById(i),IC=n=>$('ic-'+n).innerHTML;
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const QR=/^[\w.-]{3,}$/.test(D.q)?D.q:'',hl=s=>QR?String(s==null?'':s).split(QR).map(esc).join('<mark>'+QR+'</mark>'):esc(s);   // tô trước khi thoát HTML: tìm "quot" / "amp" không được cắt ngang &quot; &amp;
const short=id=>id.length>16?id.slice(0,8)+'…'+id.slice(-4):id;
const KD={ok:['ok','✓ Thành công'],bad:['bad','✕ Thất bại'],unk:['unk','? Chưa rõ']},LV={i:['INFO','inf'],w:['WARN','warn'],e:['ERROR','bad']};
const SL={SUCCESS:'Thành công',BUSINESS_ERROR:'Lỗi nghiệp vụ',ERROR:'Lỗi kỹ thuật'},cls=t=>t.kind=='bad'?SL[t.st=='BUSINESS_ERROR'?t.st:'ERROR']:KD[t.kind][1].slice(2);
// lý do hệ thống ghi: câu báo lỗi trong response (cùng field với "Lỗi là gì" của Dashboard), không có thì exception / dòng đầu
// ponytail: chỉ đọc message ở tầng ngoài cùng của response; response lồng sâu hơn thì hiện nguyên JSON rút gọn
const why=x=>{const A=x.api;let r=A?A.Response||'':x.m;if(A&&r)try{const j=JSON.parse(r),k=['message','toastMessage','errorReason'].find(k=>j&&j[k]);if(k)return String(j[k]);r=JSON.stringify(j)}catch(e){}return ((x.ex||'').split('\n').pop()||r.split('\n')[0]||'(log không ghi lý do)').slice(0,200)};
// báo cáo dán vào ticket: các bước theo thời gian, lý do của lỗi đầu tiên, link log
function rep(t){const f=t.fl,d=new Date(t.at),z=n=>('0'+n).slice(-2),o=-d.getTimezoneOffset()/60,S=t.logs.filter(x=>x.api||x.lv=='e'),lk=(t.entry||f||t.logs[t.logs.length-1]).lk;
  const root=t.entry;return `[Graylog] ${t.name} — ${cls(t)}\nMôi trường: ${af.name.value} · ${z(d.getDate())}/${z(d.getMonth()+1)}/${d.getFullYear()} ${clock(t.at).slice(0,8)} (GMT${o<0?'':'+'}${o})\nID: ${t.id}\nPhạm vi: ${t.issue||"Trong giờ đã chọn"}\nAPI chính: ${root?root.api.URL.split("?")[0]+" · "+fmtMs(root.ms)+" · "+(t.st||"Chưa rõ"):"Chưa xác định"+(t.dur?" · "+t.dur+" (chưa biết tổng thời gian)":"")}\nCác bước đã ghi nhận:\n`+
    S.slice(0,30).map((x,i)=>{const u=x.api?x.api.URL.replace(/^(\S+ )\w+:\/\/[^\/]+/,'$1').split('?')[0]:'';return `  ${i+1}. ${x.sv} · ${x.ti} · ${fmtMs(x.ms)} — ${x.lv=='e'?(x.api&&x.api.Status=='BUSINESS_ERROR'?'BUSINESS_ERROR':'ERROR'):x.api&&x.api.Status||'Chưa rõ'}${x.lv=='e'&&u&&u!=x.ti?' ('+u+')':''}`}).join('\n')+(S.length>30?`\n  … và ${S.length-30} bước khác`:'')+
    `\nKết quả thực tế: ${cls(t)}${root&&root.lv=='e'?' · '+why(root):''}${f?'\nLỗi đầu tiên ghi nhận: '+f.ti+' · '+why(f):''}\nKết quả mong đợi: `+(D.u&&lk?`\nLog: ${D.u}/messages/${lk}`:'')}
// log API -> lệnh curl (dán vào Postman: Import > Raw text). Header trong log dạng [tên:"giá trị", …] (Spring) hoặc JSON
// bỏ header do proxy / tầng truyền tải tự sinh (gửi lại sẽ sai độ dài hoặc sai host); còn lại ghi nguyên, người dùng tự đổi giá trị
function curl(A){const q=v=>"'"+String(v).replace(/'/g,"'\\''")+"'",[m,...u]=A.URL.split(' '),h=(A.Headers||'').trim();let H=[],b=A['Request Body']||'';
  try{const j=JSON.parse(h);if(j&&typeof j=='object'&&!Array.isArray(j))H=Object.entries(j).map(([k,v])=>[k,Array.isArray(v)?v.join(', '):String(v)])}catch(e){}
  if(!H.length)H=h.replace(/^\[|\]$/g,'').split(/, (?=[\w-]+:")/).map(p=>{const i=p.indexOf(':');return [p.slice(0,i),p.slice(i+1).replace(/^"|"$/g,'')]}).filter(x=>/^[\w-]+$/.test(x[0]));
  // Giữ nguyên chuỗi request. JSON.parse làm tròn ID lớn hơn 2^53.
  return ['curl -X '+m+' '+q(u.join(' '))].concat(H.filter(x=>!/^(content-length|host|accept-encoding|forwarded|x-forwarded-.*|x-real-ip)$/i.test(x[0])).map(x=>'-H '+q(x[0]+': '+x[1])),b&&!/^(GET|HEAD)$/.test(m)?['--data-raw '+q(b)]:[]).join(' \\\n  ')}
const LOOSE={id:'',name:'Log không có trace ID',path:'Xem riêng, không tự gán vào trace',full:1};
const ALL={id:'',name:'Tất cả log',path:'Mọi log trong kết quả, không gom theo trace',full:1};
let MD=0;
let ta='',APPS=[];   // ta: application đang lọc (trên các log đã tải)
// Mốc tương đối suy ra từ giờ ghi log. Không cộng các khoảng chạy song song.
let timeline=!!D.process,treeView=true;
const treeOn=()=>!!(treeView&&timeline&&cur?.id&&cur.calls?.length);
const timed=()=>treeOn()||!!(timeline&&cur&&cur.id&&cur.range);
let dsl=+localStorage.glslow||1000;
const speed=ms=>ms==null?'unknown':ms>=dsl?'slow':'normal';
const fmtMs=ms=>ms==null?'—':Number(ms.toFixed(2)).toLocaleString('vi-VN')+' ms';
// Bản ghi gốc và ngữ cảnh được tải riêng, không trộn log lân cận vào kết quả trace.
const inspector=(()=>{
  const dialog=$('inspect'),list=$('insList'),raw=$('insRaw'),filter=$('insFilter');
  let anchor='',ref='',mode='',rows=[],source='',info='',seq=0,controller=null,pages=[],next=null,saved=null;
  const status=text=>$('insStatus').textContent=text;
  const api=async(action,body)=>{
    const id=++seq;
    if(controller)controller.abort();
    controller=new AbortController();
    try{
      const res=await fetch(af.action.replace(/ask$/,action),{method:'POST',signal:controller.signal,
        body:new URLSearchParams({name:af.elements.namedItem('name').value,...body})});
      const data=await res.json();
      if(id!==seq)return;
      if(!res.ok||data.error){status(data.error||'Không lấy được dữ liệu.');return}
      return data;
    }catch(e){if(id===seq)status('Không kết nối được. Thử lại sau.')}
  };
  function controls(){
    const record=mode==='record',near=mode==='nearby';
    const context=saved?.mode||mode;
    $('insTitle').textContent=context==='nearby'?'Log lân cận':context==='record'?'Bản ghi gốc':'Bản ghi chưa ghép';
    $('insBack').hidden=!record||!saved;
    $('insOpen').hidden=$('insCopy').hidden=!record;
    $('insCopy').disabled=!source;
    $('insBar').hidden=!near&&saved?.mode!=='nearby';
    $('insPrev').disabled=pages.length<2;
    $('insNext').disabled=next==null;
    list.hidden=record&&!saved;raw.hidden=!record;
    dialog.classList.toggle('split',record&&!!saved);
    filter.placeholder=record?'Tìm tên field hoặc giá trị…':'Lọc theo service hoặc nội dung trong trang…';
  }
  function draw(){
    const term=filter.value.trim().toLowerCase();
    if(mode==='record'){
      const lines=source.split('\n');
      const hits=term?lines.filter(l=>l.toLowerCase().includes(term)):lines;
      const value=term?hits.join('\n'):source;
      raw.innerHTML=(saved?'<h3>Bản ghi gốc</h3>':'')+code(value);
      $('insCount').textContent=term?hits.length+' dòng khớp':info;
      raw.scrollTop=0;
    }else{
      const view=rows.filter(x=>!term||(x.sv+' '+x.title+' '+x.status).toLowerCase().includes(term));
      $('insCount').textContent=term?view.length+' / '+rows.length+' dòng trong trang':info;
      list.replaceChildren();
      const frag=document.createDocumentFragment();
      for(const x of view){
        const b=document.createElement('button'),d=new Date(x.time),time=Number.isNaN(d.valueOf())?'—':d.toTimeString().slice(0,8)+'.'+String(d.getMilliseconds()).padStart(3,'0');
        b.type='button';b.className='insRow'+(x.lk&&x.lk===anchor?' sel':'');
        b.disabled=!x.lk;
        const label=({3:'ERROR',4:'WARN',6:'INFO',7:'DEBUG'})[x.status]||x.status;
        b.innerHTML=`<time>${time}</time><span class="bd ${label==='ERROR'?'bad':label==='WARN'?'warn':'inf'}">${esc(label)}</span><span>${esc(x.title)}<small>${esc(x.sv)}</small></span>`;
        b.onclick=()=>{
          if(!saved)saved={mode,info,rows,term:filter.value,scroll:list.scrollTop,status:$('insStatus').textContent};
          list.querySelectorAll('.sel').forEach(node=>node.classList.remove('sel'));
          b.classList.add('sel');record(x.lk)
        };
        frag.append(b);
      }
      if(!view.length)list.textContent='Không có bản ghi khớp.';
      list.append(frag);
    }
  }
  function reset(type){
    ++seq;if(controller)controller.abort();
    mode=type;source='';info='';rows=[];filter.value='';status('');
    controls();draw();
    if(!dialog.open)dialog.showModal();
  }
  async function record(lk){
    ref=lk;reset('record');status('Đang tải các field gốc từ Graylog…');
    const d=await api('record',{ref});
    if(!d)return;
    source=d.raw;info=d.count+' field';status(ref);controls();draw();
  }
  async function nearby(){
    saved=null;next=null;reset('nearby');status('Đang tìm log xung quanh…');
    const offset=pages.at(-1),scope=$('insScope').value;
    const d=await api('nearby',{ref:anchor,scope,seconds:$('insSpan').value,offset});
    if(!d)return;
    rows=d.rows;next=d.next;
    info=rows.length+' khớp · đã đọc '+(offset+d.scanned)+' / '+(d.total??'?');
    status((d.partial?'Kết quả chưa đầy đủ. ':'')+'Giờ máy · mới nhất trước · có thể gồm request khác.');
    controls();draw();
    const here=list.querySelector('.sel');
    if(here)here.scrollIntoView({block:'center'});else list.scrollTop=0;
  }
  $('insScope').onchange=$('insSpan').onchange=()=>{pages=[0];nearby()};
  $('insPrev').onclick=()=>{pages.pop();nearby()};
  $('insNext').onclick=()=>{pages.push(next);nearby()};
  $('insCopy').onclick=()=>cp(source,$('insCopy'));
  $('insOpen').onclick=async()=>{const d=await api('open-record',{ref});if(d)status('Đã mở liên kết trong trình duyệt.')};
  $('insBack').onclick=()=>{
    const old=saved;saved=null;reset(old.mode);rows=old.rows;info=old.info;filter.value=old.term;
    status(old.status);controls();draw();list.scrollTop=old.scroll;
  };
  $('insClose').onclick=()=>dialog.close();
  dialog.onclose=()=>{++seq;if(controller)controller.abort();saved=null;rows=[];source='';list.replaceChildren();raw.textContent=''};
  filter.oninput=draw;
  return {
    original(lk){saved=null;record(lk)},
    around(x){anchor=x.lk;saved=null;pages=[0];$('insScope').value='service';$('insSpan').value='5';nearby()},
    unmatched(items){saved=null;anchor='';reset('unmatched');rows=items;info=rows.length+' bản ghi';status('Có từ khóa khớp nhưng chưa đủ căn cứ để ghép vào luồng.');draw()}
  };
})();
let serviceOnly='';
function proof(D=traceData()){
  const el=$('proof'),s=D.stats;
  el.hidden=!D.process||!s;el.replaceChildren();
  if(el.hidden)return;
  el.innerHTML=`<span class=read>Graylog · ${s.read} bản ghi đã đọc</span><span>${s.duplicates} bản trùng</span><strong>${s.visible} log trong luồng</strong>`;
  const un=s.unmatched||[];
  if(s.issue&&!un.length){const note=document.createElement('span');note.className='pending';note.textContent=s.issue;el.append(note)}
  if(un.length){
    const b=document.createElement('button');b.type='button';b.textContent=un.length+' chưa ghép · Xem';
    b.onclick=()=>inspector.unmatched(un);el.append(b);
  }else if(s.read){el.append('0 chưa ghép')}
  const counts=new Map();
  for(const t of D.T)for(const x of t.logs)if(x.sv)counts.set(x.sv,(counts.get(x.sv)||0)+1);
  if(!counts.has(serviceOnly))serviceOnly='';
  if(counts.size<2&&!serviceOnly)return;
  const bar=document.createElement('div');bar.className='byService';
  for(const [sv,count] of counts){
    const b=document.createElement('button');b.type='button';b.dataset.sv=sv;
    b.textContent=sv+' · '+count;b.title='Xem riêng '+count+' log của '+sv+' · Bấm lại để bỏ lọc';
    b.setAttribute('aria-pressed',String(serviceOnly===sv));
    b.onclick=()=>{
      if(DSH)setd(0);
      serviceOnly=sv===serviceOnly?'':sv;
      if(cur!==D.T[0]){tf='all';$('tq').value='';pick(D.T[0])}
      li=-1;rl(0);rd();$('ll').scrollTop=0;
    };
    bar.append(b);
  }
  el.append(bar);

}
const clock=v=>Number.isFinite(v)?new Date(v).toTimeString().slice(0,8)+'.'+String(new Date(v).getMilliseconds()).padStart(3,'0'):'—';
const day=v=>{const d=new Date(v),z=n=>String(n).padStart(2,'0');return z(d.getDate())+'/'+z(d.getMonth()+1)};
function prepareTimes(t){
  t.entry=t.logs.find(x=>x.root);
  const calls=t.logs.filter(x=>x.api&&x.ms!=null);
  t.slow=calls.filter(x=>!x.root).reduce((a,x)=>!a||x.ms>a.ms?x:a,null);
  for(const x of t.logs)x.start=x.k?Math.round(x.k*1000)-(x.ms||0):null;
  // Giờ của request = lúc bắt đầu. Log được ghi khi API chạy xong nên phải trừ thời lượng.
  t.at=t.entry?.start??Math.min(...t.logs.map(x=>x.start??Infinity));
  buildCallTree(t);
  const valid=t.logs.filter(x=>x.start!=null);
  if(!valid.length||!calls.length)return;
  const bounds=rows=>{
    const from=Math.min(...rows.map(x=>x.start)),to=Math.max(...rows.map(x=>Math.round(x.k*1000)));
    return {from,to,length:Math.max(1,to-from)};
  };
  t.range=bounds(valid);
  const apiRows=valid.filter(x=>x.api);
  if(apiRows.length&&t.logs.some(x=>!x.api))t.apiRange=bounds(apiRows);
}
function openStep(x){
  if(serviceOnly!==x.sv)serviceOnly='';
  if(treeOn()&&!x.api)treeView=false;
  for(let p=x.caller;p;p=p.caller)p.folded=false;
  lf='all';$('lq').value='';sel(cur.logs.indexOf(x));
}
function overview(t){
  const D=traceData();
  const panel=$('msum');panel.replaceChildren();
  const button=(label,style,x)=>{
    const b=document.createElement('button');b.type='button';b.className=style;
    b.textContent=label;b.title=label;b.onclick=()=>openStep(x);panel.append(b);
  };
  const info=(label,style)=>{const e=document.createElement('span');e.className=style;e.textContent=label;panel.append(e)};
  if(t.issue&&!D.process)info(t.issue==='Đang lọc service'?'Đang lọc dịch vụ':t.issue,'warn');
  else if(D.process)info('Tất cả stream · theo ID','origin');
  if(t.entry)button('API chính · '+(t.issue&&t.st?t.st:t.entry.sv||t.entry.ti),'cost',t.entry);
  if(t.slow)button('Bước lâu nhất · '+fmtMs(t.slow.ms)+' · '+t.slow.ti,'cost',t.slow);
  if(t.fl){
    const x=t.fl,step=x.api&&x.api.Step;
    button((step?'Lỗi ở bước #'+step:'Lỗi đầu tiên')+' · '+(x.api?x.ti+' · ':'')+why(x)+' · '+x.sv,'failure',x);
    if(!t.entry&&x.api&&x.k&&x.sv&&t.id){
      const after=t.logs.filter(y=>y.sv===x.sv&&y.k>x.k&&y.api&&y.api.Status==='SUCCESS');
      if(after.length)button('Sau lỗi · '+after.length+' bước thành công','later',after[0]);
    }
  }
  panel.hidden=!panel.childElementCount;
}
function axis(){
  const on=timed();
  const tree=treeOn();
  $('views').hidden=!cur?.id||!cur.calls?.length;
  $('timeTab').hidden=!cur?.range;
  $('rc').classList.toggle('treeMode',tree);
  $('treeTab').classList.toggle('on',tree);
  $('treeTab').setAttribute('aria-pressed',String(tree));
  $('timeTab').classList.toggle('on',on&&!tree);
  $('treeMeta').hidden=!tree;
  if(tree){
    const other=cur.logs.length-cur.calls.length;
    $('treeInfo').textContent=[cur.calls.length+' API',cur.estimated?'≈ '+cur.estimated+' liên kết suy đoán':'',cur.unlinked?cur.unlinked+' chưa rõ cha':'',
      cur.hot&&cur.calls.length>1?'Lâu nhất: '+cur.hot.sv+' · Duration '+fmtMs(cur.hot.own)+(cur.entry?.ms?' ('+Math.round(100*cur.hot.own/cur.entry.ms)+'%)':''):''].filter(Boolean).join(' · ');
    $('otherLogs').hidden=!other;
    const errors=cur.nb-cur.calls.filter(x=>x.lv==='e').length;
    const warnings=cur.nw-cur.calls.filter(x=>x.lv==='w').length;
    $('otherLogs').textContent=['Xem thêm '+other+' log khác',errors?errors+' lỗi':'',warnings?warnings+' cảnh báo':''].filter(Boolean).join(' · ')+' →';
  }
  $('listTab').classList.toggle('on',!on);
  $('rowSort').textContent='Thời gian '+(lasc?'↑':'↓');
  $('timeTab').setAttribute('aria-pressed',String(on&&!tree));
  $('listTab').setAttribute('aria-pressed',String(!on));
  document.querySelector('.mp .lh').hidden=on;
  $('rowSort').title=lasc?'Cũ đến mới':'Mới đến cũ';
  $('timeaxis').hidden=$('axisnote').hidden=!on;
  if(on){
    $('slowKey').textContent='Chậm ≥ '+fmtMs(dsl);
    $('timeaxis').title=$('axisnote').textContent+' · Ngưỡng chậm được đặt trong Dashboard';
    if(!activeRange()){$('scale').textContent='Chưa có thời lượng';return}
    const n=activeRange().length;
    $('scale').innerHTML=[0,.25,.5,.75,1].map(r=>'<span>'+Math.round(r*n).toLocaleString('vi-VN')+(r?'':' ms')+'</span>').join('');
  }
}
function activeRange(){return (treeOn()||lf==='api')&&cur.apiRange||cur.range}
function waterRow(x,i,ordinal){
  const why=speed(x.ms)==='slow'&&x.start!=null&&x.tid?`<span class=why data-why role=button tabindex=0 aria-expanded=${!!x.why&&!x.shut} title="Lần theo các log liên quan để biết API này tốn thời gian ở đâu">Tìm chỗ chậm ${x.why&&!x.shut?'↑':'↓'}</span>`:'';
  const r=activeRange(), left=!r||x.start==null?0:100*(x.start-r.from)/r.length;
  const width=r?100*(x.ms||0)/r.length:0;
  const status=x.api?x.api.Status||'Chưa rõ':LV[x.lv][0];
  const detail=[x.api?.Step?'#'+x.api.Step:'',x.caller?x.caller.sv+' → '+x.sv:x.sv,status].filter(Boolean).join(' · ');
  const label=x.sv||x.ti, own=treeOn()&&x.own!=null?'Duration '+fmtMs(x.own):'';
  const tooltip=[label,x.ti,detail,own&&own+' = '+ownLabel(x)+(ownLabel(x)==='tự xử lý'?' (gồm cả DB và lời gọi không có log)':''),speed(x.ms)==='slow'&&'Chậm ≥ '+fmtMs(dsl),x.basis&&(x.estimated?'Suy đoán · ':'')+x.basis,x.t&&'Ghi log '+x.t,r&&x.start!=null&&'≈ +'+fmtMs(x.start-r.from),fmtMs(x.ms)].filter(Boolean).join(' · ');
  const bar=x.ms==null?'':x.start==null?'<span class=unknown>Thiếu mốc giờ</span>':`<span class=bar style="left:min(calc(100% - 3px),${left}%);width:${width}%"></span>`;
  return `<button type=button data-speed="${speed(x.ms)}" class="lr water ${x.lv}${x.root?' main':''}${i==li?' on':''}" data-i="${i}" ${treeOn()?`data-depth="${x.depth}"`:''} title="${esc(tooltip)}" aria-label="${esc(tooltip)}">
    ${treeOn()?treeLabel(x,why):`<span class=svc><span class=ordinal>${ordinal}.</span><span class=serviceText><b>${x.lv==='w'?'🔸 ':''}${hl(label)}</b><small>${hl(x.ti)}${why}</small></span></span>`}<span class=track>${bar}</span><span class=du>${fmtMs(x.ms)}${own?`<small${x===cur.hot&&cur.calls.length>1?' class=hot':''}>${own}</small>`:''}</span></button>${x.why?`<details class=slowBox data-of="${i}" aria-label="Chỗ chậm"${x.shut?'':' open'}>${x.why}</details>`:''}`;
}
function switchView(mode){
  timeline=mode!=='list';treeView=mode==='tree';
  if(lf==='api'||treeView)lf='all';
  if(treeView)for(const x of cur.calls)x.folded=false;
  pg=0;rl(1);rd();
  const chosen=$('ll').querySelector('.on');
  if(chosen)chosen.scrollIntoView({block:'nearest'});else $('ll').scrollTop=0;
}
$('flow').onclick=()=>detail?loadFlow():post(cur.id,'process');
function prepareTrace(t){
  t.svs=[...new Set(t.logs.map(x=>x.sv).filter(Boolean))];
  t.nb=t.logs.filter(x=>x.lv=='e').length;
  t.nw=t.logs.filter(x=>x.lv=='w').length;
  prepareTimes(t);
  t.fl=t.logs.find(x=>x.lv=='e');
  t.logs.forEach(x=>x.tid=t.id);
}
function prep(){D.T.forEach(prepareTrace);const al=[].concat(...D.T.map(t=>t.logs),D.L);APPS=[...new Set(al.map(x=>x.sv).filter(Boolean))].sort();if(!APPS.includes(ta))ta='';
  const f=x=>!ta||x.sv==ta,s=$('tapp');LOOSE.logs=D.L.filter(f);ALL.logs=al.filter(f);MD=new Set(al.map(x=>x.d)).size>1;
  s.hidden=!!D.process||APPS.length<2;s.innerHTML='<option value="">Mọi dịch vụ ('+APPS.length+')'+APPS.map(a=>`<option${a==ta?' selected':''}>${esc(a)}`).join('')}
prep();
let shown=null;   // log mở từ khung Tìm chỗ chậm: không nằm trong cây nên giữ riêng
let pg=0;const PS=50;let cur=null,li=-1,tf='all',lf='all',tdesc=1,lasc=1,tab='',DSH=0,grp=localStorage.glgrp||'';const GK={sv:'Application',lv:'Mức log'},gk=x=>grp=='lv'?LV[x.lv][0]:x[grp]||'(không có)';
async function cp(s,b){try{await navigator.clipboard.writeText(s)}catch(x){const a=document.createElement('textarea');a.value=s;document.body.append(a);a.select();document.execCommand('copy');a.remove()}
  if(b){const o=b.innerHTML;b.textContent='✓ đã copy';setTimeout(()=>b.innerHTML=o,1200)}}
af.addEventListener('formdata',e=>{
  if(e.formData.get('act')!=='ai')return;
  const whole=tripOn&&!detail&&trip?.steps.length;
  if(detail?.data||whole){e.formData.set('sid','');e.formData.set('app','')}
  // Log nằm ngoài khoảng đang chọn: đưa AI đúng khoảng của request / hành trình, không thì AI tìm trong "1 giờ qua" sẽ không thấy gì.
  const at=whole?trip.steps.map(x=>x.at):traceData().wide&&cur?.id?cur.logs.map(x=>x.k*1000):[];
  if(at.length)e.formData.set('tm',[Math.min(...at)-6e5,Math.max(...at)+6e5].map(ms=>new Date(ms-new Date(ms).getTimezoneOffset()*6e4).toISOString().slice(0,16)).join('~'));
});
function post(q,act){if(act=='process')sessionStorage.gldsh='';af.q.value=q;af.act.value=act;af.requestSubmit()}
function chips(box,arr,val,fn){box.innerHTML=arr.map(([v,t])=>`<button type=button class="${v==val?'on':''}" data-v="${v}">${t}</button>`).join('');box.onclick=e=>{const b=e.target.closest('button');if(b)fn(b.dataset.v)}}
let tpg=0;const TPS=20;
const precisionRisk=s=>/(?:^|[^\w])\d{16,}|\.\d{15,}/.test(s);
// số quá dài thì JSON.parse làm tròn: tạm gói thành chuỗi có dấu \u0001, in ra lại thành số nguyên vẹn
const parse=s=>JSON.parse(precisionRisk(s)?s.replace(/"[^"\\]*(?:\\.[^"\\]*)*"|-?\d[\d.eE+-]{15,}/g,m=>m[0]=='"'?m:'"\\u0001'+m+'"'):s);
// JSON đứng sau một nhãn: "(return) a.b.ResponseEntity: [{…}]", "HTTP 200 {…}"; nhiều dòng thì mỗi dòng một nhãn
function labelled(s){
  const o=Object.create(null);
  for(const part of s){
    const label=part.match(/^\s*([^[{"\n]{1,200}?)\s*(?=:\s*[[{]|\s\{)/);
    if(!label)return;
    let v,key=label[1],n=1;
    try{v=parse(part.slice(label[0].length).replace(/^:?\s*/,''))}catch(e){return}
    while(key in o)key=label[1]+' #'+ ++n;
    o[key]=v;
  }
  return o;
}
// chuỗi JSON lồng trong JSON (vd "payload":"{\"clazz\":…}") -> bung ra cho dễ đọc
const dec=v=>{
  if(typeof v=='string'){
    if(/^\s*[{[]/.test(v)){try{return dec(parse(v))}catch(e){return v}}
    const o=/[{[]/.test(v)&&(labelled([v])||labelled(v.split(/[\r\n]+/).filter(l=>l.trim())));
    return o?dec(o):v;
  }
  if(v&&typeof v=='object')for(const k in v)v[k]=dec(v[k]);
  return v;
};
const dj=s=>{const v=dec(s);return v&&typeof v=='object'?JSON.stringify(v,null,2).replace(/"\\u0001([\d.eE+-]+)"/g,'$1'):s};
// JSON không parse được (log bị cắt giữa chừng, có ký tự xuống dòng trong chuỗi) vẫn xuống dòng, thụt lề theo ngoặc
// ponytail: chỉ dàn lại ký tự, không giải mã JSON lồng trong chuỗi như dj
function fj(s){let o='',d=0,q=0;const nl=()=>'\n'+'  '.repeat(d);for(let i=0;i<s.length;i++){const c=s[i];
  if(q){o+=c;if(c=='\\')o+=s[++i]||'';else if(c=='"')q=0}else if(c=='"'){q=1;o+=c}else if(/\s/.test(c));
  else if(c=='{'||c=='['){let j=i+1;while(/\s/.test(s[j]||''))j++;if(s[j]=='}'||s[j]==']'){o+=c+s[j];i=j}else{d++;o+=c+nl()}}
  else if(c=='}'||c==']'){d=Math.max(0,d-1);o+=nl()+c}else if(c==',')o+=c+nl();else o+=c==':'?': ':c}return o}
const djt=s=>{const v=dj(s);return v==s&&/^\s*[{[]/.test(s)?fj(s):v};
// HTML, base64 dài hàng chục nghìn ký tự đẩy hết phần còn lại ra xa: chỉ hiện đoạn đầu, nút Copy và tab Raw vẫn đủ
const brief=s=>s.split('\n').map(l=>l.length>3000?l.slice(0,1000).replace(/\\+$/,'')+'…"'+(l.endsWith(',')?',':'')+' ← còn '+(l.length-1000).toLocaleString('vi')+' ký tự, bấm Copy để lấy đủ':l).join('\n');

function code(s){if(!s)return '<div class=emp>(trống)</div>';let h='',p=0;
  if(/^\s*[{[]/.test(s)&&s.length<3e5)s.replace(/("(?:\\.|[^"\\])*")(\s*:)?|\b(?:true|false|null)\b|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g,(m,str,col,i)=>{h+=hl(s.slice(p,i))+'<span class='+(str?col?'jk':'js':/^[tfn]/.test(m)?'jb':'jn')+'>'+hl(str||m)+'</span>'+(col||'');p=i+m.length;return m});
  h+=hl(s.slice(p));const R=s.split('\n');return '<pre class=code>'+h.split('\n').map((l,i)=>{const r=R[i]||'';const d=r.search(/\S|$/);return '<div data-d='+d+' style="--d:'+d+'ch">'+(/[{[]\s*$/.test(r)&&R.length>1?'<u class=fo title="Đóng / mở"></u>':'')+l+'</div>'}).join('')+'</pre>'}
// đóng/mở object, mảng JSON: ẩn các dòng thụt sâu hơn dòng đang đóng
function refold(pre){let h=-1;for(const d of pre.children){const n=+d.dataset.d;if(h>=0&&n>h){d.hidden=true;continue}d.hidden=false;h=d.classList.contains('cl')?n:-1}}
document.addEventListener('click',e=>{const f=e.target.closest('.fo');if(!f)return;f.parentNode.classList.toggle('cl');refold(f.closest('pre'))});
function stepLabel(x){
  return [x.t,x.ti,x.api&&x.api.Step?'#'+x.api.Step:'',x.api&&x.api.URL.split('?')[0]].join(' ');
}
function matchesTrace(t,w){
  if(!w||[t.id,t.name,t.path,...t.svs].join(' ').toLowerCase().includes(w))return true;
  return t.logs.some(x=>stepLabel(x).toLowerCase().includes(w));
}
""" + IDJS + EXPLORER + r"""
function rt(f){if(detail)return;const w=$('tq').value.trim().toLowerCase();
  let a=D.T.map((t,i)=>[t,i]).filter(([t])=>(!ta||t.svs.includes(ta))&&(tf=='all'||(tf=='e'?t.nb||t.kind=='bad':t.nw))&&matchesTrace(t,w));
  a.sort(([x],[y])=>(x.at-y.at)*(tdesc?-1:1));
  const duration=$('durationFilter').value;
  if(duration==='slow')a.sort(([x],[y])=>(durationOf(y)??-1)-(durationOf(x)??-1));
  else if(duration)a=a.filter(([t])=>duration==='missing'?durationOf(t)==null:durationOf(t)>=+duration);
  const status=$('statusFilter').value;
  if(status==='missing')a=a.filter(([t])=>!t.entry);
  else if(status==='ok'||status==='bad')a=a.filter(([t])=>t.entry&&statusClass(t)===status);
  $('sortTime').textContent='Thời gian'+(duration==='slow'?'':tdesc?' ↓':' ↑');
  const np=Math.ceil(a.length/TPS)||1;if(f===0)tpg=0;if(f===1&&!indexMode){const k=a.findIndex(p=>p[0]==cur);if(k>=0)tpg=Math.floor(k/TPS)}tpg=Math.min(tpg,np-1);const s=a.slice(tpg*TPS,tpg*TPS+TPS);

  resultRows(s,a.length,a.reduce((m,[t])=>Math.max(m,durationOf(t)||0),1));
  $('tpf').hidden=np<2;$('tpn').textContent=(a.length?tpg*TPS+1+'–'+(tpg*TPS+s.length):0)+' / '+a.length+' trace';$('tpp').disabled=!tpg;$('tpx').disabled=tpg>=np-1;
  $('lose').hidden=!LOOSE.logs.length;$('lose').classList.toggle('on',cur==LOOSE);$('ln').textContent=LOOSE.logs.length;
  document.querySelectorAll('[data-md]').forEach(b=>b.classList.toggle('on',!DSH&&b.dataset.md==(tripOn?'j':cur==ALL?'a':'t')))}
function vis(){const w=$('lq').value.trim().toLowerCase();
  const pairs=cur.logs.map((x,i)=>[x,i]).filter(([x])=>(!serviceOnly||x.sv===serviceOnly)&&(lf=='all'||x.lv==lf||lf=='api'&&x.api)&&(!w||(stepLabel(x)+' '+x.sv+' '+x.thread+' '+x.logger+' '+x.method+' '+x.store+' '+x.user+' '+x.ex+' '+x.keys.join(' ')+' '+x.m+' '+(x.api?JSON.stringify(x.api):'')).toLowerCase().includes(w)));
  if(treeOn())return callRows(pairs);
  return pairs.sort((p,q)=>timed()?((p[0].start??Infinity)-(q[0].start??Infinity)||Number(!!q[0].root)-Number(!!p[0].root)):(grp&&gk(p[0]).localeCompare(gk(q[0])))||(p[0].k-q[0].k||p[0].q-q[0].q)*(lasc?1:-1))}
function pick(t,auto){shown=null;cur=t;li=-1;lf='all';$('lq').value='';
  if(t&&auto&&!traceData().process&&!indexMode&&t.id){const a=vis(),h=a.find(p=>p[0].hit&&p[0].lv=='e')||a.find(p=>p[0].lv=='e')||a.find(p=>p[0].hit)||a.find(p=>p[0].lv=='w');if(h)li=h[1]}
  rt(1);rh();rl(1);rd();
  const selected=$('ll').querySelector('.on');
  if(selected)$('ll').scrollTop=selected.offsetTop-$('ll').offsetTop-Math.max(0,($('ll').clientHeight-selected.offsetHeight)/2);
  else $('ll').scrollTop=0}
function rh(){setIndex(indexMode);const t=cur;$('mh').hidden=!t;if(!t)return;
  if(!t.id)$('flow').hidden=true;
  $('warningLine').hidden=!t.id||!!t.entry;
  $('scopeWarning').hidden=!t.id||!t.entry||!t.issue;
  $('scopeWarning').textContent=t.issue==='Đang lọc service'?'Đang lọc dịch vụ · Xem toàn luồng →':t.issue||'';
  $('scopeWarning').onclick=$('flow').onclick;
  $('reason').textContent=(inScope()?'Đang lọc dịch vụ. ':'')+(t.name==='Nhiều API đầu vào'?'Có nhiều API đầu vào. ':'')+'Chưa xác định được kết quả và tổng thời gian API.';
  $('mh').classList.toggle('partial',!!t.id&&!t.entry);
  $('mn').textContent=t.entry?t.path:t.id?'Trace '+short(t.id):t.name;
  $('mn').title=t.entry?t.name:t.path;
  $('mk').innerHTML=t.id?statusLabel(t):'';
  $('cid')?.remove();$('mp').replaceChildren();
  if(t.id){
    const copy=document.createElement('button');copy.id='cid';copy.className='id';copy.title=t.id+' · Sao chép';
    copy.innerHTML=(t.entry?'Trace '+esc(short(t.id))+' ':'')+IC('copy');
    if(t.entry){
      $('mp').append(copy);
      const time=document.createElement('time');time.title='Bắt đầu ≈ giờ ghi log trừ thời lượng · '+day(t.at);time.textContent=clock(t.at);$('mp').append(time);
    }else $('mn').after(copy);
  }
  $('mp').hidden=!t.entry;
  metrics(t);
  if(t.id)$('cid').onclick=()=>cp(t.id,$('cid'));$('ma').hidden=$('mr').hidden=!t.id;$('mr').onclick=()=>cp(rep(t),$('mr'));
  overview(t)}
function rl(f){
  if(!traceData().process)serviceOnly='';
  $('localScope').hidden=!serviceOnly;
  $('rc').classList.toggle('singleService',cur?.svs?.length===1);
  $('rc').classList.toggle('allLogs',cur===ALL||cur===LOOSE);
  if(cur===ALL||cur===LOOSE)$('mh').hidden=true;
  $('clearService').hidden=!(ta&&cur===ALL);
  $('clearService').textContent=ta?'Dịch vụ · '+ta+'  ×':'';
  $('clearLevel').hidden=!(cur===ALL&&['w','e'].includes(lf));
  $('clearLevel').textContent=lf==='w'?'Mức log · WARN  ×':'Mức log · ERROR  ×';
  $('clearLevel').classList.toggle('warn',lf==='w');
  $('resetLogs').hidden=!(cur===ALL&&(ta||lf!=='all'||$('lq').value));
  $('localScope').textContent=serviceOnly?'Đang lọc · '+serviceOnly+'   ×':'';
  $('localScope').onclick=()=>{serviceOnly='';rl(0);rd()};
  document.querySelectorAll('#proof [data-sv]').forEach(b=>b.setAttribute('aria-pressed',String(serviceOnly===b.dataset.sv)));
  if(lf=='api'&&!(timed()&&cur.apiRange))lf='all';axis();if(!cur||!cur.logs.length){emptyState();$('mf').hidden=true;return}
  const A=vis(),scope=(treeOn()?cur.calls:cur.logs).filter(x=>!serviceOnly||x.sv===serviceOnly),n=c=>scope.filter(x=>x.lv==c).length,np=Math.ceil(A.length/PS)||1;if(li>=0&&!A.some(p=>p[1]==li)){li=-1;rd()}
  if(f===0)pg=0;if(f===1&&li>=0)pg=Math.max(0,Math.floor(A.findIndex(p=>p[1]==li)/PS));pg=Math.min(pg,np-1);const a=A.slice(pg*PS,pg*PS+PS);
  chips($('lfc'),[['all','Tất cả '+scope.length],...(timed()&&!treeOn()&&cur.apiRange?[['api','API '+scope.filter(x=>x.api).length]]:[]),['e','Lỗi '+n('e')],['w','Cảnh báo '+n('w') ]],lf,v=>{lf=v;rl(0);rd();$('ll').scrollTop=0});
  for(const b of $('lfc').querySelectorAll('[data-v=e],[data-v=w]'))b.toggleAttribute('data-empty',!n(b.dataset.v));
  $('lq').placeholder=serviceOnly?'Lọc trong '+serviceOnly+'…':'Tìm trong '+cur.logs.length+' log…';
  $('logTotal').textContent=cur===ALL?A.length+'/'+(D.T.reduce((s,t)=>s+t.logs.length,0)+D.L.length)+' log':'';
  const gc={};if(grp)A.forEach(p=>gc[gk(p[0])]=(gc[gk(p[0])]||0)+1);
  $('ll').innerHTML=a.map(([x,i],k)=>timed()?waterRow(x,i,pg*PS+k+1):(grp&&(!k||gk(a[k-1][0])!=gk(x))?`<div class=gh>${GK[grp]}: <b>${esc(gk(x))}</b> · ${gc[gk(x)]} log</div>`:'')+`<button type=button data-speed="${speed(x.ms)}" class="lr ${x.lv}${i==li?' on':''}${x.hit?' hit':''}" data-i=${i}><time>${x.t}</time><span class=step>${x.api?.Step?'#'+esc(x.api.Step):'—'}</span><span class=lv><span class="bd ${LV[x.lv][1]}">${LV[x.lv][0]}</span></span><b title="${esc(x.ti)}">${hl(x.ti)}${x.lv==='e'&&x.api?.Status?' · '+esc(x.api.Status):''}</b><span class=sv title="${esc(x.sv)}">${hl(x.sv)}</span><span class=du>${x.ms==null?esc(x.api?.Duration||'—'):fmtMs(x.ms)}</span><span class=traceRef title="${esc(x.tid)}">${x.tid?esc(short(x.tid)):'—'}</span></button>`).join('')||'<div class=emp>Không có log nào khớp bộ lọc.</div>';
  if(shown)slowRows()[shown.n]?.classList.add('on');   // vẽ lại danh sách vẫn giữ mốc đang xem
  const ps=[...new Set([0,pg-1,pg,pg+1,np-1])].filter(i=>i>=0&&i<np).sort((x,y)=>x-y);
  $('pgr').hidden=np<2;$('pgr').innerHTML=`<button type=button class=sm data-p=${pg-1} ${pg?'':'disabled'}>‹</button>`+ps.map((i,k)=>(k&&i-ps[k-1]>1?'<span>…</span>':'')+`<button type=button class="sm${i==pg?' on':''}" data-p=${i}>${i+1}</button>`).join('')+`<button type=button class=sm data-p=${pg+1} ${pg<np-1?'':'disabled'}>›</button>`;
  $('mf').hidden=false;$('mfn').textContent='Hiển thị '+(A.length?pg*PS+1+'–'+(pg*PS+a.length):0)+' / '+A.length+(treeOn()?' API': ' log')+(!treeOn()&&A.length<cur.logs.length?' (lọc từ '+cur.logs.length+')':'')}
function rd(){const x=shown?.log||cur&&cur.logs[li];
  $('rc').classList.toggle('inspecting',!!x);
  $('fs').hidden=!x;
  if(!x)$('rc').classList.remove('focusMode');$('dp').hidden=$('spl').hidden=!x;if(!x){$('db').replaceChildren();return}const a=vis(),p=a.findIndex(q=>q[1]==li),A=x.api;
  $('original').hidden=$('around').hidden=!x.lk;
  $('original').onclick=()=>inspector.original(x.lk);
  $('around').onclick=()=>inspector.around(x);
  $('caller').textContent=x.estimated?'≈ Cha ↑':'API cha ↑';
  $('caller').title=x.basis||'API cha';
  $('caller').hidden=!x.caller||!cur.logs.includes(x.caller);
  $('caller').onclick=()=>{if(x.caller)openStep(x.caller)};
  const raw=A?Object.entries(A).map(([k,v])=>k+': '+v).join('\n'):x.m,j=A?'':dj(x.m);
  const call=x.call, params=x.how&&!A?logParams(x.text):[];
  const tabs=[['Tổng quan',null]].concat(A?[['Request',djt(A['Request Body']||'')],['Response',djt(A.Response||'')],['Headers',A.Headers||'']]:[[params.length?'Thông số':j!=x.m?'JSON':'Nội dung',j]],call?[['Request',djt(call.request)],['Response',djt(call.response)]]:[],A||j!=x.m?[['Raw',raw]]:[]);
  const tn=(tabs.find(t=>t[0]==tab)||tabs[A?2:1])[0],tv=tabs.find(t=>t[0]==tn)[1],whole=tv==null||tn=='Raw';
  const kv=[['Dịch vụ',x.sv],['HTTP',x.http],['API cha',x.caller&&(x.estimated?'≈ ':'')+x.caller.ti],['Trace ID',x.tid],['ID liên kết',(x.keys||[]).filter(k=>k!=x.tid).join(', ')],['Span ID',x.span],['Parent span',x.parent],['Bắt đầu',timed()&&activeRange()&&x.start!=null?'≈ +'+fmtMs(x.start-activeRange().from):''],['Thời gian',x.d+' '+x.t],['Máy',x.source],['Thread',x.thread],['Logger',x.logger],['Class',x.className],['Method',x.method],['Store',x.store],['User',x.user]].concat(A?[['Step',A.Step],['URL',A.URL],['Status',A.Status],['Duration',A.Duration]]:[]).filter(r=>r[1]);
  const warn=x.issues?.length?x.issues.map(briefIssue).join('\n'):x.lv!='i'?(A?(x.ex?.split('\n').find(Boolean)?.slice(0,300)||why(x)):(x.ex||x.m.split('\n')[0]).slice(0,300)):'';
  $('dpn').textContent='Log '+(p+1)+' / '+a.length;$('dpv').disabled=p<=0;$('dnx').disabled=p<0||p>=a.length-1;
  $('dpv').onclick=()=>{const n=a[p-1];if(n)sel(n[1])};$('dnx').onclick=()=>{const n=a[p+1];if(n)sel(n[1])};
  if(shown){   // ‹ › đi theo các mốc trong khung
    const all=slowRows(),at=shown.n;
    $('dpn').textContent='Mốc '+(at+1)+' / '+all.length;
    $('dpv').disabled=!all[at-1];$('dnx').disabled=!all[at+1];
    $('dpv').onclick=()=>all[at-1]?.click();$('dnx').onclick=()=>all[at+1]?.click();
  }
  const state=A?.Status||LV[x.lv][0],cluster=A?.Cluster||x.cluster;
  const stepTitle=A&&x.sv&&!x.ti.toLowerCase().includes(x.sv.toLowerCase())?x.sv+' · '+x.ti:x.ti;
  const title=A?.Step?'Bước #'+A.Step:shown?$('dpn').textContent:'Log '+(p+1);
  const facts=[['Dịch vụ',x.sv],['Liên quan',x.how],['HTTP',x.how&&A?.HTTP],['Bên gọi',call&&call.sv],['API cha',x.caller&&(x.estimated?'≈ ':'')+x.caller.ti],['Liên kết',x.estimated?'Suy đoán · '+x.basis:x.basis],['Cluster',cluster],...(x.ms!=null&&x.start!=null?[['Bắt đầu','≈ '+clock(x.start)],['Ghi log',x.t+' (lúc xong)']]:[['Thời điểm',x.t]])].filter(r=>r[1]);
  $('db').innerHTML=`<div class=stepNumber>${esc(title)}<button type=button class=b id=da title="Mở Hội thoại AI để phân tích log đang chọn">${IC('spark')} ${A?'Phân tích bước':'Phân tích log'}</button></div>
<h2>${hl(stepTitle)}</h2><div class=stepStatus><span class="bd ${x.lv==='i'&&state==='SUCCESS'?'ok':LV[x.lv][1]}">${esc(state)}</span><span data-speed="${speed(x.ms)}">${fmtMs(x.ms)}</span></div>
${warn?`<div class="al ${x.issues?.length?'e':x.lv}"><span>ⓘ</span><span>${hl(warn)}</span></div>`:''}
<div class=facts>${facts.map(([key,val])=>`<span>${key}</span><b>${esc(val)}</b>`).join('')}</div>
<div class="pr tbr"><div class=tabs>${tabs.map(t=>`<button type=button data-tab="${t[0]}" class="${t[0]==tn?'on':''}">${t[0]}</button>`).join('')}</div><span style="flex:1"></span><button type=button class="sm b" id=dc aria-label="Copy" title="Copy">${IC('copy')} Copy</button>${A?`<button type=button class="sm b" id=dcu aria-label="Copy cURL" title="Copy thành lệnh curl — dán vào Postman bằng Import › Raw text">${IC('copy')} Copy cURL</button>`:''}</div>
${tv==null?`<div class=kv>${kv.map(([k,v])=>`<span>${k}</span><b${k=='Trace ID'?' class=id data-cp title="Bấm để copy"':''}>${hl(v)}</b>`).join('')}</div>${x.ex?'<div class=pl><div>exceptionMessage</div>'+code(x.ex)+'</div>':''}`:tn==='Thông số'?`<div class=kv>${params.map(([k,v])=>`<span>${esc(k)}</span><b>${hl(v)}</b>`).join('')}</div>`:(call&&/^Re/.test(tn)?`<p class=note>${tn} của ${esc(call.sv)} gọi ${esc(call.url.replace(/^API \w+:\/\/[^/]+/,''))}</p>`:'')+code(whole||tv==x.m?tv:brief(tv))}
${!A&&!call&&!whole&&j!=x.m?'<p class=note>Payload đã giải mã · xem dữ liệu gốc trong '+(x.lk?'Bản gốc':'Raw')+'</p>':''}`;
  $('db').scrollTop=0;
  const overviewTab=$('db').querySelector('[data-tab="Tổng quan"]');
  if(A)overviewTab.parentNode.append(overviewTab);
  if(A)$('db').append($('dcu'));
  if(A&&/^API /.test(A.URL))$('dcu').hidden=true;   // log không ghi method thì không dựng được lệnh cURL đúng
  if(tv==null||!tv)$('dc').classList.add('inlineCopy');
  if(A)$('dcu').onclick=()=>cp(curl(A),$('dcu'));
  $('db').onclick=e=>{const b=e.target.closest('[data-tab],[data-cp]');if(!b)return;if(b.dataset.tab){tab=b.dataset.tab;rd()}else cp(x.tid)};
  $('dc').onclick=()=>cp(whole?raw:tv,$('dc'));
  $('da').onclick=()=>post(x.tid?'Trong trace '+x.tid+', giải thích log lúc '+x.t+' ('+x.ti.slice(0,120)+'): ý nghĩa, nguyên nhân và cách xử lý nếu là lỗi.':'Giải thích log này: ý nghĩa, nguyên nhân và cách xử lý nếu là lỗi.\n'+x.m.slice(0,1500),'ai')}
function sel(i){shown=null;li=i;rl(1);rd();const e=$('ll').querySelector('.on');if(e)e.scrollIntoView({block:'nearest'})}
$('ll').onkeydown=e=>{if((e.key==='Enter'||e.key===' ')&&e.target.closest('[data-why]')){e.preventDefault();e.target.click()}};
$('ll').onclick=e=>{
  const head=e.target.closest('.slowHead');
  if(head){
    const of=head.parentNode.dataset.of;
    e.preventDefault();foldSlow(cur.logs[+of]);
    $('ll').querySelector(`.slowBox[data-of="${of}"] summary`).focus({preventScroll:true});return;
  }
  const point=e.target.closest('.slowRow');
  if(point){showPoint(cur.logs[+point.closest('.slowBox').dataset.of],point);return}
  const b=e.target.closest('.lr');if(!b)return;
  const x=cur.logs[+b.dataset.i];
  if(e.target.closest('[data-why]')){toggleSlow(cur,x);return}
  if(treeOn()&&e.target.closest('[data-fold]')){
    x.folded=!x.folded;rl();rd();return;
  }
  if(cur===ALL&&e.target.closest('.traceRef')&&x.tid){
    const trace=D.T.find(t=>t.id===x.tid);
    if(trace)return openDetail(trace,true);
  }
  sel(+b.dataset.i);
};
$('clearService').onclick=()=>{$('tapp').value='';$('tapp').onchange({target:$('tapp')})};
$('clearLevel').onclick=()=>{lf='all';rl(0);rd()};
$('resetLogs').onclick=()=>{lf='all';$('lq').value='';$('clearService').click()};
$('tq').oninput=()=>rt(0);$('tapp').onchange=e=>{ta=e.target.value;prep();if(cur===ALL||cur===LOOSE){
  li=-1;rt(0);rh();rl(0);rd()
}else{setIndex(true);pick(D.T.find(t=>!ta||t.svs.includes(ta))||null)}
$('cnt').textContent=D.T.filter(t=>!ta||t.svs.includes(ta)).length+' trace · '+ALL.logs.length+' log đã tải'};$('lq').oninput=()=>{if(lf=='api'&&$('lq').value.trim())lf='all';rl(0);rd()};$('rowSort').onclick=()=>{lasc=!lasc;rl(0)};
$('pgr').onclick=e=>{const b=e.target.closest('button');if(b&&!b.disabled){pg=+b.dataset.p;rl();$('ll').scrollTop=0}};
$('tpp').onclick=()=>{tpg--;rt();$('tl').scrollTop=0};$('tpx').onclick=()=>{tpg++;rt();$('tl').scrollTop=0};
$('lose').onclick=backToList;$('dx').onclick=()=>{shown=null;li=-1;rl();rd()};$('fs').onclick=()=>$('rc').classList.toggle('focusMode');
function backToList(){setIndex(false);timeline=false;serviceOnly='';pick(LOOSE,1)}
function showNotes(D=traceData()){proof(D);$('foot').hidden=!D.notes;$('footnote').textContent=D.notes}showNotes();
$('nar').onclick=()=>openp($('tpop'),$('stm'));
// kéo mép trái tiêu đề cột Application để đổi độ rộng cột
if(+localStorage.glaw)$('g3').style.setProperty('--aw',localStorage.glaw+'px');
$('rz').onpointerdown=e=>{e.preventDefault();const x0=e.clientX,w0=$('rz').parentNode.offsetWidth-10,mv=v=>{const w=Math.round(Math.max(60,Math.min(420,w0+x0-v.clientX)));$('g3').style.setProperty('--aw',w+'px');localStorage.glaw=w},up=()=>{removeEventListener('pointermove',mv);removeEventListener('pointerup',up)};addEventListener('pointermove',mv);addEventListener('pointerup',up)};
$('spl').onpointerdown=e=>{
  e.preventDefault();
  const r=$('rc').getBoundingClientRect();
  const mv=v=>$('rc').style.setProperty('--detailWidth',Math.min(r.width*.55,Math.max(320,r.right-v.clientX))+'px');
  const up=()=>{removeEventListener('pointermove',mv);removeEventListener('pointerup',up)};
  addEventListener('pointermove',mv);addEventListener('pointerup',up)
};
document.querySelectorAll('[data-md]').forEach(b=>b.onclick=()=>{
  tripOn=b.dataset.md==='j';
  if(b.dataset.md==='a'){setIndex(false);timeline=false;lasc=0;pick(ALL)}
  else showResults()
});
$('ma').onclick=()=>post(cur.kind=='bad'?'Vì sao trace '+cur.id+' lần này lỗi? Trả lời theo 4 phần: 1) Điều đã quan sát được, 2) Nguyên nhân nghi ngờ, 3) Log làm bằng chứng (thời gian, service, trích dòng log), 4) Bước kiểm tra tiếp theo. Lỗi đầu tiên chỉ là điểm bắt đầu điều tra, chưa chắc là nguyên nhân gốc; điều gì chưa đủ bằng chứng thì nói rõ là chưa chắc.':'Tổng quan trace '+cur.id+': đi qua những bước nào, kết quả, có lỗi gì không?','ai');
addEventListener('keydown',e=>{if(document.body.classList.contains('inAI')||indexMode||DSH||document.querySelector('dialog[open]')||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)||!cur)return;const d={ArrowDown:1,ArrowUp:-1}[e.key];
  if(e.key=='Escape'&&(li>=0||shown))$('dx').onclick();else if(d){e.preventDefault();const a=vis(),p=a.findIndex(q=>q[1]==li),n=a[p<0?0:p+d];if(n)sel(n[1])}});
showResults();
if(tripOn)loadTrip();
// làm mới tại chỗ: tải lại dữ liệu, giữ trace/log/bộ lọc đang xem
let busy=0,art,last=Date.now();
async function fetchData(body,signal){
  const response=await fetch(af.action,{method:'POST',body,signal});
  if(!response.ok)throw Error('Search failed');
  const m=(await response.text()).match(/<script>const D=(.*?)<\/script>/s);
  if(!m)throw Error('Missing log data');
  return JSON.parse(m[1]);
}
async function reload(){
  if(busy||$('inspect').open)return;
  if(DSH)dash();
  if(tripOn&&!detail)loadTrip();
  if(detail){if(!DSH)await (detail.full?loadFlow():loadScoped(cur));return}
  busy=1;last=Date.now();$('rb').classList.add('going');try{
  const b=new URLSearchParams([...new FormData(af)].filter(x=>x[0]!='q'&&x[0]!='act'));b.set('q',D.q);b.set('act',D.process?'process':'search');b.set('auto','1');
  const N=await fetchData(b);
  if(detail)return;
  const s=cur&&cur.logs[li],old=cur;D.T=N.T;D.L=N.L;D.notes=N.notes;D.stats=N.stats;showNotes();prep();
  cur=old==ALL?ALL:old==LOOSE&&D.L.length?LOOSE:old&&D.T.find(t=>t.id==old.id)||D.T[0]||(D.L.length?LOOSE:null);
  if(!D.process&&old!==ALL&&old!==LOOSE){
    if(!D.T.length)setIndex(false);
    else if(!old||!D.T.some(t=>t.id===old.id))setIndex(true)
  }
  li=s&&cur?cur.logs.findIndex(x=>s.lk?x.lk===s.lk:x.k===s.k&&x.sv===s.sv&&x.ti===s.ti&&x.tid===s.tid):-1;rt();rh();rl();rd();
  $('cnt').textContent=D.T.filter(t=>!ta||t.svs.includes(ta)).length+' trace · '+ALL.logs.length+' log đã tải';trng();
}catch(e){$('updatedAt').textContent='Làm mới lỗi '+new Date().toTimeString().slice(0,8)}finally{busy=0;$('rb').classList.remove('going')}}
// ponytail: chờ xong lượt trước rồi mới hẹn lượt sau, nên Graylog chậm thì tự giãn ra chứ không chồng truy vấn
function auto(){clearTimeout(art);const n=+$('ar').value;$('ar').classList.toggle('on',n>0);if(n)art=setTimeout(async()=>{if((!detail||DSH)&&!document.hidden&&!document.body.classList.contains('inAI'))await reload();auto()},n*1000)}
// đổi phạm vi ngay trên thanh: đối tác / stream / thời gian -> tìm lại với cùng từ khoá
function rescope(o){for(const k in o)af.elements[k].value=o[k];post(D.q,DSH?'dashboard':D.process&&o.tm?'process':'search')}
const hint=idHint($('sqf').elements.q,$('idHint'),()=>$('sqf').requestSubmit());
$('sqf').addEventListener('submit',e=>{
  const id=hint.pick();
  if(id){e.preventDefault();post(id.id,id.act);return}
  $('sqf').elements.act.value=DSH?'dashboard':'search';
});
function openp(p,at){p.hidden=false;const r=at.getBoundingClientRect();p.style.left=Math.max(8,Math.min(r.left,innerWidth-p.offsetWidth-10))+'px';p.style.top=r.bottom+8+'px'}
// ô thời gian 2 dòng: tên khoảng + giờ cụ thể (tính lại mỗi lần làm mới)
function trng(){const f=d=>('0'+d.getDate()).slice(-2)+'/'+('0'+(d.getMonth()+1)).slice(-2),h=d=>d.toTimeString().slice(0,5),m=SC.tm.split('~'),b=m[1]?new Date(m[1]):new Date(),a=m[1]?new Date(m[0]):new Date(b-SC.secs*1000),z=-b.getTimezoneOffset()/60;
  $('tml').textContent=m[1]?'Tuỳ chọn':SC.tm+' qua';$('tmr').textContent=f(a)+' '+h(a)+'–'+(f(a)==f(b)?'':f(b)+' ')+h(b)+' · UTC'+(z<0?'':'+')+z;$('stm').title=$('tmr').textContent;$('updatedAt').textContent='Cập nhật '+new Date().toTimeString().slice(0,8)}
trng();
$('sp').onchange=()=>rescope({name:$('sp').value,sid:'',app:''});
$('stm').onchange=()=>{const v=$('stm').value;if(v=='?'){$('stm').value=SC.tm;openp($('tpop'),$('stm'))}else rescope({tm:v})};
{const m=SC.tm.split('~');if(m[1]){$('tf').value=m[0];$('tt').value=m[1]}}
$('tok').onclick=()=>{const a=$('tf').value,b=$('tt').value;if(!a||!b||a>=b)return alert('Chọn "Từ" trước "Đến".');rescope({tm:a+'~'+b})};
$('sl').innerHTML=[...SC.streams].sort((a,b)=>SC.sid.includes(b[1])-SC.sid.includes(a[1])).map(([t,i])=>`<label><input type=checkbox value="${i}"${SC.sid.includes(i)?' checked':''}> ${esc(t)}</label>`).join('');
document.querySelectorAll('.c1').forEach(b=>b.onclick=()=>{openp($('spop'),b);$('sf').focus()});
$('sf').oninput=()=>{const w=$('sf').value.trim().toLowerCase();$('sl').querySelectorAll('label').forEach(l=>l.hidden=!l.textContent.toLowerCase().includes(w))};
$('sno').onclick=()=>$('sl').querySelectorAll(':checked').forEach(x=>x.checked=false);
$('sok').onclick=()=>{const v=[...$('sl').querySelectorAll(':checked')].map(x=>x.value);if(v.length>20)return alert('Tối đa 20 stream.');rescope({sid:v.join(),app:''})};
addEventListener('mousedown',e=>{for(const p of[$('spop'),$('tpop')])if(!p.hidden&&!p.contains(e.target)&&!e.target.closest('.bc'))p.hidden=true});
{const m=document.createElement('div');m.className='pop cm';m.hidden=true;document.body.append(m);
document.querySelector('.mp').addEventListener('contextmenu',e=>{if(!cur||!e.target.closest('.lr,.gh,#ll'))return;e.preventDefault();
  const r=e.target.closest('#ll .lr'),x=r&&cur.logs[r.dataset.i];
  m.innerHTML=Object.keys(GK).map(k=>`<button type=button data-g=${k}>${grp==k?'✓ ':''}Nhóm theo ${GK[k]}</button>`).join('')+(grp?'<button type=button data-g="">Bỏ nhóm</button>':'')+(x&&x.sv?`<button type=button data-f="${esc(x.sv)}">Chỉ xem ${esc(x.sv)}</button>`:'')+($('lq').value?'<button type=button data-f="">Bỏ lọc</button>':'');
  m.hidden=false;m.style.left=Math.min(e.clientX,innerWidth-m.offsetWidth-8)+'px';m.style.top=Math.min(e.clientY,innerHeight-m.offsetHeight-8)+'px'});
// ponytail: tìm theo cụm từ nguyên văn (không theo field), giá trị dài hơn 200 ký tự thì bỏ qua
document.addEventListener('click',e=>{const v=e.target.closest('.code .js,.code .jn');if(!v||String(getSelection()))return;let s=v.textContent;if(v.classList.contains('js'))try{s=String(JSON.parse(s))}catch(x){}s=s.trim();if(!s||s.length>200)return;
  const p='"'+s.replace(/(["\\])/g,'\\$1')+'"',b=(t,q)=>`<button type=button data-q="${esc(q)}">${t}</button>`;
  m.innerHTML=b('Tìm theo giá trị này',p)+(D.q?b('Thêm vào bộ lọc','('+D.q+') AND '+p):'')+b('Loại trừ',(D.q?'('+D.q+') AND ':'')+'NOT '+p);
  m.hidden=false;m.style.left=Math.min(e.clientX,innerWidth-m.offsetWidth-8)+'px';m.style.top=Math.min(e.clientY,innerHeight-m.offsetHeight-8)+'px'});
m.onclick=e=>{const b=e.target.closest('button');if(!b)return;if('q' in b.dataset){m.hidden=true;return post(b.dataset.q,'search')}if('g' in b.dataset)localStorage.glgrp=grp=b.dataset.g;else $('lq').value=b.dataset.f;m.hidden=true;rl(0)};
addEventListener('mousedown',e=>{if(!m.contains(e.target))m.hidden=true});}
// Dashboard: số do Graylog đếm (không dính giới hạn 500 bản ghi); bấm status -> api có status đó; bấm số -> mở log tương ứng
let DG=null,dst='',dso=[],dap='',DAP=[];const DF=()=>DG&&DG.f||{st:'api_status',api:'url_path',app:'application'},sq=s=>(DG.sq||{})[s]||DF().st+':'+s,dq=()=>[D.q&&'('+D.q+')',dap&&DF().app+':"'+dap.replace(/(["\\])/g,'\\$1')+'"'].filter(Boolean).join(' AND ');const SCOL={SUCCESS:'var(--successBar)',BUSINESS_ERROR:'var(--warnBar)',ERROR:'var(--errorBar)'},SLW=[200,500,1000,2000,3000,5000,10000],fms=v=>v%1000?v+' ms':v/1000+' giây';let dsc=!SLW.includes(dsl);
async function dash(){if(!DG)$('dash').innerHTML='<div class=emp>Đang đếm…</div>';
  try{const b=new URLSearchParams([...new FormData(af)].filter(x=>x[0]!='q'&&x[0]!='act'));b.set('q',dq());b.set('slow',dsl);
    DG=await(await fetch(af.action.replace(/ask$/,'agg'),{method:'POST',body:b})).json();if(!dap)DAP=DG.app;rdash()}
  catch(e){$('dash').innerHTML='<div class=emp>Không đếm được. Kiểm tra từ khoá đang tìm (phải là cú pháp Graylog hợp lệ) hoặc kết nối tới server.</div>'}}
function rdash(){if(dst&&!DG.st.some(x=>x[0]==dst))dst='';sessionStorage.gldst=JSON.stringify({dst,dso});const tot=DG.st.reduce((s,x)=>s+x[1],0),slow=Object.fromEntries(DG.slow),last=Object.fromEntries(DG.last),A={},sl=fms(dsl);
  DG.api.forEach(([p,s,n])=>{const a=A[p]=A[p]||{p,n:0,slow:slow[p]||0,last:Math.floor((last[p]||0)/1000)*1000};a[s]=n;a.n+=n});
  Object.values(A).forEach(a=>{a.errors=(a.BUSINESS_ERROR||0)+(a.ERROR||0);a.pe=a.errors/a.n*100});
  // sắp xếp nhiều cột: mỗi lần bấm là sắp lại trên bảng đã sắp trước đó (số = thứ tự bấm), nên cột bấm sau cùng quyết định, các cột trước giữ thứ tự khi bằng nhau
  const ks=dso.length?dso:[[dst||'n',1]],rows=Object.values(A).filter(a=>!dst||a[dst]).sort((x,y)=>{for(const[k,d]of[...ks].reverse()){const c=(k=='p'?x.p.localeCompare(y.p):(y[k]||0)-(x[k]||0))*d;if(c)return c}return 0}),col=s=>SCOL[s]||'var(--muted)',
    th=(c,l)=>{const i=ks.findIndex(x=>x[0]==c);return `<th data-o=${c}${i<0?'':' class=on'}>${l} ${i<0?'<i>↕</i>':(ks[i][1]>0?'↓':'↑')+(ks.length>1?'<sup>'+(i+1)+'</sup>':'')}</th>`},td=(a,c,s)=>a[c]?`<td data-s="${s}">${a[c]}</td>`:'<td class=z>0</td>';
  // lỗi là gì: donut theo loại lỗi (10 loại nhiều nhất + phần còn lại màu xám), mỗi dòng kèm application · api bị nhiều nhất
  const E=(DG.err||[]).filter(x=>!dst||x[0]==dst),et=E.reduce((a,x)=>a+x[2],0),ECOL=['var(--errorBar)','var(--late)','var(--pu)','var(--timing)','var(--warnBar)','#ae5481','#5377a7','#aa875b','#b86958','#8d9db6'];
  let eo=25;const edn=E.slice(0,10).map((x,i)=>[x[1],x[2],ECOL[i]]).concat(E.length>10?[['Các lỗi khác',E.slice(10).reduce((a,x)=>a+x[2],0),'#666']]:[]).map(([w,n,c])=>{const p=n/et*100,r=`<circle r=15.915 cx=21 cy=21 fill=none stroke="${c}" stroke-width=5 stroke-dasharray="${p} ${100-p}" stroke-dashoffset=${eo}><title>${esc(w)}: ${n} (${p.toFixed(1)}%)</title></circle>`;eo-=p;return r}).join('');
  // donut: chu vi 100 nên phần trăm chính là độ dài nét
  let off=25;const donut=DG.st.map(([s,n])=>{const p=n/tot*100,c=`<circle data-st="${esc(s)}" r=15.915 cx=21 cy=21 fill=none stroke="${col(s)}" stroke-width=${dst==s?7:5} stroke-dasharray="${p} ${100-p}" stroke-dashoffset=${off} opacity=${!dst||dst==s?1:.3}><title>${esc(s)}: ${n} (${p.toFixed(1)}%)</title></circle>`;off-=p;return c}).join('');
  // cột theo thời gian: chồng các status; đang chọn một status thì chỉ vẽ status đó để lỗi ít không bị SUCCESS đè
  const T=DG.time.map(([t,v])=>[Date.parse(t),v]),ss=(dst?[dst]:['SUCCESS','BUSINESS_ERROR','ERROR'].concat(DG.st.map(x=>x[0]).filter(s=>!SCOL[s]))),
    step=Math.min(...T.slice(1).map((x,i)=>x[0]-T[i][0]),36e5)||6e4,t0=T.length?T[0][0]:0,nb=T.length?Math.round((T[T.length-1][0]-t0)/step)+1:1,
    hmax=Math.max(1,...T.map(([,v])=>ss.reduce((a,s)=>a+(v[s]||0),0))),tf=t=>{const d=new Date(t);return (MD||nb*step>864e5-1?('0'+d.getDate()).slice(-2)+'/'+('0'+(d.getMonth()+1)).slice(-2)+' ':'')+d.toTimeString().slice(0,5)},
    bars=T.map(([t,v])=>{let y=100;const x=(t-t0)/step;return ss.map(s=>{const h=(v[s]||0)/hmax*100;y-=h;return h?`<rect x=${x+.1} y=${y} width=.8 height=${h} fill="${col(s)}"><title>${tf(t)} · ${esc(s)}: ${v[s]}</title></rect>`:''}).join('')}).join('');
  // nhiều application: mỗi cái một thanh, bấm để xem riêng cả dashboard cho application đó
  const AP={};DAP.forEach(([p,s,n])=>{const a=AP[p]=AP[p]||{p,n:0};a[s]=n;a.n+=n});const aps=Object.values(AP).sort((x,y)=>y.n-x.n),amax=Math.max(1,...aps.map(a=>a.n)),
    aph=aps.length>1?'<h3>Theo application<small>bấm một application để xem riêng biểu đồ và bảng API của nó</small></h3><div class=dlg>'+aps.map(a=>`<button type=button class="dab${dap==a.p?' on':''}" data-ap="${esc(a.p)}"><b>${esc(a.p)}</b><span class=br>${Object.keys(a).filter(s=>s!='p'&&s!='n').sort((x,y)=>(x!='SUCCESS')-(y!='SUCCESS')||(x=='ERROR')-(y=='ERROR')).map(s=>`<u style="width:${a[s]/amax*100}%;background:${col(s)}" title="${esc(s)}: ${a[s]}"></u>`).join('')}</span><span>${a.n}<small>${(a.BUSINESS_ERROR||0)+(a.ERROR||0)} lỗi</small></span></button>`).join('')+'</div>':'';
  // câu kết luận đầu Dashboard; chỉ hiện khi status đúng 3 nhóm quen thuộc (bảng đếm theo level/source thì không kết luận bừa)
  const ticks=[...new Set([0,1,2,3,4].map(i=>Math.round(hmax*i/4)))];
  const dates=[...new Set([0,1,2,3].map(i=>Math.round((nb-1)*i/3)))];
  const cnt=k=>(DG.st.find(x=>x[0]==k)||[0,0])[1],kE=cnt('ERROR'),kB=cnt('BUSINESS_ERROR'),EA=DG.err||[],hm=t=>tf(t)+new Date(t).toTimeString().slice(5,8),lt=Math.max(0,...Object.values(last)),le=Math.max(0,...EA.flatMap(x=>x[4].map(p=>p[3]||0))),rg=esc($('tml').textContent+(dap?' · '+dap:'')),
    sumh=!tot||!DG.st.every(x=>SCOL[x[0]])?'':kE+kB?`<div class=dsum><b>Có ${kE} log lỗi kỹ thuật, ${kB} log BUSINESS_ERROR trong ${tot} log</b> · ${rg}${le?' · lỗi gần nhất lúc '+hm(le):''}${EA[0]?`<button type=button data-eq="${esc(sq(EA[0][0])+' AND '+EA[0][3])}">Nhiều nhất: “${esc(EA[0][1])}” ở ${esc(EA[0][4][0][1])} (${EA[0][2]} lần) — bấm để mở các log đó</button>`:''}</div>`
      :`<div class="dsum ok"><b>Chưa ghi nhận lỗi trong log đã nhận</b> · ${rg} · ${tot} log${lt?' · log cuối lúc '+hm(lt):''}<small>Chỉ dựa trên log: service ngừng gửi log thì không hiện ở đây.</small></div>`;
  $('dash').innerHTML=(D.q||dap?'<div class=dscope>'+esc([dap,D.q].filter(Boolean).join(' · '))+'</div>':'')+`<h3 hidden>Trạng thái${dap?' · '+esc(dap):''}<small>${tot} log API${D.q?' khớp “'+esc(D.q)+'”':''} · bấm một status để xem các API có status đó</small></h3>`+(tot?`<div class="dch volume"><svg class=dn viewBox="0 0 42 42">${donut}<text x=21 y=20.5 text-anchor=middle>${tot}</text><text x=21 y=25.5 text-anchor=middle class=s>log API</text></svg><div class=dlg>`+
    `<div class="dsb count"><b>Log API</b><span>${tot.toLocaleString('vi-VN')}</span></div>`+
    DG.st.map(([s,n])=>`<button type=button class="dsb${dst==s?' on':''}" data-st="${esc(s)}" style="--c:${col(s)}" title="${esc(s)}"><b>${esc(SL[s]||s)}</b><span>${n.toLocaleString('vi-VN')}<small>${(n/tot*100).toFixed(1)}%</small></span></button>`).join('')+
    `</div><div class=dtl><div><span>${dst?esc(dst):'Log'} theo thời gian</span><span>cao nhất ${hmax} / cột</span></div><div class=plot>${ticks.map(y=>`<span style="bottom:${y*100/hmax}%"><i>${y}</i></span>`).join('')}<svg viewBox="0 0 ${nb} 100" preserveAspectRatio=none>${bars}</svg></div><div class=dates>${T.length?dates.map(i=>`<span>${tf(t0+i*step)}</span>`).join(''):''}</div></div></div>`:'<div class=emp>Không có log API nào trong phạm vi này.</div>')+
    (E.length?`<h3>Lỗi là gì<small>${et} lỗi · ${E.length} loại${E.length>10?', hiện 10 loại nhiều nhất':''} · bấm một dòng để mở các log đó</small></h3><div class=dch style="grid-template-columns:132px minmax(0,1fr);align-items:start"><svg class=dn viewBox="0 0 42 42">${edn}<text x=21 y=20.5 text-anchor=middle>${et}</text><text x=21 y=25.5 text-anchor=middle class=s>lỗi</text></svg><div class=dlg>`+
    E.slice(0,10).map(([s,w,n,q,pl],i)=>`<button type=button class=dab style="grid-template-columns:10px minmax(0,1fr) 18% 170px" data-eq="${esc(sq(s)+' AND '+q)}"><i style="width:10px;height:10px;border-radius:50%;background:${ECOL[i]}"></i><span class=ew><b style="display:block" title="${esc(w)}">${esc(w)}</b><small style="display:block;margin:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(pl[0][0]+' · '+pl[0][1])}${pl.length>1?` (${pl[0][2]}) · và ${pl.length-1} nơi khác`:''}</small><span class=etip><i>Application</i><i>API</i><i>Số lần</i><i>Gần nhất</i>${pl.slice(0,5).map(x=>`<span class=ea>${esc(x[0])}</span><span class=ep>${esc(x[1])}</span><span class=en>${x[2]}</span><span class=et>${x[3]?tf(x[3])+new Date(x[3]).toTimeString().slice(5,8):''}</span>`).join('')}${pl.length>5?`<em>… và ${pl.length-5} nơi khác</em>`:''}</span></span><span class=br><u style="width:${n/E[0][2]*100}%;background:${ECOL[i]}"></u></span><span style="text-align:right">${n}<small>${(n/et*100).toFixed(1)}%</small><small style="color:${col(s)};opacity:1">${esc(SL[s]||s)}</small></span></button>`).join('')+'</div></div>':'')+
    `<h3>${dst?'API có '+esc(dst):'Theo API'}<button type=button id=columns aria-pressed=false>Chi tiết</button><label class=dsl>Ngưỡng chậm <select id=dsl>${SLW.map(v=>`<option value=${v}${!dsc&&v==dsl?' selected':''}>≥ ${fms(v)}`).join('')}<option value=0${dsc?' selected':''}>Nhập số…</select>${dsc?`<input id=dsn type=number min=1 max=9999999 value=${dsl}> ms`:''}</label>${dso.length?'<button type=button class=dsr id=dsr>Bỏ sắp xếp</button>':''}</h3><table class=dt><tr>${th('p','API')}${th('n','Log API')}${th('errors','Log lỗi')}${th('BUSINESS_ERROR','Lỗi nghiệp vụ')}${th('ERROR','Lỗi kỹ thuật')}${th('pe','% lỗi')}${th('last','Gần nhất')}${th('slow','Log chậm')}</tr>`+
    rows.map(a=>`<tr data-p="${esc(a.p)}"><td data-s="${dst?esc(sq(dst)):''}">${esc(a.p)}</td>${td(a,'n','')}${td(a,'errors',esc('('+sq('BUSINESS_ERROR')+' OR '+sq('ERROR')+')'))}${td(a,'BUSINESS_ERROR',esc(sq('BUSINESS_ERROR')))}${td(a,'ERROR',esc(sq('ERROR')))}<td>${a.pe.toFixed(1)}%</td><td>${a.last?tf(a.last)+new Date(a.last).toTimeString().slice(5,8):''}</td>${td(a,'slow',esc(DG.slowq))}</tr>`).join('')+'</table>'+aph+sumh;
  const columns=$('columns'),table=$('dash').querySelector('.dt');
  const layout=()=>{
    const full=sessionStorage.glColumns==='more';table.classList.toggle('expanded',full);
    columns.textContent=full?'Thu gọn':'Chi tiết';columns.setAttribute('aria-pressed',String(full));
  };
  columns.onclick=()=>{sessionStorage.glColumns=table.classList.contains('expanded')?'':'more';layout()};layout();
  if($('dsl'))$('dsl').onchange=()=>{const v=+$('dsl').value;dsc=!v;if(v)setSlowThreshold(v);else{rdash();$('dsn').select()}};
  if($('dsn'))$('dsn').onchange=()=>{const v=Math.floor(+$('dsn').value);if(v>0&&v<1e7){setSlowThreshold(v)}}}
function setSlowThreshold(value,save=true){
  if(save)localStorage.glslow=value;
  dsl=value;
  if(!save)dsc=!SLW.includes(dsl);
  rt();
  if(cur){
    metrics(cur);
    const top=$('db').scrollTop;
    rl();rd();
    $('db').scrollTop=top;
  }
  if(DSH)dash();
}
addEventListener('storage',e=>{
  if(e.key!=='glslow')return;
  setSlowThreshold(+e.newValue||1000,false);
});
function setd(v){DSH=v;
  (v?toolbar:document.body.classList.contains('showTrace')?$('extras'):toolbarSlot).append($('aiResults'),$('rb'));document.body.classList.toggle('dashboard',!!v);
  $('navDash').classList.toggle('active',!!v);$('navSearch').classList.toggle('active',!v);sessionStorage.gldsh=v?1:'';$('g3').hidden=v;$('dash').hidden=!v;$('dbt').classList.toggle('on',!!v);if(v){document.querySelectorAll('[data-md]').forEach(b=>b.classList.remove('on'));dash()}}
$('dbt').onclick=()=>setd(1);
// mở log từ Dashboard xong thì có nút quay lại đúng Dashboard lúc nãy (từ khoá, status, application, sắp xếp)
{let k;try{k=JSON.parse(sessionStorage.glrest||'null')}catch(e){}sessionStorage.removeItem('glrest');if(k){dst=k.dst;dso=k.dso;dap=k.dap;setTimeout(()=>setd(1))}
 // đang ở Dashboard mà tìm lại / đổi stream / đổi thời gian thì trang mới vẫn mở Dashboard, giữ status và sắp xếp
 else if(D.dashboard){try{const o=JSON.parse(sessionStorage.gldst);dst=o.dst||'';dso=o.dso||[]}catch(e){}setTimeout(()=>setd(1))}
 let b;try{b=JSON.parse(sessionStorage.glback||'null')}catch(e){}if(b&&b.nm==af.name.value&&!k){const x=document.createElement('button');x.type='button';x.className='dsr';x.style.cssText='float:none;margin:0 0 0 14px';x.textContent='← Quay lại Dashboard';
  x.onclick=()=>{sessionStorage.glrest=sessionStorage.glback;sessionStorage.removeItem('glback');post(b.q,'search')};$('indexTitle').after(x)}}
document.querySelectorAll('[data-md]').forEach(b=>b.addEventListener('click',()=>setd(0)));
$('dash').onclick=e=>{const b=e.target.closest('[data-st]'),h=e.target.closest('th[data-o]'),c=e.target.closest('td[data-s]');
  const ap=e.target.closest('[data-ap]'),eq=e.target.closest('[data-eq]');if(eq){sessionStorage.glback=JSON.stringify({nm:af.name.value,q:D.q,dst,dso,dap});sessionStorage.gldsh='';post([dq(),eq.dataset.eq].filter(Boolean).join(' AND '),'search')}else if(ap){dap=dap==ap.dataset.ap?'':ap.dataset.ap;dst='';dash()}else if(b){dst=dst==b.dataset.st?'':b.dataset.st;dso=[];rdash()}else if(e.target.id=='dsr'){dso=[];rdash()}else if(h){const x=dso.find(x=>x[0]==h.dataset.o);dso=dso.filter(y=>y!=x).concat([[h.dataset.o,x?-x[1]:1]]);rdash()}
  else if(c){const p=c.parentNode.dataset.p;sessionStorage.glback=JSON.stringify({nm:af.name.value,q:D.q,dst,dso,dap});sessionStorage.gldsh='';post([dq(),c.dataset.s,p=='(Empty Value)'?'NOT _exists_:'+DF().api:DF().api+':"'+p.replace(/(["\\])/g,'\\$1')+'"',c.dataset.s?'':'_exists_:'+DF().st].filter(Boolean).join(' AND '),'search')}};
// treo máy: dữ liệu đã cũ 30 phút thì tự lấy mới; cửa sổ / tab đang ẩn thì đợi tới lúc mở lại mới lấy
function stale(){if(!document.hidden&&!document.body.classList.contains('inAI')&&Date.now()-last>=18e5)reload()}setInterval(stale,6e4);addEventListener('visibilitychange',stale);addEventListener('focus',stale);
$('rb').onclick=reload;$('ar').value=sessionStorage.ar||0;$('ar').onchange=()=>{sessionStorage.ar=$('ar').value;auto()};auto();
</script>"""


def parse_api(msg):
    # log khuôn "== INFO API ==\nTrace ID: …\nStep: …\nURL: …" -> dict các trường; khuôn khác -> None
    p = re.split(r'^(Trace ID|Step|URL|Description|Headers|Request Body|Duration|Status|Exception|Message|Response): ', msg, flags=re.M)
    d = dict(zip(p[1::2], (re.sub(r'\n=+[^\n]*=+\s*$', '', v.strip()).strip() for v in p[2::2])))
    return d if 'URL' in d and ('Trace ID' in d or 'INFO API' in msg) else None


# trace_id của BUS là request ID. traceId của hệ thống tracing có thể khác.
TRACE_KEY = re.compile(r'[A-Za-z0-9._:-]{1,128}')


def trace_key(v):
    s = str(v or '').strip()
    return s if TRACE_KEY.fullmatch(s) and s.lower() not in ('null', 'none', 'undefined', '-', '0') else ''


def as_object(value):
    if isinstance(value, str) and value.lstrip().startswith('{'):
        try: value = json.loads(value)
        except (ValueError, RecursionError): return {}
    return value if isinstance(value, dict) else {}


def header_id(value):
    # Gateway dùng requestHeader: {"X-Requestid": ["…"]}, Spring dùng [x-requestid:"…"].
    headers = as_object(value)
    for name, field in headers.items():
        if str(name).lower() in ('x-requestid','x-request-id'):
            if isinstance(field, list):
                return field[0] if len(field) == 1 else ''
            return field
    if not headers and isinstance(value, str):
        match = re.search(r'''(?i)(?:^|[\s\[,{])["']?x-request-?id["']?\s*[:=]\s*\[?["']?([\w.:-]+)''', value)
        if match: return match[1]
    return ''


def http_request_key(text):
    # Log HTTP của Pricing có thể chứa ID khác trong JSON sau dòng trống.
    # Chỉ đọc khối header, kể cả khi logger ghi ký tự xuống dòng dạng escape.
    if not re.match(r'(?i)^\s*(?:Received\b|(?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+\S+\s+HTTP/)', text):
        return None
    lines = text.replace('\r\n', '\n')
    if '\n' not in lines:
        lines = lines.replace(r'\r\n', '\n').replace(r'\n', '\n')
    block, separator, _ = lines.partition('\n\n')
    fields = re.findall(r'(?im)^x-request-?id[ \t]*:([^\n]*)', block)
    if not separator and not fields and not re.search(r'(?m)^[-\w]+:', block):
        return None
    ids = {trace_key(value) for value in fields}
    return ids.pop() if len(ids) == 1 else ''


def trace_keys(m, api):
    msg = str(m.get('message', ''))
    obj = {} if api else as_object(msg)
    headers = (m.get('api_headers') or (api or {}).get('Headers') or obj.get('requestHeader')
               or obj.get('headers') or obj.get('Headers') or {})
    keys = [m.get('x_request_id'), m.get('x_requestid'), obj.get('x-requestid'), obj.get('x-request-id'),
            header_id(headers), m.get('trace_id'), (api or {}).get('Trace ID'), obj.get('trace_id'),
            m.get('request_id'), m.get('requestId'), obj.get('requestId'), obj.get('request_id')]
    tracing = [m.get('traceId'), obj.get('traceId')]
    # SOM: payload có thể là JSON đã serialize. Chỉ lấy ID có nhãn trong thông điệp log,
    # không quét UUID tùy ý trong body và không nối các ID mâu thuẫn với trường có cấu trúc.
    if not api and not any(keys):
        payload = as_object(obj.get('payload'))
        text = str(payload.get('message') or obj.get('message') or ('' if obj else msg))
        http_id = http_request_key(text)
        if http_id is not None:
            # traceId (tracing) có thể khác X-Requestid. Không nối nếu header mâu thuẫn.
            keys.append(http_id)
        elif not any(tracing):
            values = re.findall(r'''(?i)\b(?:request_?id|trace_id)["']?\s*[:=]\s*["']?([a-z0-9_.:-]{1,128})(?![a-z0-9_.:-])''', text)
            ids = {trace_key(s) for s in values + [payload.get('trace_id'), payload.get('requestId'), payload.get('request_id')]} - {''}
            if len(ids) == 1: keys.extend(ids)
    return list(dict.fromkeys(k for k in map(trace_key, keys + tracing) if k))


def http_code(m):
    return next((str(m[k]) for k in ('http_status','http_status_code','http_response_code') if re.fullmatch(r'[1-5]\d\d',str(m.get(k,'')))),'')


def api_fields(m):
    a = parse_api(str(m.get('message', ''))) or {}
    if not a and (m.get('api_url') or m.get('url_path')) and ('api_status' in m or 'duration_ms' in m or http_code(m)):
        a['URL'] = ('%s %s' % (m.get('api_method') or 'API', m.get('api_url') or m['url_path']))
    if not a: return None
    for field, key in [('api_status','Status'), ('call_seq','Step'), ('api_description','Description'),
                       ('api_headers','Headers'), ('request_body','Request Body'), ('response_body','Response')]:
        if m.get(field) is not None and (key not in a or key in ('Status','Step')):
            a[key] = str(m[field])
    if m.get('duration_ms') is not None: a['Duration'] = str(m['duration_ms']) + ' ms'
    return a


def trace_query(keys):
    # Một số Graylog chỉ tìm trong message khi không chỉ rõ field.
    return ' OR '.join('("%s" OR trace_id:"%s" OR traceId:"%s" OR x_request_id:"%s" OR x_requestid:"%s" OR request_id:"%s" OR requestId:"%s")'
                       % ((k,) * 7) for k in keys)


def page_data(result):
    code, out = result
    if code: return None
    try: d = json.loads(out)
    except ValueError: return None
    if not isinstance(d, dict) or not isinstance(d.get('messages'), list): return None
    if not all(isinstance(row,dict) and isinstance(row.get('message'),dict) for row in d['messages']): return None
    return d


def incomplete(data):
    if data is None: return 'Không tải được log bổ sung'
    rows = data['messages']
    total = data.get('total_results')
    if not isinstance(total, int) or total < len(rows): return 'Chưa xác nhận số log'
    if total > len(rows): return 'Mới tải %d/%d bản ghi' % (len(rows), total)
    if data.get('errors') or data.get('timed_out'): return 'Graylog trả về một phần dữ liệu'
    return ''


def message_ref(row):
    m = row.get('message', {})
    if not (row.get('index') and m.get('_id')): return ''
    return '%s/%s' % (row['index'], m['_id'])


def row_summary(row):
    m = row['message']
    api = api_fields(m) or {}   # log khuôn "== INFO API ==": hiện mô tả / URL của API, không phải dòng đầu của khuôn
    return {'lk':message_ref(row), 'time':str(m.get('timestamp','')),
            'sv':str(m.get('application') or m.get('service_name') or m.get('source') or ''),
            'title':str(api.get('Description') or api.get('URL') or m.get('message') or '')[:280],
            'status':str(m.get('api_status') or m.get('level',''))}


def process_search(name, tm, key, stats=None, sid='', app=''):
    """Đọc các trang trong cùng cửa sổ. Tách bản lặp do truy vấn nhiều ID khỏi bản trùng trên các index."""
    if tm in SECS or tm == WIDE:
        end = datetime.datetime.now(datetime.timezone.utc)
        window = '~'.join(v.isoformat(timespec='milliseconds').replace('+00:00','Z')
                          for v in (end - datetime.timedelta(seconds=SECS.get(tm, WIDE_SECS)), end))
    else:
        window = rng(tm)
    known, pending, accepted, docs = {key}, [key], {}, {}
    conflicts = False

    def finish(issue=''):
        unmatched = [row_summary(row) for ref,row in docs.items() if ref not in accepted]
        if stats is not None:
            stats.update(read=len(docs), linked=len(accepted), unmatched=unmatched)
        if conflicts and not issue: issue = 'Có ID khác cùng traceId, đã tách riêng'
        if unmatched and not issue: issue = 'Có bản ghi chưa ghép được'
        return list(accepted.values()), issue

    # Một trang tối đa 500 bản ghi. Mỗi ID chỉ được truy vấn một lần.
    budget = 8
    while pending:
        batch, pending = pending[:2], pending[2:]
        query = trace_query(batch)
        offset, total, page_ids = 0, None, set()
        while True:
            if not budget: return finish('Đã chạm giới hạn 8 trang, hãy thu hẹp thời gian')
            budget -= 1
            d = page_data(gl('_search', name, sid, app, window, query, str(offset)))
            if d is None: return finish('Không tải được trang log tiếp theo' if docs else 'Không truy vấn được Graylog')
            rows = d['messages']
            for row in rows:
                m = row['message']
                ref = message_ref(row)
                if ref:
                    if ref in page_ids: return finish('Trang log bị lặp, hãy thu hẹp thời gian')
                    page_ids.add(ref)
                else:
                    ref = ('row', len(docs))
                docs[ref] = row
                if ref in accepted: continue
                keys = trace_keys(m, api_fields(m))
                if not known.intersection(keys): continue
                # Không lan sang một request BUS khác chỉ vì trùng traceId của hệ thống tracing.
                if (m.get('traceId') in known and m.get('traceId') != key
                        and len(keys) > 1
                        and keys[0] not in known
                        and not known.intersection(k for k in keys if k != m.get('traceId'))):
                    conflicts = True
                    continue
                accepted[ref] = row
                for k in keys:
                    if k in known: continue
                    if len(known) >= 24: return finish('Quá nhiều ID liên kết, cần kiểm tra riêng')
                    known.add(k)
                    pending.append(k)
            if d.get('errors') or d.get('timed_out'): return finish('Graylog trả về một phần dữ liệu')
            if total is None: total = d.get('total_results')
            offset += len(rows)
            if not isinstance(total, int) or total != d.get('total_results') or offset > total:
                return finish('Số log thay đổi khi tải, hãy thử lại')
            if offset == total: break
            if not rows: return finish('Mới tải %d/%d bản ghi' % (offset, total))
    return finish()


def received(ref):
    """Thứ tự Graylog nhận bản ghi, lấy từ _id (UUID v1 chứa giờ nhận). Service ghi log dồn từng đợt thì cả đợt
    trùng một mili giây, chỉ còn thứ tự này là đúng. Chỉ dùng để so các log cùng giờ; lấy dư để vừa số của JavaScript."""
    try: u = uuid.UUID(str(ref or '').split('/')[-1])
    except ValueError: return 0
    return u.time % 10**15 if u.version == 1 else 0


def elapsed_ms(api):
    match = re.fullmatch(r'(\d{1,12}(?:\.\d+)?)\s*ms', (api or {}).get('Duration', ''), re.I)
    return float(match[1]) if match else None


def incoming(service, api, role=''):
    """Log ghi ở phía nhận request? Đường dẫn mang tên chính service, hoặc là /api/… với host trống / IP của máy.
    Lời gọi ra service khác có tên miền hoặc tên service đó trong đường dẫn."""
    if not api or role == 'CLIENT': return False
    m = re.match(r'\S+ (?:https?://([^/]*))?/([^/?]*)', api['URL'])
    return role == 'SERVER' or bool(m) and (m[2] == service or m[2] == 'api' and re.fullmatch(r'([\d.]*|%s)(:\d+)?' % re.escape(service), m[1] or '') is not None)


def covers(p, x):
    """p bao trọn x về thời gian. Đồng hồ và giờ ghi log lệch nhẹ nên cho dư 10%, tối đa 30 ms."""
    slack, end, last = max(1, min(30, (p['ms'] or 0) * .1)), p['k'] * 1000, x['k'] * 1000
    return end - (p['ms'] or 0) - slack <= last - (x['ms'] or 0) and last <= end + slack


def summarize(gid, logs, issue):
    logs.sort(key=lambda x: (x['k'], x['q']))
    apis = [x for x in logs if x['api']]
    # Không so Step giữa các service. Controller POS dùng /api/pos/,
    # log có parent hoặc là lời gọi client không phải API đầu vào.
    entries = [x for x in apis if x['entry']]
    if not entries:
        entries = [x for x in apis if re.match(r'^\S+ (?:https?://[^/]+)?(?:/erp-pos-bus-service)?/api/pos(?:/|[?]|$)', x['api']['URL'], re.I) and not x['child']]
    if not entries:
        # Đầu vào = request đi vào service mà không nằm trong lời gọi nào khác, và bao trọn mọi API còn lại.
        entries = [p for p in apis if p['in'] and not p['child'] and not any(
            o is not p and covers(o, p) and ((o['ms'] or 0) > (p['ms'] or 0) or not o['in'] and o['sv'] != p['sv']) for o in apis)]
        if len(entries) == 1 and not all(covers(entries[0], x) for x in apis):
            entries = []
    root = entries[0] if len(entries) == 1 else None
    t = {'id':gid, 'logs':logs, 't':logs[0]['t'][:8], 'd':logs[0]['d'], 'st':'', 'kind':'unk',
         'full':not issue, 'issue':issue, 'name':logs[0]['sv'] or 'Trace', 'path':logs[-1]['ti'][:120], 'dur':''}
    if not apis: return t
    if not root:
        t['name'] = 'Nhiều API đầu vào' if entries else 'Thiếu log API đầu vào'
        t['path'] = ('Có %d API có thể là đầu vào' % len(entries) if entries else 'Chưa rõ kết quả và tổng thời gian')
        # Khoảng quan sát giữa các bước, không cộng thời lượng các lời gọi song song.
        timed = [x for x in apis if x['k']]
        if len(timed) > 1 and any(x['ms'] is not None for x in timed):
            start = min(x['k'] * 1000 - (x['ms'] or 0) for x in timed)
            t['dur'] = 'Khoảng quan sát ≈ %d ms' % round(timed[-1]['k'] * 1000 - start)
        return t
    root['root'] = True
    a = root['api']
    t.update(name=root['ti'], path=re.sub(r'^(\S+ )\w+://[^/]+', r'\1', a['URL']).split('?')[0], dur=a.get('Duration',''), st=a.get('Status',''))
    if not issue:
        http = root.get('http','')
        if t['st'] in ('ERROR','BUSINESS_ERROR') or http >= '400': t['kind'] = 'bad'
        elif t['st'] == 'SUCCESS' or (not t['st'] and http.startswith('2')): t['kind'] = 'ok'
    return t



def json_title(msg):
    """Log JSON: lấy câu thông báo hoặc tên hàm bên trong làm tiêu đề, thay vì đầu cục JSON (giống nhau ở mọi dòng)."""
    obj = as_object(msg); payload = as_object(obj.get('payload')); extra = as_object(payload.get('extra'))
    name = str(extra.get('interceptor_report_name') or '').rsplit('.', 1)[-1]
    if name and extra.get('execution_time'): name += ' · %s ms' % extra['execution_time']
    return str(payload.get('message') or obj.get('message') or name or msg)


def log_item(M, api, keys, hit=False):
    """Một bản ghi Graylog thành dữ liệu cho danh sách, cây API và khung Chi tiết bước."""
    m = M.get('message', {}); msg = str(m.get('message', ''))
    service = str(m.get('application') or m.get('service_name') or m.get('source') or '')
    try: ts = datetime.datetime.fromisoformat(str(m.get('timestamp','')).replace('Z','+00:00')).astimezone()
    except (ValueError, OverflowError): ts = None
    lvn = str(m.get('level',''))
    http = http_code(m)
    if api:
        lv = 'e' if http >= '400' or api.get('Status','SUCCESS') != 'SUCCESS' else 'i'
        ti = api.get('Description') or re.sub(r'^(\S+ )\w+://[^/]+', r'\1', api['URL']).split('?')[0]
    else:
        lv = ('e' if int(lvn)<=3 else 'w' if int(lvn)==4 else 'i') if re.fullmatch(r'[0-9]{1,3}',lvn) else 'e' if re.search(r'error|exception|fail', msg, re.I) else 'i'
        ti = json_title(msg).strip().split('\n')[0][:200]
    parent = trace_key(m.get('parentSpanId') or m.get('parent_span_id'))
    role = str(m.get('span_kind') or '').upper()
    return {
        'k': ts.timestamp() if ts else 0, 't': ts.strftime('%H:%M:%S.%f')[:-3] if ts else '', 'd': ts.strftime('%d/%m') if ts else '', 'lv': lv,
        'sv':service, 'ti':ti,
        'http':http, 'api':api, 'm':'' if api else msg, 'ms':elapsed_ms(api),
        'entry':str(m.get('is_root','')).lower() in ('1','true'), 'child':bool(parent or role=='CLIENT'), 'role':role, 'in':incoming(service, api, role),
        'span':trace_key(m.get('spanId') or m.get('span_id')), 'parent':parent, 'keys':keys,
        'ex':'\n'.join(str(m[k]) for k in ('exceptionClass','exceptionMessage','api_exception','api_exception_message') if m.get(k)) or (api or {}).get('Message','') or (api or {}).get('Exception',''),
        'hit': hit,
        'lk':message_ref(M), 'q':received(message_ref(M)), 'source':str(m.get('source') or ''),
        'cluster':str(m.get('cluster') or ''), 'thread':str(m.get('threadName') or m.get('thread_name') or ''), 'trace':str(m.get('traceId') or ''),
        'logger':str(m.get('loggerName') or ''), 'method':str(m.get('sourceMethodName') or ''),
        'className':str(m.get('sourceClassName') or ''), 'store':str(m.get('store_id') or ''),
        'user':str(m.get('username') or '')}


def gateway_api(m):
    """Log truy cập của gateway (JSON có executeDuration) thành các trường như log API. Gateway không ghi body."""
    o = as_object(m.get('message', ''))
    if 'executeDuration' not in o or not o.get('fullURL'): return None
    code = str(o.get('statusCodeRaw') or '')
    return {'URL': '%s %s' % (o.get('method') or 'API', o['fullURL']), 'Backend': str(o.get('fullUrlBackend') or ''), 'HTTP': code,
            'Headers': json.dumps(o.get('requestHeader') or {}, ensure_ascii=False, indent=2), 'Duration': '%s ms' % o['executeDuration'],
            'Status': 'ERROR' if code >= '400' else 'SUCCESS'}


def search_page(name, sid, title, app, tm, q, process='', dashboard=False, scoped=False):
    # scoped: tìm đủ log của một ID nhưng chỉ trong các dịch vụ đang chọn
    stats, wide = {}, False
    if process:
        if not scoped: sid = title = app = ''
        rows, process_issue = process_search(name, tm, process, stats, sid, app)
        if not rows and (not process_issue or stats['read']) and tm in SECS and not scoped:   # khoảng do người dùng tự chọn từ – đến thì giữ đúng khoảng đó
            wide = True
            rows, process_issue = process_search(name, WIDE, process, stats)
        data = {'messages':rows} if rows or stats['read'] or not process_issue else None
    else:
        gq = re.sub(r'(?<![\w"-])(%s)(?![\w"-])' % UUID, r'"\1"', q)
        if re.fullmatch(UUID, q, re.I) or re.fullmatch(r'[a-fA-F0-9]{32}', q):
            gq = trace_query([q])
        with ThreadPoolExecutor(2) as ex:
            more = ex.submit(gl, '_search', name, sid, app, rng(tm), '(%s) AND _exists_:trace_id' % (gq or '*'))
            data = page_data(gl('_search', name, sid, app, rng(tm), gq))
    err = ''   # tìm lỗi: vẫn là màn hình Log Explorer (rỗng) kèm thẻ báo lỗi ở trên, để sửa câu tìm ngay tại chỗ
    if data is None:
        data = {}
        if process:
            err = '<p class=flash id=serr>Không tải được toàn luồng. Kiểm tra kết nối rồi thử lại.</p>'
        elif get_streams(name) is None:   # phân biệt lỗi kết nối với lỗi cú pháp: thử một lệnh khác tới cùng server
            err = '<p class=flash id=serr>🔌 Không kết nối được tới Graylog của %s (mạng/VPN, hoặc sai mật khẩu). Từ khoá chưa được kiểm tra.</p>' % E(name)
        tips = [t for t, hit in [('thiếu dấu " đóng', q.count('"') % 2), ('ngoặc ( ) chưa đóng đủ', q.count('(') != q.count(')')),
                                 ('ngoặc [ ] chưa đóng đủ', q.count('[') != q.count(']')), ('sau dấu : chưa có giá trị', re.search(r':\s*[(\[]?\s*($|\)|AND\b|OR\b)', q))] if hit]
        if not err: err = ('<p class=flash id=serr>✏️ Kết nối tốt, nhưng Graylog không chạy được từ khoá <code>%s</code>%s.\n'
                       'Cách sửa: tìm nguyên văn thì bọc trong ngoặc kép: <code>"%s"</code> · tìm theo field: <code>field:giá_trị</code> · ghép điều kiện bằng AND / OR viết hoa.</p>' % (
                           E(q), ' — ' + ', '.join(tips) if tips else ' (sai cú pháp, hoặc truy vấn nặng quá 30 giây)', E(q.replace('"', '\\"'))))
    scope_in = ''.join('<input type=hidden name=%s value="%s">' % (k, E(v)) for k, v in [('name', name), ('sid', sid), ('app', app), ('tm', tm)])
    notes, issues, resolved = [], {}, set()
    msgs = list(data.get('messages', []))
    if process:
        issues[process] = process_issue
        resolved.add(process)
        if not msgs and not err:
            notes.append(process_issue or ('Không tìm thấy log đúng ID trong %s qua, trên mọi dịch vụ.' % WIDE if wide else 'Không tìm thấy log đúng ID trong khoảng đã chọn.'))
    elif isinstance(data.get('total_results'), int) and data['total_results'] > len(msgs):
        extra = page_data(more.result())
        notes.append('Đang xem %d/%d bản ghi mới nhất%s.' % (
            len(msgs), data['total_results'], ' và mẫu có trace ID' if extra else ', không lấy được mẫu có trace ID'))
        if extra: msgs.extend(extra['messages'])

    normalized = {}
    def keys_of(row):
        key = id(row)
        if key not in normalized:
            m = row.get('message', {})
            api = api_fields(m)
            normalized[key] = (row, api, trace_keys(m, api))
        return normalized[key][2]

    initial = len(msgs)
    ids = list(dict.fromkeys(keys[0] for row in msgs for keys in [keys_of(row)] if keys))
    if q and not process:
        # Giữ đúng bộ lọc ở Explorer. Chỉ mở rộng sang stream khác khi chọn Xem toàn luồng.
        batches = [ids[i:min(i+12,75)] for i in range(0, min(75,len(ids)), 12)]
        def expand(batch):
            return page_data(gl('_search', name, sid, app, rng(tm), ' OR '.join('"%s"' % k for k in batch)))
        with ThreadPoolExecutor(6) as pool:
            for batch, part in zip(batches, pool.map(expand, batches)):
                issue = incomplete(part)
                attached = set()
                if part:
                    for row in part['messages']:
                        hit = set(keys_of(row)).intersection(batch)
                        if hit:
                            msgs.append(row)
                            attached.update(hit)
                for k in batch:
                    issues[k] = issue or ('' if k in attached else 'Không xác nhận được log bổ sung')
                    resolved.add(k)
        if len(ids)>75: notes.append('Các trace sau 75 kết quả đầu chỉ có log khớp.')
    # Nối traceId với request ID khi có bằng chứng trên cùng log. ID dùng chung
    # bởi nhiều request không được tự động gộp trong danh sách tìm kiếm.
    links = {}
    if not process:
        for row in msgs:
            keys = keys_of(row)
            for alias in keys[1:]:
                links.setdefault(alias, set()).add(keys[0])
    def canonical(keys):
        if process: return process
        gid = keys[0] if keys else ''
        visited = set()
        while gid not in visited and len(links.get(gid, ())) == 1:
            visited.add(gid)
            gid = next(iter(links[gid]))
        return gid

    seen, groups = set(), {}
    for pos, M in enumerate(msgs):
        m = M.get('message', {})
        msg = str(m.get('message', ''))
        keys = keys_of(M)
        api = normalized[id(M)][1]
        gid = canonical(keys)
        service = str(m.get('application') or m.get('service_name') or m.get('source') or '')
        # Gộp bản sao cùng nội dung trên hai index, giữ các log khác service/step/span.
        ident = (gid, service, msg, tuple(str(m.get(key,'')) for key in (
            'source','timestamp','spanId','span_id','parentSpanId','parent_span_id','span_kind','is_root','call_seq','api_url','api_status','duration_ms',
            'level','trace_id','traceId','request_id','requestId','threadName','loggerName','exceptionMessage','api_exception_message')))
        if ident in seen: continue
        seen.add(ident)
        groups.setdefault(gid, []).append(log_item(M, api, keys, bool(q and not process and pos < initial)))
    T, L = [], []
    for gid, logs in groups.items():
        if not gid:
            L = sorted(logs, key=lambda x:(x['k'], x['q']))
            continue
        issue = issues.get(gid, '')
        if not process:
            if q and gid not in resolved: issue = 'Chỉ có log khớp'
            elif not q: issue = incomplete(data)
        if not issue and (app or sid): issue = 'Đang lọc service'
        T.append(summarize(gid, logs, issue))
    if process:
        stats.update(duplicates=stats['linked']-len(seen), visible=len(seen), issue=process_issue)
    dq = E(q or 'Tóm tắt các log trong phạm vi này: đang xử lý nghiệp vụ gì, có lỗi hay điểm bất thường nào đáng chú ý không?')
    return CSS + RCSS + navigation(name,'results') + """<title>Graylog — %(n)s</title><div class=hd><div class=top><a class=btn href="%(b)s/ask?name=%(nq)s" onclick="if(history.length>1){history.back();return false}" title="Quay lại form tìm">%(ib)s</a><a class=btn id=fw hidden href="javascript:history.forward()">Tới →</a><script>{const S=sessionStorage,fn=()=>+S.fwd||0;addEventListener(`pageshow`,()=>{fw.hidden=!(fn()>0||(window.navigation&&navigation.canGoForward))});addEventListener(`click`,e=>{const a=e.target.closest(`a`);if(!a)return;S.fwd=a.id==`fw`?fn()-1:a.getAttribute(`onclick`)?fn()+1:0},true);addEventListener(`submit`,e=>{if(!e.defaultPrevented)S.fwd=0});}</script>
<span class=ttl>Log Explorer</span><i class=vr></i>
<label class="sx c0" title="Đổi đối tác (tìm trên tất cả stream của đối tác đó)">%(iu)s<select id=sp>%(po)s</select></label>
<button type=button class="sx c1" title="%(stt)s — bấm để đổi stream">%(ily)s<span class=two><small>%(stn)s</small><b>%(stl)s</b></span></button>
<label class="sx c2" title="Đổi khoảng thời gian">%(ical)s<span class=two><b id=tml></b><small id=tmr></small></span><select id=stm>%(to)s</select></label><span id=fv></span><script>/* ngôi sao: lưu / gỡ phạm vi (stream, app, thời gian) + câu tìm đang xem vào Ưa thích; nút bên cạnh mở danh sách để vào nhanh */{const fq=o=>fetch(`%(b)s/fav`,{method:`POST`,body:new URLSearchParams([...new FormData(sqf).entries()].filter(e=>e[0]!=`q`&&e[0]!=`act`).concat([[`q`,sqf.q.defaultValue],[`op`,o]]))}).then(r=>r.text()).then(h=>{fv.innerHTML=fv.querySelector(`details[open]`)?h.replace(`<details`,`<details open`):h}).catch(()=>{});addEventListener(`pageshow`,()=>fq(``));fv.onclick=e=>{if(e.target.closest(`#fvb`))fq(`t`)};addEventListener(`click`,e=>{const d=fv.querySelector(`details[open]`);if(d&&!d.contains(e.target))d.open=false})}</script><span id=lc></span><script>/* nút mở lại hội thoại AI gần nhất của đối tác; hỏi lại mỗi lần trang hiện ra vì bấm Quay lại từ trang chat là trang cũ lấy từ bộ nhớ đệm */addEventListener(`pageshow`,async()=>{try{lc.innerHTML=await(await fetch(`%(b)s/lastchat`,{method:`POST`,body:new URLSearchParams({name:document.querySelector(`#sqf [name=name]`).value})})).text()}catch(_){}})</script></div>
<div class=pop id=spop hidden><input id=sf placeholder="Lọc stream…" autocomplete=off><div id=sl></div><div class=pr2><button type=button class=sm id=sno>Bỏ chọn hết</button><span style="flex:1"></span><button type=button class="p sm" id=sok>Áp dụng</button></div><small style="opacity:.6">Không chọn stream nào = tìm trên tất cả stream.</small></div>
<div class=pop id=tpop hidden><label>Từ<input type=datetime-local id=tf></label><label>Đến<input type=datetime-local id=tt></label><div class=pr2><button type=button class="p sm" id=tok>Áp dụng</button></div></div>
<div class=hr2><strong id=dashHeading>Tổng quan API</strong><form method=post action="%(b)s/ask" class=sq id=sqf>%(scope)s<input type=hidden name=act value=search><button class=sb title="Tìm">%(is)s</button><input name=q value="%(q)s" placeholder="Tìm theo nội dung hoặc ID…" autocomplete=off><kbd>↵</kbd><div class=idHint id=idHint hidden></div></form>
<button class="p b" form=sqf>Tìm log</button>
<form id=aiResults method=post action="%(b)s/ask">%(scope)s<input type=hidden name=q value="%(dq)s"><button class=b name=act value=ai title="Mở tab AI để phân tích kết quả này">%(ia)s Phân tích với AI</button></form></div>
<div class=returnLine><strong id=detailLabel></strong><span id=detailStatus role=status></span></div><div class=hr3><button id=indexBack hidden>← Kết quả</button><strong id=indexTitle></strong><span id=resultTotal></span><div class="tabs mdt"><button type=button data-md=t>Theo request</button><button type=button data-md=a>Tất cả log</button><button type=button data-md=j id=tripTab hidden>Hành trình</button><button type=button id=dbt>Dashboard</button></div><i class=vr></i><span id=cnt>%(nt)d trace · %(nl)d log đã tải</span><select id=tapp hidden style="flex:none;width:auto;max-width:260px" title="Chỉ xem log của một application trong số log đã tải"></select><span style="flex:1"></span>
<span class=up>%(icl)s<span id=updatedAt></span></span><button type=button class="b sm" id=rb title="Lấy log mới nhất với cùng phạm vi và từ khoá, giữ nguyên trace/log đang xem">%(irf)s Làm mới</button><select id=ar title="Tự làm mới sau mỗi khoảng thời gian"><option value=0>Tự động: Tắt<option value=5>Tự động: 5 giây<option value=10>Tự động: 10 giây<option value=15>Tự động: 15 giây<option value=30>Tự động: 30 giây</select></div></div>
<div id=proof hidden></div><form method=post action="%(b)s/ask" id=af hidden>%(scope)s<input type=hidden name=q><input type=hidden name=act></form>
%(err)s<div class=g3 id=g3>
<section class=pane id=index>
<div class=indexControls><span id=resultTabs></span>
<select id=statusFilter aria-label="Trạng thái"><option value=all>Trạng thái</option><option value=ok>API thành công</option><option value=bad>API lỗi</option><option value=missing>Thiếu đầu vào</option><option value=e>Có log lỗi</option><option value=w>Cảnh báo</option></select><div class=fi>%(is)s<input id=tq placeholder="API, Trace ID, giờ, #bước…" aria-label="Lọc request"></div>
<select id=durationFilter aria-label="Thời lượng API chính">
<option value="">Thời lượng</option><option value=slow>Chậm nhất</option><option value=1000>≥ 1 giây</option><option value=3000>≥ 3 giây</option><option value=missing>Thiếu thời lượng</option></select>
</div>
<div class="tableHead traceRow"><button type=button id=sortTime>Thời gian ↓</button><span>API / Trace ID</span><span>Trạng thái API</span><span>Thời lượng</span><span>Dịch vụ</span><span>Log lỗi</span><span></span></div>
<div class=sc id=tl></div>
<button type=button class=lose id=lose>%(il)s<span>Log không có trace ID</span><b class=pill id=ln></b>›</button>
<div class=pf id=tpf><button type=button class=sm id=tpp>‹</button><span id=tpn></span><button type=button class=sm id=tpx>›</button></div><div class=bottomLine><span id=tc></span><span id=zone></span></div></section>
<section class=pane id=journey hidden><div class=indexControls><span id=tripTabs></span></div><div id=tripBody></div></section>
<div class=rc id=rc>
<section class="pane mp"><div class=ph id=mh><div class=pr><h2 id=mn></h2><span class=pr id=mk></span><span style="flex:1"></span><button type=button class="p b sm" id=flow title="Tìm đúng ID trên mọi stream của cùng đối tác trong thời gian đã chọn">Xem toàn luồng</button><button type=button class="b sm" id=ma title="Mở Hội thoại AI để phân tích trace này">%(ia)s Phân tích trace</button><button type=button class="sm b" id=mr aria-label="Copy báo cáo" title="Copy bản tóm tắt trace này để dán vào ticket / chat">%(ic)s Copy báo cáo</button><button type=button class="sm b" id=fs aria-label="Đổi độ rộng chi tiết" title="Phóng to / thu nhỏ chi tiết">%(ifs)s</button></div><div class="sub pr" id=mp></div><div id=warningLine hidden><span id=reason></span></div><button id=scopeWarning hidden></button><div id=metrics></div><div id=msum hidden></div></div>
<div class="pr tb"><button id=clearService hidden></button><button id=clearLevel hidden></button><button id=resetLogs hidden>Bỏ lọc</button><span id=logTotal></span><div id=views class=tabs><button type=button id=treeTab>Cây API</button><button type=button id=timeTab>Timeline</button><button type=button id=listTab>Danh sách</button></div>
<div class=fi>%(is)s<input id=lq placeholder="Tìm trong trace này…" autocomplete=off title="Lọc nội dung, service, thread, logger hoặc ID trong log đã tải"></div><div class=fc id=lfc></div></div>
<div id=treeMeta hidden><span id=treeInfo></span><button type=button id=otherLogs></button></div>
<button type=button id=localScope hidden></button><div id=timeaxis hidden><span>Service / API <span id=slowKey></span></span><span id=scale class=ruler></span><span>Thời lượng</span></div>
<div id=axisnote hidden>Mốc bắt đầu ước tính từ giờ ghi log · Dấu gạch ngang là chưa có thời lượng</div>
<div class="lr lh"><button id=rowSort>Thời gian</button><span class=step>Bước</span><span>Mức log</span><span>Nội dung</span><span class=ap><u class=rz id=rz title="Kéo để đổi độ rộng cột"></u>Dịch vụ</span><span class=du>Thời lượng</span><span class=traceRef>Trace ID</span></div>
<div class=sc id=ll tabindex=0 aria-label="Danh sách log"></div><div class=pf id=mf><span id=mfn></span><div id=pgr></div></div></section>
<div class=spl id=spl hidden title="Kéo để đổi chiều rộng"></div>
<section class=pane id=dp hidden><div class="pr dh"><h3>Chi tiết bước</h3>
<button type=button class=sm id=original title="Tất cả field của bản ghi từ Graylog">Log gốc</button>
<button type=button class=sm id=around title="Xem các log trước và sau thời điểm này">Log lân cận</button>
<button type=button class=sm id=caller>API cha ↑</button><span style="flex:1"></span><button type=button class=sm id=dpv title="Log trước (↑)">‹</button><span id=dpn></span><button type=button class=sm id=dnx title="Log sau (↓)">›</button><button type=button class=sm id=dx title="Đóng (Esc)">%(ix)s</button></div>
<div class=bdy id=db></div><div class=bottomLinks></div></section>
</div></div><section class=pane id=dash hidden></section>%(ft)s<template id=ic-copy>%(ic)s</template><template id=ic-sort>%(io)s</template><template id=ic-spark>%(ia)s</template>
<dialog id=inspect aria-labelledby=insTitle>
<div class="pr insHead"><h3 id=insTitle>Bản ghi gốc</h3><span style="flex:1"></span>
<button type=button class=sm id=insBack hidden>← Kết quả</button><button type=button class=sm id=insCopy>Sao chép JSON</button>
<button type=button class=sm id=insOpen>Mở Graylog ↗</button><button type=button class=sm id=insClose>← Về trace</button></div>
<div class="pr insBar" id=insBar>
<select id=insScope aria-label="Phạm vi log"><option value=service>Cùng service</option><option value=thread>Cùng thread</option><option value=all>Mọi service</option></select>
<select id=insSpan aria-label="Khoảng thời gian"><option value=5>±5 giây</option><option value=30>±30 giây</option><option value=60>±1 phút</option></select>
<button type=button class=sm id=insPrev>‹ Trước</button><button type=button class=sm id=insNext>Sau ›</button>
</div>
<div class="pr insBar"><input type=text id=insFilter placeholder="Lọc kết quả…" aria-label="Lọc nội dung"><span id=insCount aria-live=polite></span></div>
<div id=insStatus role=status></div><div class=inspectBody><div id=insList></div><div id=insRaw hidden></div></div>
</dialog>
<script>const SC=%(sc)s</script><script>const D=%(data)s</script>""" % {
        'err': err, 'n': E(name), 'b': B, 'nq': urllib.parse.quote(name), 'stt': E(title or 'Tất cả stream'), 'stn': 'Stream (%d)' % len(title.split(', ')) if title else 'Stream', 'stl': E((lambda p: p[0] + (' +%d' % (len(p) - 1) if len(p) > 1 else ''))((title or ('application ' + app if app else 'Tất cả stream')).split(', '))),
        'ily': ico('layers'), 'ical': ico('cal'), 'irf': ico('refresh'), 'po': ''.join('<option%s>%s' % (' selected' if p[0] == name else '', E(p[0])) for p in partners()),
        'to': ''.join('<option value="%s"%s>%s' % (E(v), ' selected' if v == tm else '', E(l)) for v, l in [(t, t) for t in TIMES] + ([] if tm in SECS else [(tm, tml(tm))]) + [('?', 'Tuỳ chọn từ – đến…')]),
        'sc': js({'app':app, 'tm': tm, 'secs': SECS.get(tm, 0), 'sid': sid.split(',') if sid else [], 'streams': (lambda u: sorted(get_streams(name, live=False) or [], key=lambda x: -u.get('s:' + x[1], 0)))(usage(name))}),
        'iu': ico('user'), 'icl': ico('clock'), 'scope': scope_in, 'q': E(q), 'dq': dq, 'nt': len(T), 'nl': len(seen),
        'ft': '<div class=ft id=foot hidden><span id=footnote></span><a id=nar>Đổi thời gian</a></div>', 'ifs': ico('full'),
        'ib': ico('back'), 'is': ico('search'), 'ia': ico('spark'), 'il': ico('link'), 'ix': ico('x'), 'ic': ico('copy'), 'io': ico('sort'),
        'data': js({'q': q, 'code': '' if process else doc_code(q), 'process':process, 'wide':wide, 'dashboard':dashboard, 'stats':stats, 'notes':' '.join(notes), 'T': T, 'L': L, 'u': next((p[1] for p in partners() if p[0] == name), '').rstrip('/')})} + RJS


CHAT = """<style>
body{max-width:900px}
.q{scroll-margin-top:70px;margin:24px 0 10px auto;max-width:80%;width:fit-content;background:var(--action);color:var(--ink);padding:10px 14px;border-radius:14px 14px 4px 14px;white-space:pre-wrap;overflow-wrap:anywhere}
.ans{border:1px solid var(--line);border-radius:4px 14px 14px 14px;padding:6px 18px 12px;background:var(--sf);overflow-wrap:break-word;line-height:1.6}
.ans>p:first-child{border-left:4px solid var(--bl);background:var(--tint);padding:10px 14px;border-radius:6px}
.ans .cost{margin:14px 0 0;padding-top:8px;border-top:1px solid var(--line);font-size:12.5px;color:var(--muted);font-variant-numeric:tabular-nums}
.ans h3{font-size:15px;margin:22px 0 8px}.ans li{margin:4px 0}
.ans code{font:12.5px ui-monospace,Menlo,monospace;color:var(--bl)}.ans h4{font-size:13px;font-weight:600;opacity:.6;margin:22px 0 8px}.ans h4+ul{list-style:none;padding:0;margin:0 0 6px;display:flex;flex-wrap:wrap;gap:8px}.ans h4+ul li{margin:0;border:1px solid var(--bl);border-radius:16px;padding:5px 12px;cursor:pointer;font-size:14px}.ans h4+ul li:hover{background:var(--tint)}
.ans pre{background:var(--hover);padding:12px;border-radius:8px;overflow:auto;max-height:26em;font:12.5px/1.5 ui-monospace,Menlo,monospace}.ans pre code{background:none;padding:0}
.ans table{display:block;width:fit-content;max-width:100%;overflow-x:auto;border-collapse:collapse;margin:10px 0;font-size:14px}
.ans th,.ans td{border-bottom:1px solid var(--line);padding:7px 14px 7px 0;text-align:left;vertical-align:top}.ans th{font-size:12.5px;opacity:.6;font-weight:600;white-space:nowrap}
.wait{padding:14px 18px}.wait>span{animation:pulse 1.4s infinite}@keyframes pulse{50%{opacity:.45}}.wait small{opacity:.6;margin:0 12px}.stop,.retry{padding:3px 12px;font-size:13px}.ans code.tr{cursor:pointer;text-decoration:underline dotted}
#f{position:sticky;bottom:0;display:flex;gap:8px;align-items:flex-end;background:var(--bg);padding:12px 0 16px;margin-top:24px;border-top:1px solid var(--line)}
#f{flex-wrap:wrap}#al{flex-basis:100%;display:flex;flex-wrap:wrap;gap:6px}#al:empty{display:none}#al span{border:1px solid var(--edge);border-radius:14px;padding:3px 6px 3px 12px;font-size:13px}#al b{cursor:pointer;padding:0 6px;opacity:.6}#f.dr textarea{outline:2px dashed var(--bl)}
#f textarea{flex:1;resize:none;max-height:40vh;font-size:16px;line-height:1.5}#mm{position:absolute;bottom:100%;left:0;background:var(--sf);border:1px solid var(--edge);border-radius:10px;padding:6px;box-shadow:0 4px 16px #0005;font-size:14px}#mm[hidden]{display:none}#mm button{display:block;width:100%;text-align:left;border:0;background:none;color:inherit;font:inherit;padding:6px 12px;border-radius:6px;cursor:pointer;white-space:pre}#mm button:hover,#mm button:focus{background:var(--action);color:var(--ink);outline:0}#mm small{display:block;padding:4px 10px;opacity:.7}#f button:disabled{opacity:.45;cursor:default}
</style><title>Graylog AI — @N@ · @TIME@</title>
<div class=nav><h2>Phân tích với AI</h2><button type=button class=btn id=focusLog hidden>Về tab log</button><a class=btn id=fw hidden href="javascript:history.forward()">Tới →</a>
<a class="btn p" href="@FORM@">Tra cứu log</a><a class="btn r" href="@B@">Đối tác</a></div>
@CTX@
<div id=chat>@ITEMS@</div>
<form id=f method=post action="@B@/more"><input type=hidden name=name value="@N@"><input type=hidden name=tid value="@TID@">
<div id=al></div><button type=button id=ab title="Đính kèm hình / file (cũng có thể dán hình hoặc kéo thả file vào ô này). Tối đa 5 file, mỗi file 10 MB. File được gửi nguyên vẹn lên AI, không che dữ liệu.">📎</button><input type=file id=fi multiple hidden>
<textarea name=q rows=2 title="Enter để gửi, Shift+Enter để xuống dòng, /model để đổi mô hình" placeholder="Hỏi thêm về trace này…" autofocus></textarea><button class=p>Gửi ↑</button></form>@SF@
<script>
const S=sessionStorage,fn=()=>+S.fwd||0;addEventListener(`pageshow`,()=>{fw.hidden=!(fn()>0||(window.navigation&&navigation.canGoForward))});addEventListener(`click`,e=>{const a=e.target.closest(`a`);if(!a)return;S.fwd=a.id==`fw`?fn()-1:a.getAttribute(`onclick`)?fn()+1:0},true);addEventListener(`submit`,e=>{if(!e.defaultPrevented)S.fwd=0});
const chat=document.getElementById('chat'),f=document.getElementById('f'),t=f.q,btn=f.querySelector('button.p'),al=document.getElementById('al'),fi=document.getElementById('fi');
// file đính kèm: nút 📎, dán hình (Cmd/Ctrl+V), kéo thả. ponytail: gửi base64 trong form, tối đa 5 file x 10 MB; "Thử lại" không gửi lại file
let A=[];
function add(fs){for(const x of fs){if(A.length>=5){alert('Tối đa 5 file mỗi câu.');break}if(x.size>10485760){alert(x.name+' lớn hơn 10 MB.');continue}A.push(x)}draw()}
function draw(){al.textContent='';A.forEach((x,i)=>{const s=document.createElement('span'),b=document.createElement('b');s.textContent=x.name;b.textContent='×';b.onclick=()=>{A.splice(i,1);draw()};s.append(b);al.append(s)})}
const b64=x=>new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]||'');r.onerror=no;r.readAsDataURL(x)});
document.getElementById('ab').onclick=()=>fi.click();fi.onchange=()=>{add(fi.files);fi.value=''};
t.addEventListener('paste',e=>{const fs=[...e.clipboardData.files];if(fs.length){e.preventDefault();add(fs)}});
f.ondragover=e=>{e.preventDefault();f.classList.add('dr')};f.ondragleave=()=>f.classList.remove('dr');f.ondrop=e=>{e.preventDefault();f.classList.remove('dr');add(e.dataTransfer.files)};
// Chọn lại đúng tab đã yêu cầu phân tích, kể cả khi thứ tự tab thay đổi.
const focusLog=document.getElementById('focusLog'),bridge=window.webkit?.messageHandlers?.focusLog;
if(window.frameElement?.id==='aiFrame'){
  focusLog.hidden=false;
  focusLog.onclick=()=>parent.document.getElementById('navSearch').click();
}else if(bridge){
  bridge.postMessage('available').then(ok=>{focusLog.hidden=!ok});
  focusLog.onclick=async()=>{
    if(await bridge.postMessage('select'))return;
    focusLog.hidden=true;
    alert('Tab log ban đầu đã đóng. Bạn có thể mở lại từ Tra log.');
  };
  document.getElementById('navSearch').onclick=async e=>{
    e.preventDefault();
    if(!await bridge.postMessage('select'))location.assign(document.getElementById('navSearch').href);
  };
}
function mark(){if(document.getElementById('sf'))chat.querySelectorAll('.ans code').forEach(c=>{if(/^(?:[0-9a-f]{32}|[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12})$/i.test(c.textContent.trim())){c.className='tr';c.title='Mở log của trace này'}})}
document.querySelectorAll('.conversations .h').forEach(a=>a.classList.toggle('current',a.pathname===location.pathname));
function busy(){mark();const w=!!chat.querySelector('.wait');btn.disabled=w;t.placeholder=w?'AI đang trả lời…':'Hỏi thêm về trace này…'}
function last(){const q=chat.querySelectorAll('.q');q.length&&q[q.length-1].scrollIntoView({block:'start'})}
async function poll(){
  try{const d=new DOMParser().parseFromString(await(await fetch(location.href)).text(),'text/html').getElementById('chat');
    if(d.innerHTML!=chat.innerHTML){const more=d.children.length!=chat.children.length;chat.innerHTML=d.innerHTML;if(more)last()}}catch(e){}
  busy();if(chat.querySelector('.wait'))setTimeout(poll,3000);else note()}
// Bản chạy trong trình duyệt (Windows): AI trả lời xong mà đang không nhìn cửa sổ này thì báo bằng thông báo của trình duyệt. Bản Mac do Graylog.app tự báo (gl-app.swift).
// ponytail: chỉ báo khi trang chat còn mở và trình duyệt không hãm timer của tab ẩn.
function note(){if(document.hasFocus())return;const a=chat.querySelectorAll('.ans'),s=(a.length?a[a.length-1].textContent:'').trim().slice(0,140)||'Mở app để xem.';
  if(window.Notification&&Notification.permission=='granted')new Notification('Graylog: AI đã trả lời xong',{body:s})}
f.onsubmit=async e=>{e.preventDefault();if(btn.disabled||!(t.value.trim()||A.length))return;if(window.Notification&&Notification.permission=='default')Notification.requestPermission();
  const b=new URLSearchParams({name:f.elements.name.value,tid:f.elements.tid.value,q:t.value.trim()||'Xem file đính kèm và cho nhận xét.'}),fs=A;btn.disabled=true;
  try{for(const x of fs){b.append('fn',x.name);b.append('fd',await b64(x))}}catch(_){btn.disabled=false;return alert('Không đọc được file đính kèm.')}
  A=[];draw();t.value='';t.style.height='auto';
  const r=await fetch(f.action,{method:'POST',body:b});if(!r.ok)alert('Không gửi được câu hỏi.');poll()};
chat.onclick=e=>{const li=e.target.closest('h4+ul li'),c=e.target.closest('code.tr');
  if(e.target.closest('.stop')){e.target.disabled=true;fetch('@B@/stop',{method:'POST',body:new URLSearchParams({name:f.elements.name.value,tid:f.elements.tid.value})});return}
  if(e.target.closest('.retry')){const qs=chat.querySelectorAll('.q');t.value=qs[qs.length-1].textContent;f.requestSubmit();return}
  if(c){const sf=document.getElementById('sf');sf.elements.q.value=c.textContent.trim();sf.querySelector('button').value='process';sf.requestSubmit(sf.querySelector('button'));return}
  if(li){t.value=li.textContent.trim();t.oninput();t.focus()}};
// gõ /model (hoặc chỉ /) trong ô chat -> danh sách model, lấy từ ô Model của Cài đặt AI; chọn là lưu, áp dụng từ câu kế tiếp
// ponytail: chỉ có lệnh /model; chọn bằng chuột, hoặc Enter rồi Tab + Enter
const mm=document.createElement('div');mm.id='mm';mm.hidden=true;f.append(mm);
function mdl(){const c=document.getElementById('cff'),v=t.value.trim().toLowerCase(),on=v[0]=='/'&&'/model'.startsWith(v);mm.hidden=!on;if(!on)return;
  mm.innerHTML=document.querySelector('input[name=cfp]:checked').value!='claude'?'<small>Chỉ đổi được model khi nhà cung cấp AI là Claude (Cài đặt: Cmd+, trong app, hoặc nút ⚙ góc trên phải).</small>'
    :'<small>Model AI, áp dụng từ câu kế tiếp</small>'+[...c.options].map(o=>`<button type=button data-m="${o.value}">${o.value==c.value?'✓ ':'   '}${o.text}</button>`).join('')}
t.addEventListener('input',mdl);
mm.onclick=async e=>{const b=e.target.closest('button');if(!b)return;const c=document.getElementById('cff');
  const r=await fetch('@B@/model',{method:'POST',body:new URLSearchParams({m:b.dataset.m})}).catch(()=>0);if(!r||!r.ok){mm.innerHTML='<small>Không lưu được.</small>';return}
  c.value=c.dataset.v=b.dataset.m;t.value='';t.focus();mm.innerHTML='<small>Đã đổi sang '+c.selectedOptions[0].text.split(' — ')[0]+'.</small>';setTimeout(()=>{if(!t.value)mm.hidden=true},1500)};
t.onkeydown=e=>{if(e.key=='Escape')mm.hidden=true;if(e.key=='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!mm.hidden){const b=mm.querySelector('button');if(b)b.focus();return}f.requestSubmit()}};
t.oninput=()=>{t.style.height='auto';t.style.height=t.scrollHeight+2+'px'};
last();busy();if(chat.querySelector('.wait'))setTimeout(poll,3000);
</script>"""


def money(usd):
    return ('%.3f' if usd >= .01 else '%.4f') % usd + ' USD'


def cost_line(c, total=None):
    """Dòng nhỏ dưới câu trả lời: model, thời gian, token, chi phí ước tính. total: cả hội thoại, chỉ có khi hỏi từ hai câu."""
    vn = lambda n: '{:,}'.format(n).replace(',', '.')
    models = [re.sub(r'^claude-([a-z]+)-(\d+)(?:-(\d{1,2})(?!\d))?.*', lambda m: m[1].title() + ' ' + m[2] + ('.' + m[3] if m[3] else ''), m) for m in c['models']]
    parts = [' + '.join(models), '%d giây' % round(c['ms'] / 1000), vn(c['in'] + c['write'] + c['read'] + c['out']) + ' token']
    if c['usd'] is not None: parts.append('≈ ' + money(c['usd']).replace('.', ','))
    if total: parts.append('cả hội thoại ≈ ' + money(total).replace('.', ','))
    tip = ('Token vào %s · ghi cache %s · đọc cache %s · ra %s. Ước tính theo giá API niêm yết; đăng nhập bằng gói thuê bao thì tính vào hạn mức của gói.'
           % tuple(vn(c[k]) for k in ('in', 'write', 'read', 'out')))
    return '<p class=cost title="%s">%s</p>' % (E(tip), E(' · '.join(parts)))


def chat_page(name, tid):
    d = os.path.join(CONF, 'ask')
    try: files = open(os.path.join(d, tid + '.thread')).read().split()
    except FileNotFoundError: return None
    items, label, spent = [], '', []
    for f in files:
        meta = open(os.path.join(d, f[:-5] + '.meta'), encoding='utf-8').read().split('\n')
        label = meta[2]
        mp, n = os.path.join(d, f[:-5] + '.meta'), 0
        age = time.time() - os.path.getmtime(mp)
        if not os.path.exists(os.path.join(d, f)) and age > 900:
            # AI tự dừng sau 8 phút; quá 15 phút vẫn chưa có file = tiến trình đã chết (máy tắt/ngủ) -> ghi thành câu hỏng để còn thử lại
            open(os.path.join(d, f), 'w', encoding='utf-8').write('<!--fail--><p>⚠️ Câu này bị ngắt giữa chừng (máy tắt hoặc ngủ lúc AI đang trả lời).</p>')
        try:
            ans = open(os.path.join(d, f), encoding='utf-8').read()   # đã qua safehtml của gl
            if ans.startswith('<!--fail-->') and f == files[-1]: ans += '<p><button type=button class=retry>↻ Thử lại câu này</button></p>'
            try:   # câu cũ, hoặc nhà cung cấp không báo token: không có file này
                c = json.load(open(os.path.join(d, f[:-5] + '.cost')))
                if c['usd'] is not None: spent.append(c['usd'])
                ans += cost_line(c, sum(spent) if len(spent) > 1 else None)
            except (OSError, ValueError): pass
            ans = '<div class=ans>%s</div>' % ans
        except FileNotFoundError:
            try: n = open(os.path.join(d, f + '.log'), encoding='utf-8', errors='replace').read().count('"type":"tool_use"')
            except OSError: pass
            ans = '<div class="ans wait"><span>%s</span><small>đã chờ %d:%02d · tự dừng sau 8:00</small><button type=button class=stop>⏹ Dừng</button></div>' % (
                '🔎 Đã chạy %d truy vấn log — đang đọc và phân tích…' % n if n else '🤖 Đang khởi động AI, chưa truy vấn log…', age // 60, age % 60)
        items.append('<div class=q>%s</div>%s' % (E(meta[4]), ans))
    out = CSS + navigation(name, 'chat') + '<aside class=conversations><a class="p btn" href="@FORM@&amp;view=ai">+ Hội thoại mới</a><h3>Gần đây</h3>' + ''.join(history(name)) + '</aside><main class=conversation>' + CHAT + '</main>'
    try:   # phạm vi của cuộc hỏi (stream, thời gian) -> bấm vào trace id trong câu trả lời là mở đúng log làm bằng chứng
        sc = json.load(open(os.path.join(d, tid + '.scope')))
        sf = '<form id=sf hidden method=post action="%s/ask">%s<input name=q><button name=act value=search></button></form>' % (
            B, ''.join('<input name=%s value="%s">' % (k, E(v)) for k, v in [('name', name)] + sorted(sc.items())))
    except (OSError, ValueError): sf = ''
    out = out.replace('@SF@', sf)
    for k, v in [('@TIME@', tid[9:11]+':'+tid[11:13]+':'+tid[13:15]), ('@ITEMS@', ''.join(items)), ('@FORM@', '%s/ask?name=%s' % (B, urllib.parse.quote(name))), ('@B@', B),
                 ('@N@', E(name)), ('@CTX@', ctx(name, label)), ('@TID@', tid)]:
        out = out.replace(k, v)
    return out


# Log app gửi kèm cho AI không đi qua công cụ Graylog (nơi đã che sẵn) nên phải tự che, cùng cách ký hiệu.
# Không để dấu lặp không giới hạn ở đầu mẫu: log có chuỗi liền trăm nghìn ký tự sẽ làm máy đứng.
MASKS = [(re.compile(p, re.I), r) for p, r in (
    (r'((?:password|passwd|secret|token|api[-_]?key|authorization|cookie)[\\"\']*\s*[:=]\s*\[?[\\"\']*)(?!null\b|true\b|false\b|\[REDACTED)(?:(?:bearer|basic) )?[^\s\\"\',;\]}]{4,}', r'\1[REDACTED]'),
    (r'\b(bearer|basic) [\w.~+/=-]{8,}', r'\1 [REDACTED]'),
    (r'(?<![\w.%+-])[\w.%+-]{1,64}@(?:[a-z0-9-]{1,63}\.){1,5}[a-z]{2,24}\b', '[EMAIL]'),
    (r'(?<![\w.-])0\d{11}(?![\w.-])', '[VN_ID]'),
    (r'(?<![\w.-])(?:\+?84[ .-]?|0)[35789]\d(?:[ .-]?\d){7}(?![\w-])', '[PHONE]'))]


def masked(text):
    for p, r in MASKS: text = p.sub(r, text)
    return text


def trace_logs(name, sid, app, tm, q):
    # câu hỏi có trace id -> lấy sẵn mọi log của trace (kể cả log lẻ) đưa cho AI, không phụ thuộc AI tự tìm đủ
    ids = list(dict.fromkeys(re.findall(r'(?<![\w-])(?:%s|[0-9a-f]{32})(?![\w-])' % UUID, q, re.I)))[:3]
    if not ids: return ''
    code, out = gl('_search', name, sid, app, rng(tm), ' OR '.join('"%s"' % i for i in ids))
    try: msgs = json.loads(out)['messages'] if not code else []
    except (ValueError, KeyError): return ''
    logs = sorted(set((str(m['message'].get('timestamp', '')), str(m['message'].get('message', ''))) for m in msgs))
    if not logs: return ''
    def brief(s):   # một log HTML vài trăm nghìn ký tự vừa tốn token vừa đẩy các log khác ra ngoài
        s = masked(s)
        return s if len(s) <= 4000 else s[:3000] + ' …[bỏ %d ký tự ở giữa, cần thì đọc bằng get_message]… ' % (len(s) - 4000) + s[-1000:]
    # ponytail: cắt ở 300k ký tự; trace dài hơn thì AI tự truy vấn phần còn lại
    return ('%d log của trace %s (timestamp là giờ UTC, khi trả lời đổi sang giờ Việt Nam +7):\n\n' % (len(logs), ', '.join(ids))
            + '\n\n'.join('[%s] %s' % (t, brief(s)) for t, s in logs))[:300000]


def ctx(name, label):
    # dòng ngữ cảnh: đối tác · stream/application · khoảng thời gian (phần cuối của label luôn là thời gian)
    parts = label.split(' \u00b7 ')
    icons = ['\U0001F4C2'] * (len(parts) - 1) + ['\U0001F552']
    return '<div class=ctx><span>%s</span>%s</div>' % (E(name), ''.join('<span>%s %s</span>' % (i, E(x)) for i, x in zip(icons, parts)))


def get_streams(name, live=True):
    # live=False: trả ngay danh sách đã lưu (mạng tới Graylog có lúc chậm 10-30s), rồi làm mới ngầm cho lần sau
    f = os.path.join(CONF, 'streams-%s.json' % name)
    if not live:
        try: r = json.load(open(f))
        except (OSError, ValueError): r = None
        if r:
            threading.Thread(target=get_streams, args=(name,), daemon=True).start()
            return r
    code, out = gl('_streams', name)
    if code: return None
    r = [l.rsplit(SEP, 1) for l in out.split('\n') if SEP in l]
    save(f, r)
    return r


AIS = (('claude', 'Claude', 'qua Claude Code'), ('codex', 'OpenAI', 'qua Codex CLI'), ('gemini', 'Gemini', 'qua Gemini CLI'), ('custom', 'Tuỳ chỉnh', 'lệnh riêng của bạn'))


# số phiên bản ở giữa chân trang (cuối nội dung, không trôi theo khi cuộn); trang ngắn thì body cao tối thiểu bằng cửa sổ (100px = margin 40+40 + padding 20)
# Cmd+F: Graylog.app (WKWebView) không có sẵn ô tìm trong trang nên tự làm; trình duyệt thật (Windows) giữ nguyên Ctrl+F của nó.
# Đang mở Chi tiết log thì chỉ tìm trong đó, không thì tìm cả trang. Enter / Shift+Enter: kết quả sau / trước, Esc: đóng.
# ponytail: chỉ tìm chữ đang hiện (khối JSON đang thu gọn thì bỏ qua), tối đa 5000 chỗ khớp
FIND = """<style>#serr{margin:0}#gf{position:fixed;top:10px;right:16px;z-index:99;display:flex;gap:2px;align-items:center;background:var(--sf);border:1px solid var(--edge);border-radius:8px;padding:5px 6px;box-shadow:0 6px 20px #0008;font-size:13px}
#gf[hidden]{display:none}#gf div{display:flex;align-items:center;border:1px solid var(--edge);border-radius:6px;padding:0 3px;background:var(--hover)}#gf div:focus-within{border-color:var(--accent)}
#gf input{width:200px;margin:0;border:0;background:none;outline:0;padding:5px 6px;font-size:13px;box-shadow:none}#gf span{min-width:112px;padding:0 8px;white-space:nowrap;font-variant-numeric:tabular-nums}#gf span.no{color:var(--rd)}
#gf button{border:0;background:none;color:inherit;font:13px ui-monospace,Menlo,monospace;padding:3px 6px;border-radius:5px;cursor:pointer;opacity:.75;min-width:0;margin:0}#gf button:hover{background:#8883;opacity:1}#gf button.on{background:var(--tint);opacity:1;box-shadow:inset 0 0 0 1px var(--accent)}
::highlight(gf){background:#f5b30166}::highlight(gfc){background:#ff8a00;color:#000}</style>
<div id=gf hidden><div><input placeholder="Tìm" autocomplete=off spellcheck=false><button type=button title="Phân biệt hoa thường">Aa</button><button type=button title="Khớp nguyên từ"><u>ab</u></button><button type=button title="Biểu thức chính quy (regex)">.*</button></div><span></span><button type=button title="Kết quả trước (Shift+Enter)">↑</button><button type=button title="Kết quả sau (Enter)">↓</button><button type=button title="Đóng (Esc)">✕</button></div>
<script>if(!/Safari|Firefox/.test(navigator.userAgent)&&window.Highlight){const gf=document.getElementById('gf'),inp=gf.querySelector('input'),lab=gf.querySelector('span'),bs=gf.querySelectorAll('button');let rs=[],i=0;
const root=()=>{const d=document.getElementById('dp');return d&&!d.hidden?d:document.body};
const show=()=>{CSS.highlights.set('gfc',new Highlight(...(rs[i]?[rs[i]]:[])));lab.textContent=inp.value?(rs.length?i+1+' / '+rs.length:'Không có kết quả'):'';lab.className=inp.value&&!rs.length?'no':'';if(rs[i])rs[i].startContainer.parentElement.scrollIntoView({block:'center'})};
const scan=()=>{rs=[];let re=null,q=inp.value,n;if(q)try{q=bs[2].classList.contains('on')?q:q.replace(/[.*+?^${}()|[\\]\\\\]/g,'\\\\$&');re=new RegExp(bs[1].classList.contains('on')?'\\\\b(?:'+q+')\\\\b':q,bs[0].classList.contains('on')?'g':'gi')}catch(e){}
  const w=document.createTreeWalker(root(),4);
  while(re&&(n=w.nextNode())&&rs.length<5000){const p=n.parentElement;if(gf.contains(p)||/SCRIPT|STYLE|TEMPLATE/.test(p.tagName)||!p.getClientRects().length)continue;
    for(const m of n.data.matchAll(re)){if(!m[0])continue;const r=new Range();r.setStart(n,m.index);r.setEnd(n,m.index+m[0].length);rs.push(r)}}
  CSS.highlights.set('gf',new Highlight(...rs))};
const go=d=>{const k=i;scan();i=rs.length?(k+d+rs.length)%rs.length:0;show()},end=()=>{gf.hidden=true;CSS.highlights.delete('gf');CSS.highlights.delete('gfc')};
inp.oninput=()=>{scan();i=0;show()};for(const k of[0,1,2])bs[k].onclick=()=>{bs[k].classList.toggle('on');inp.oninput();inp.focus()};bs[3].onclick=()=>go(-1);bs[4].onclick=()=>go(1);bs[5].onclick=end;
inp.onkeydown=e=>{e.stopPropagation();if(e.key=='Enter'){e.preventDefault();go(e.shiftKey?-1:1)}if(e.key=='Escape')end()};
// Graylog.app gọi glFind() từ menu Edit > Find… (Cmd+F): phím tắt của menu luôn tới nơi, còn keydown trong trang thì không chắc
window.glFind=()=>{if(document.body.classList.contains('inAI'))return document.getElementById('aiFrame').contentWindow.glFind?.();if(document.getElementById('inspect')?.open){document.getElementById('insFilter').focus();return}gf.hidden=false;
  inp.focus();inp.select();go(0);
  const r=root(),c=r.getBoundingClientRect(),h=r.firstElementChild;gf.style.top=(r==document.body?10:(h?h.getBoundingClientRect().bottom:c.top)+6)+'px';gf.style.right=(r==document.body?16:innerWidth-c.right+18)+'px';   // đang mở Chi tiết log -> ô tìm nằm ngay góc trên phải khung đó
};addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&!e.shiftKey&&!e.altKey&&(e.code=='KeyF'||e.key.toLowerCase()=='f')){e.preventDefault();glFind()}},true)}</script>"""

VFT = '<style>body{padding-bottom:20px;position:relative;min-height:calc(100vh - 100px)}</style><small id=vft style="position:absolute;left:0;right:0;bottom:3px;text-align:center;font-size:11px;opacity:.45;pointer-events:none;z-index:1">Graylog v%s</small>' % VERSION


def gear():   # nút bánh răng góc trên phải ở mọi màn hình: chọn nhà cung cấp AI (lưu ở ai.json, gl.py đọc khi hỏi)
    try: d = json.load(open(os.path.join(CONF, 'ai.json'), encoding='utf-8'))
    except (OSError, ValueError): d = {}
    cur = d.get('p') if d.get('p') in [a[0] for a in AIS] else 'claude'
    # Giao diện Sáng / Tối / theo hệ thống: lưu ở file theme; Graylog.app đọc file này để đổi cả thanh tiêu đề (gl-app.swift).
    # ponytail: bản chạy trong trình duyệt chỉ đổi color-scheme, vài màu chữ theo @media của hệ thống không đổi theo.
    try: th = open(os.path.join(CONF, 'theme')).read().strip()
    except OSError: th = ''
    if th not in ('light', 'dark'): th = ''
    return """<style>#cfg{position:fixed;top:10px;right:14px;z-index:30;width:36px;height:36px;padding:0;border:1px solid var(--edge);border-radius:50%%;background:var(--sf);color:var(--text);font-size:18px;line-height:1;cursor:pointer;opacity:.75}#cfg:hover{opacity:1}
#cfd{border:1px solid var(--edge);border-radius:12px;padding:20px 22px;width:min(480px,90vw);box-sizing:border-box;font:15px/1.5 -apple-system,sans-serif;color:var(--text);background:var(--sf)}#cfd::backdrop{background:#0008}
#cfd h3{margin:0 0 2px;font-size:18px}#cfd small{opacity:.65}#cfd label{display:flex;gap:10px;align-items:baseline;font-weight:400;margin:10px 0;cursor:pointer}#cfd label input{width:auto;margin:0}#cfd label[hidden]{display:none}#cfd label b{min-width:76px}
#cfc{width:100%%;box-sizing:border-box;font:13px ui-monospace,monospace;padding:8px 10px;border:1px solid var(--edge);border-radius:8px;background:none;color:inherit}
#cfh{white-space:pre-wrap;font:12px/1.6 ui-monospace,monospace;border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:12px 0 0;overflow:auto;user-select:text;-webkit-user-select:text}#cfh:empty{display:none}#cfd i{font-style:normal;font-size:12px;margin-left:auto}#cfd i.y{color:var(--gn)}#cfd i.n{color:var(--am)}
#cfo{white-space:pre-wrap;font-size:13px;max-height:9em;overflow:auto;margin:12px 0 0}#cfo:empty{display:none}#cfd .cfb{display:flex;gap:10px;margin-top:16px}#cfd .cfb button{font:inherit;padding:7px 14px;border-radius:8px;cursor:pointer}#cft{display:flex;gap:14px;align-items:baseline;margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}#cfd #cft label{margin:0;gap:6px}</style>
<button id=cfg type=button title="Cài đặt AI: chọn nhà cung cấp" aria-label="Cài đặt AI">⚙</button><script>/* Graylog.app: mở cài đặt bằng menu Graylog > Settings… (Cmd+,) nên ẩn nút; bản trình duyệt (Windows) vẫn hiện */if(!/Safari|Firefox/.test(navigator.userAgent))document.getElementById("cfg").hidden=true</script>
<dialog id=cfd><h3><button type=button onclick="document.getElementById('cfx').click()" aria-label="Quay lại">←</button> Cài đặt</h3><div class=preferences><section><h4>Công cụ AI</h4><small>Phần "Phân tích với AI" sẽ hỏi nhà cung cấp chọn ở đây, qua công cụ dòng lệnh của họ trên máy này. App không giữ API key nào.</small>
%s<input id=cfc value="%s" placeholder="vd: ollama run llama3" spellcheck=false hidden>
<label id=cffl><b>Mô hình</b><select id=cff style="font:inherit">%s</select></label>
<div id=cfh></div><p id=cfo></p></section><section><h4>Giao diện</h4><div id=cft>%s</div><h4>Kết nối</h4><span id=cfPartner></span><button type=button onclick="document.querySelector('.brand').click()">Quản lý →</button></section></div><div class=cfb><button class=p id=cfs type=button>Lưu và kiểm tra</button><button id=cfx type=button>Đóng</button><small style="margin:auto 0 auto auto">Graylog %s</small></div></dialog>
<script>(()=>{const $=i=>document.getElementById(i),d=$('cfd'),TH=v=>document.documentElement.style.colorScheme=v||'light dark',o=$('cfo'),c=$('cfc'),v=()=>d.querySelector('input[name=cfp]:checked').value,s=()=>{c.hidden=v()!='custom';$('cffl').hidden=v()!='claude';$('cfh').textContent=(S[v()]||[])[0]?'':(S[v()]||[])[1]||''};let S={};
const st=async()=>{try{S=await(await fetch('%s/aistat',{method:'POST'})).json()}catch(_){}for(const k in S){const i=$('cfi-'+k);if(S[k][0]!=null){i.textContent=S[k][0]?'đã cài':'chưa cài';i.className=S[k][0]?'y':'n'}}s()};
const R=()=>[...d.querySelectorAll('input[name=cfp]')];$('cfg').onclick=()=>{R().forEach(r=>r.checked=r.defaultChecked);c.value=c.defaultValue;$('cff').value=$('cff').dataset.v||$('cff').querySelector('[selected]').value;o.textContent='';$('cfPartner').textContent=$('sp')?.value||document.querySelector('.host')?.textContent.replace(' ▾','')||'';s();d.showModal();st()};$('cfx').onclick=()=>d.close();d.onchange=s;s();TH('%s');d.querySelectorAll('input[name=cfth]').forEach(r=>r.onchange=()=>{TH(r.value);fetch('%s/theme',{method:'POST',body:new URLSearchParams({t:r.value})})});
$('cfs').onclick=async()=>{$('cfs').disabled=true;o.textContent='Đang lưu và hỏi thử một câu, chờ chút…';
try{o.textContent=await(await fetch('%s/ai',{method:'POST',body:new URLSearchParams({p:v(),cmd:c.value,model:$('cff').value})})).text();R().forEach(r=>r.defaultChecked=r.checked);$('cff').dataset.v=$('cff').value;c.defaultValue=c.value}catch(_){o.textContent='Không lưu được.'}$('cfs').disabled=false;st()}})()</script>""" % (
        ''.join('<label><input type=radio name=cfp value=%s%s><span class=cliIcon>›_</span><b>%s</b><small>%s</small><i id=cfi-%s></i></label>' % (k, ' checked' if k == cur else '', n, h, k) for k, n, h in AIS),
        E(str(d.get('cmd', ''))), ''.join('<option value=%s%s>%s</option>' % (k, ' selected' if k == (d.get('model') if d.get('model') in ('haiku', 'opus', 'fable', 'default') else 'sonnet') else '', n) for k, n in (
            ('sonnet', 'Sonnet — nhanh, tốn ít token'), ('haiku', 'Haiku — tốn ít token nhất, phân tích nông hơn'), ('opus', 'Opus — kỹ hơn, chậm và tốn hơn Sonnet'), ('fable', 'Fable — mạnh nhất, chậm và tốn nhất'), ('default', 'Mặc định của Claude Code — theo cài đặt Claude Code trên máy'))), ''.join('<label><input type=radio name=cfth value="%s"%s>%s</label>' % (k, ' checked' if k == th else '', n) for k, n in (('light', 'Sáng'), ('dark', 'Tối'), ('', 'Hệ thống'))),
        'v' + VERSION, B, th, B, B)


UPD = {}   # có bản phát hành mới trên GitHub: {'t': tag, 'm': dòng đầu ghi chú phát hành}


def ver(s): return tuple(int(x) for x in re.findall(r'\d+', s))


assert ver('v1.10.0') > ver('1.9.3')


def check_update():   # bản phát hành (release) mới nhất trên GitHub có số lớn hơn VERSION = có bản mới. Lỗi mạng / chưa có release thì im lặng.
    while True:
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(
                'https://api.github.com/repos/1551010058/graylog-app/releases/latest', headers={'User-Agent': 'graylog-app'}), timeout=8))
            if re.fullmatch(r'v?\d+(\.\d+){0,3}', r['tag_name']) and ver(r['tag_name']) > ver(VERSION):
                UPD.update(t=r['tag_name'], m=(r.get('body') or r.get('name') or '').strip().split('\n')[0][:90])
        except Exception: pass
        time.sleep(6 * 3600)   # app mở nhiều ngày vẫn thấy bản mới


def upd():
    return """<style>#upd{position:fixed;right:16px;bottom:16px;z-index:40;display:flex;gap:14px;align-items:center;max-width:min(440px,90vw);padding:12px 14px 12px 16px;border:1px solid var(--edge);border-radius:14px;background:var(--sf);color:var(--text);box-shadow:0 8px 24px #0005;font:14px/1.4 -apple-system,sans-serif}
#upd b{display:block}#upd small{opacity:.65;white-space:pre-wrap;user-select:text;-webkit-user-select:text}#upd button{font:inherit;font-weight:600;padding:7px 14px;border-radius:18px;cursor:pointer;white-space:nowrap}#upd .x{border:0;background:none;color:inherit;opacity:.5;padding:0 2px;font-weight:400}#upn{position:fixed;top:9px;right:13px;z-index:31;width:11px;height:11px;border-radius:50%%;background:var(--rd);border:2px solid var(--sf);pointer-events:none}</style>
<i id=upn title="Có bản mới"></i><div id=upd hidden><div><b>Có bản mới</b><small id=upm>%s</small></div><button class=p id=upb type=button>Cập nhật</button><button class=x id=upx type=button title="Để sau">×</button></div>
<script>(()=>{const $=i=>document.getElementById(i),u=$('upd');u.hidden=!!sessionStorage.upx;$('upx').onclick=()=>{sessionStorage.upx=1;u.hidden=true};$('cfg').addEventListener('click',()=>{u.hidden=false});
let fc='';$('upb').onclick=async()=>{$('upb').disabled=true;$('upm').textContent='Đang tải bản mới, chờ chút…';let r='';try{r=await(await fetch('%s/update',{method:'POST',body:new URLSearchParams({force:fc})})).text()}catch(_){}
if(r.trim()=='BUSY'){fc=1;$('upm').textContent='Đang có câu AI trả lời dở. Cập nhật sẽ dừng câu đó.';$('upb').textContent='Vẫn cập nhật';$('upb').disabled=false;return}
if(r.trim()=='OK'){$('upm').textContent='Xong. App đang mở lại; nếu cửa sổ này còn thì đóng nó đi.';$('upb').hidden=true}else{$('upm').textContent=r||'Chưa cập nhật được.';$('upb').disabled=false}}})()</script>""" % (E(UPD['t'] + (' · ' + UPD['m'] if UPD['m'] else '')), B)


PAGES = {}   # body của form tìm -> trang kết quả đã trả

def original_record(name, ref):
    code, out = gl('_msg', name, *ref.split('/'))
    if code: return None
    try:
        fields = json.loads(out)['message']['fields']
        return fields if isinstance(fields, dict) else None
    except (ValueError, KeyError, TypeError):
        return None


# Các chỗ log có ghi thời lượng ngoài khuôn API: "duration=7592ms", "part=PDF … render=5150ms".
TIMING = re.compile(r'([A-Za-z][\w.]*)=(\d+(?:\.\d+)?) ?ms\b')
LINKED_ID = re.compile(r'(?i)(?:guid|request_?id|trace_?id|correlation_?id)\W{1,24}?(%s|[0-9a-f]{32})\b' % UUID)
CODE = r'(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+'   # mã chứng từ: QT-DEMO-2612-00005


def business_codes(api, service):
    """Mã chứng từ trong đường dẫn, tham số và request body của một API (không lấy UUID vì có thể là mã thiết bị)."""
    parts = re.split(r'[/?&=]', re.sub(r'^\S+ (?:https?://[^/]*)?', '', api.get('URL', '')))
    parts += re.findall(r'"\w*(?:id|code|no|number)"\s*:\s*"(%s)"' % CODE, api.get('Request Body', ''), re.I)
    return [p for p in dict.fromkeys(parts) if len(p) >= 8 and p != service and re.fullmatch(CODE, p) and not re.fullmatch(UUID, p, re.I)]


def timings(m, api):
    """[(nhãn, ms)] đọc được từ một log, và phần chữ của log đó."""
    if api:
        return [(api.get('Description') or re.sub(r'^(\S+ )\w+://[^/]+', r'\1', api['URL']).split('?')[0], elapsed_ms(api))], ''
    msg = str(m.get('message', '')); obj = as_object(msg)
    payload = as_object(obj.get('payload')); extra = as_object(payload.get('extra'))
    text = str(payload.get('message') or obj.get('message') or ('' if obj else msg))
    out = []
    if isinstance(obj.get('executeDuration'), (int, float)):
        out.append(('Gateway → %s %s' % (obj.get('method', ''), re.sub(r'^\w+://[^/]+', '', str(obj.get('fullURL', ''))).split('?')[0]), obj['executeDuration']))
    if str(extra.get('execution_time', '')).isdigit():
        out.append((str(extra.get('interceptor_report_name') or 'Hàm').rsplit('.', 1)[-1], int(extra['execution_time'])))
    head = ' '.join(re.findall(r'^\s*(\[[^\]]{1,40}\])', text) + re.findall(r'\b(?:part|engine)=([^\s\[]+)', text)[:1])
    return out + [((head + ' ' + k).strip(), float(v)) for k, v in TIMING.findall(text)], text


def call_fields(text):
    """Log dạng "… url=https://… duration=7592ms request={…} response={…}" thành các trường như log API."""
    url, req = re.search(r'\burl=(https?://\S+)', text), re.search(r'\brequest=(?=[{\[])', text)
    if not url or not req: return None
    body, _, answer = text[req.end():].partition(' response=')
    took = re.search(r'\bduration=(\d+) ?ms', text)
    return {'URL': 'API ' + url[1], 'Request Body': body.strip(), 'Response': answer.strip(), 'Duration': took[1] + ' ms' if took else '',
            'Status': 'ERROR' if re.search(r'\bERROR\b|"error":true', text) else 'SUCCESS'}


def slow_points(name, key, start, end, skip=()):
    """Lần theo một request chậm: log cùng ID -> log cùng mã chứng từ -> log cùng guid mà các log đó nhắc tới,
    chỉ quanh thời gian của API đang xét. Gom mọi thời lượng ghi trong log để biết đoạn nào tốn nhất.
    skip: log của API cha và các API khác trong cùng request, không thuộc API đang xét."""
    at = lambda ms: datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    window = at(start - 3000) + '~' + at(end + 5000)   # đồng hồ các máy lệch nhau, log lại ghi trễ
    known, asked, docs, partial = {key}, set(), {}, False
    queries = [(trace_query([key]), 'cùng Trace ID')]
    for _ in range(3):
        if not queries: break
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda q: page_data(gl('_search', name, '', '', window, q[0])), queries))
        new = []
        for (_, how), d in zip(queries, results):
            if d is None:
                partial = True
                continue
            partial = partial or (d.get('total_results') or 0) > len(d['messages'])
            for row in d['messages']:
                m = row['message']; ref = message_ref(row); api = api_fields(m); keys = trace_keys(m, api)
                # Trùng mã chứng từ nhưng mang ID khác là của request khác.
                if not ref or ref in docs or ref in skip or keys and not known.intersection(keys): continue
                try: wrote = datetime.datetime.fromisoformat(str(m['timestamp']).replace('Z', '+00:00')).timestamp() * 1000
                except (KeyError, ValueError): continue
                # Việc bắt đầu trước API này là của bước khác. Cho lệch vì đồng hồ khác máy và log ghi dồn trễ tới hơn 1 giây.
                if not start - 600 <= wrote - (elapsed_ms(api) or 0) or wrote > end + 1500: continue
                docs[ref] = (row, api, how); new.append((m, api))
        found = []
        for m, api in new:
            if api: found += [(c, 'cùng mã ' + c) for c in business_codes(api, str(m.get('application', '')))[:3]]
            for i in LINKED_ID.findall(str(m.get('message', ''))):
                if i not in known: found.append((i, 'cùng guid ' + i[:8] + '…'))
                known.add(i)
        queries = [('"%s"' % v, how) for v, how in dict(found).items() if v not in asked][:6]
        asked.update(q.strip('"') for q, _ in queries)
    if not docs: return {'error': 'Không tải được log của request này.'}
    total, points, errors, seen = end - start, [], [], set()
    for row, api, how in docs.values():
        m = row['message']; base = row_summary(row); spans, text = timings(m, api)
        if text: base['title'] = text[:500]
        for label, ms in spans:
            if ms is None or not total * .02 <= ms <= total * 1.05 or (base['sv'], label, ms) in seen: continue
            seen.add((base['sv'], label, ms))
            points.append(dict(base, title=label, ms=ms, how=how))
        level = str(m.get('level', ''))
        bad = level.isdigit() and int(level) <= 4 or (api or {}).get('Status', 'SUCCESS') != 'SUCCESS' or re.search(r'\bERROR\b|Exception', text)
        if bad and (base['sv'], base['title']) not in seen:
            seen.add((base['sv'], base['title']))
            errors.append(dict(base, title=base['title'][:200], how=how))
    points.sort(key=lambda p: -p['ms'])
    # Các đoạn lồng nhau (cha gồm con): đoạn nhỏ nhất còn chiếm từ nửa thời gian trở lên là chỗ sâu nhất biết được.
    deep = [p for p in points if p['ms'] >= total * .5]
    if deep: deep[-1]['hot'] = True
    points, errors = points[:40], errors[:10]
    logs = {}
    for ref in {p['lk'] for p in points + errors}:
        row, api, _ = docs[ref]
        m = row['message']; text = timings(m, api)[1]
        logs[ref] = dict(log_item(row, api or gateway_api(m) or call_fields(text), trace_keys(m, api)), text=text[:3000], ids=LINKED_ID.findall(str(m.get('message', ''))))
    # Log cùng guid: mượn request của bên gọi sang và lỗi của các bước khác để hiện chung trong khung chi tiết.
    for log in logs.values():
        near = [o for o in logs.values() if o is not log and set(o['ids']) & set(log['ids']) - {key}]
        call = next((o for o in near if not log['api'] and o['api'] and o['api'].get('Request Body')), None)
        if call: log['call'] = {'sv': call['sv'], 'url': call['api']['URL'], 'request': call['api']['Request Body'], 'response': call['api'].get('Response', '')}
        log['issues'] = [o['text'][:500] for o in near if o['sv'] == log['sv'] and re.search(r'\bERROR\b|Exception', o['text'])][:3]
    return {'total': total, 'points': points, 'errors': errors, 'logs': logs, 'read': len(docs), 'partial': partial}


# Tên thao tác suy từ đoạn cuối đường dẫn API (quotation/add-item -> "Thêm sản phẩm"). Có từ lạ thì hiện nguyên đường dẫn, không đoán.
DO = {'create':'Tạo', 'add':'Thêm', 'update':'Cập nhật', 'edit':'Sửa', 'change':'Đổi', 'set':'Đặt', 'remove':'Xoá', 'delete':'Xoá', 'cancel':'Huỷ',
      'send':'Gửi', 'resend':'Gửi lại', 'submit':'Trình duyệt', 'approve':'Duyệt', 'reject':'Từ chối', 'confirm':'Xác nhận', 'convert':'Chuyển đổi',
      'print':'In', 'export':'Xuất', 'import':'Nhập', 'upload':'Tải lên', 'apply':'Áp dụng', 'calculate':'Tính', 'recalculate':'Tính lại',
      'allocate':'Cấp', 'pay':'Thanh toán', 'refund':'Hoàn tiền', 'expire':'Cho hết hạn', 'complete':'Hoàn tất', 'publish':'Phát hành'}
SEE = {'detail':'Xem chi tiết', 'search':'Tìm', 'list':'Xem danh sách', 'view':'Xem', 'get':'Xem', 'find':'Tìm', 'load':'Xem', 'query':'Tìm',
       'history':'Xem lịch sử', 'count':'Đếm', 'check':'Kiểm tra', 'preview':'Xem trước', 'info':'Xem'}
THING = {'quotation':'báo giá', 'order':'đơn hàng', 'cart':'giỏ hàng', 'item':'sản phẩm', 'product':'sản phẩm', 'customer':'khách hàng', 'deposit':'tiền cọc',
         'promotion':'khuyến mãi', 'price':'giá', 'payment':'thanh toán', 'voucher':'voucher', 'coupon':'coupon', 'code':'mã', 'quantity':'số lượng',
         'discount':'giảm giá', 'note':'ghi chú', 'attachment':'file đính kèm', 'invoice':'hoá đơn', 'address':'địa chỉ', 'approval':'phê duyệt', 'link':'liên kết'}
ALONE = {'deposit':'Đặt cọc', 'payment':'Thanh toán', 'checkout':'Thanh toán', 'pay':'Thanh toán', 'refund':'Hoàn tiền'}   # tự đủ nghĩa, không cần tân ngữ
DOC = re.compile(r'(?=[A-Za-z0-9-]*\d{3})(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+')   # mã chứng từ: QT-DEMO-2612-00005


def doc_code(q):
    """Câu tìm đúng là một mã chứng từ thì trả về mã đó."""
    q = q.strip().strip('"')
    return q if len(q) <= 64 and DOC.fullmatch(q) and not re.fullmatch(UUID, q, re.I) else ''


def step_name(url, code=''):
    """-> (tên thao tác, có làm thay đổi gì không). Không rõ thì coi là thao tác, để không ẩn nhầm."""
    method, _, path = url.partition(' ')
    path = re.sub(r'^\w+://[^/]*', '', path).split('?')[0]
    parts = [x for x in path.split('/') if x and x != code and not re.search(r'\d{3}', x)]
    words = lambda x: [w[:-1] if w.endswith('s') and w[:-1] in THING else w for w in re.findall(r'[a-z]+', re.sub(r'([a-z])([A-Z])', r'\1-\2', x).lower())]
    last = words(parts[-1]) if parts else []
    do, see = next((w for w in last if w in DO), ''), next((w for w in last if w in SEE), '')
    main = bool(do) or not see and method != 'GET'
    things = [THING[w] for w in last if w in THING]
    if any(w not in DO and w not in SEE and w not in THING and w not in ALONE and w not in ('extra', 'html', 'by', 'for', 'of', 'all') for w in last): last = []
    if len(last) == 1 and last[0] in ALONE: return ALONE[last[0]], main
    if not last or not (do or see): return '/'.join(parts[-2:]) or path, main
    if not things and len(parts) > 1: things = [THING[w] for w in words(parts[-2]) if w in THING]
    return ' '.join([DO.get(do) or SEE[see]] + things[:2]), main


def said(api):
    """Câu service trả lời cho người dùng: lý do từ chối, hoặc "Đã gửi…"."""
    o = as_object(api.get('Response', '')); inner = next((o[k] for k in ('data', 'object', 'result') if isinstance(o.get(k), dict)), {})
    o = {**inner, **{k: v for k, v in o.items() if v}}
    # ponytail: lấy câu dài nhất vì service hay để câu chung chung ở một field và lý do thật ở field khác
    return max((str(o[k]) for k in ('errorReason', 'toastMessage', 'message') if isinstance(o.get(k), str)), key=len, default='') or api.get('Message', '')


def journey(name, code, tm):
    """Mọi request có nhắc tới một mã chứng từ, trên mọi dịch vụ, theo thứ tự thời gian. Khoảng tương đối thì luôn tìm 30 ngày để đủ từ lúc tạo."""
    window, rows, total = str(WIDE_SECS) if tm in SECS else rng(tm), [], 0
    for _ in range(4):   # ponytail: đọc 2000 log mới nhất; mã nào nhiều hơn thì thiếu phần đầu và có báo
        d = page_data(gl('_search', name, '', '', window, '"%s"' % code, str(len(rows))))
        if d is None:
            if rows: break
            return {'error': 'Không tải được log của mã này. Kiểm tra kết nối rồi thử lại.'}
        rows += d['messages']; total = max(total, d.get('total_results') or 0)
        if not d['messages'] or len(rows) >= total: break

    def grouped(rows):
        groups, seen = {}, set()
        for row in rows:
            api = api_fields(row['message']); keys = trace_keys(row['message'], api); ref = message_ref(row)
            if not api or not keys or ref and ref in seen: continue
            seen.add(ref); groups.setdefault(keys[0], []).append(log_item(row, api, keys))
        return groups

    def step(gid, logs):
        t = summarize(gid, logs, 'Chỉ có log khớp')
        x = next((x for x in logs if x.get('root')), None) or max(logs, key=lambda x: (x['in'], x['ms'] or 0))
        title, main = step_name(x['api']['URL'], code)
        api = x['api']; note = said(api)
        x = dict(x, api={k: v[:20000] if isinstance(v, str) else v for k, v in api.items()})
        return {'id': gid, 'at': round(x['k'] * 1000 - (x['ms'] or 0)), 'ms': x['ms'], 'sv': x['sv'], 'title': title, 'main': main or x['lv'] == 'e',
                'api': re.sub(r'^(\S+ )(?:\w+://[^/]+)?(?:/%s(?=/))?' % re.escape(x['sv']), r'\1', api['URL']).split('?')[0],
                'lv': x['lv'], 'st': api.get('Status', ''), 'user': next((y['user'] for y in [x] + logs if y['user']), ''), 'store': next((y['store'] for y in [x] + logs if y['store']), ''),
                'note': note[:600], 't': dict(t, logs=[x])}

    steps = {gid: step(gid, logs) for gid, logs in grouped(rows).items()}
    # Mã chỉ nằm ở lời gọi bên trong thì log của API đầu vào (nút người dùng bấm) chưa có ở đây: lấy thêm cả request của các thao tác.
    todo = [gid for gid, x in steps.items() if x['main']][:60]
    batches = [todo[i:i+12] for i in range(0, len(todo), 12)]
    with ThreadPoolExecutor(5) as pool:
        for d in pool.map(lambda b: page_data(gl('_search', name, '', '', window, trace_query(b))), batches):
            for gid, logs in grouped(d['messages'] if d else []).items():
                old = steps.get(gid)
                if not old or not old['main']: continue
                new = step(gid, logs)
                if new['main'] and any(x.get('root') for x in logs): steps[gid] = new
    steps = sorted(steps.values(), key=lambda x: x['at'])
    count = {}
    for x in steps:
        if x['main']: count.setdefault(x['title'], []).append(x)
    for same in count.values():
        for n, x in enumerate(same, 1):
            if len(same) > 1: x['title'] += ' · lần %d' % n
    return {'code': code, 'steps': steps, 'read': len(rows), 'total': total, 'range': WIDE + ' qua' if tm in SECS else tml(tm)}


def nearby_logs(name, fields, scope, seconds, offset):
    # Dùng giờ ghi của log được chọn, không dùng giờ máy khi người dùng mở hộp thoại.
    try:
        t = datetime.datetime.fromisoformat(fields['timestamp'].replace('Z', '+00:00')).astimezone(datetime.timezone.utc)
    except (ValueError, AttributeError, TypeError, KeyError, OverflowError):
        return {'error':'Bản ghi không có mốc giờ hợp lệ.'}
    window = '~'.join((t + datetime.timedelta(seconds=n)).isoformat(timespec='milliseconds').replace('+00:00','Z')
                      for n in (-seconds, seconds))
    conditions = {}
    if scope != 'all':
        service = next((k for k in ('application','service_name','source') if fields.get(k)), None)
        if not service: return {'error':'Không có service trên bản ghi này.'}
        conditions[service] = fields[service]
    if scope == 'thread':
        thread = next((k for k in ('threadName','thread_name') if fields.get(k)), None)
        if not thread: return {'error':'Bản ghi không có tên thread.'}
        conditions[thread] = fields[thread]
        if fields.get('source'): conditions['source'] = fields['source']
    q = ' AND '.join(k + ':' + json.dumps(str(v), ensure_ascii=False) for k,v in conditions.items()) or '*'
    result = page_data(gl('_search', name, '', '', window, q, str(offset)))
    if result is None: return {'error':'Không tải được log lân cận. Thử thu hẹp thời gian.'}
    rows = result['messages']
    # Một số field dạng text bị Graylog tách từ. Kiểm tra lại giá trị chính xác.
    matches = [row_summary(row) for row in rows
               if all(row['message'].get(k)==v for k,v in conditions.items())]
    total = result.get('total_results')
    more = isinstance(total,int) and offset + len(rows) < total
    return {'rows':matches, 'total':total, 'scanned':len(rows),
            'next':offset+len(rows) if more and rows and offset+len(rows)<=9999 else None,
            'partial':bool(result.get('errors') or result.get('timed_out') or not isinstance(total,int)
                           or more and (not rows or offset+len(rows)>9999))}


def message_url(name, ref):
    url = next((p[1] for p in partners() if p[0]==name), '')
    u = urllib.parse.urlsplit(url if '://' in url else 'http://' + url)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password: return ''
    return urllib.parse.urlunsplit((u.scheme, u.netloc, '/messages/'+ref, '', ''))


class H(http.server.BaseHTTPRequestHandler):
    def json_reply(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a): pass

    def page(self, body, code=200):
        if body.startswith(CSS): body += FIND + VFT + gear() + (upd() if UPD else '')   # trang đầy đủ nào cũng có nút bánh răng, và thẻ "Có bản mới" nếu có
        b = body.encode()
        self.send_response(code); self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def go(self, path='', msg=''):
        self.send_response(303)
        self.send_header('Location', B + path + ('?m=' + urllib.parse.quote(msg) if msg else ''))
        self.end_headers()

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        names = [p[0] for p in partners()]
        if u.path == B:
            edit = q.get('edit', '')
            return self.page(main_page(q.get('m', ''), edit if edit in names else ''))
        if u.path == B + '/ask' and q.get('name') in names:
            if q.get('view') == 'saved': return self.page(library(q['name']))
            streams = get_streams(q['name'], live=False)
            if streams is None: return self.go(msg='Không lấy được danh sách stream của %s (sai mật khẩu hoặc không tới được server).' % q['name'])
            return self.page(ask_page(q['name'], streams, q.get('view') == 'ai'))
        m = re.fullmatch(re.escape(B) + r'/c/([a-z0-9._-]+)/(\d{8}-\d{6})', u.path)
        body = m and m.group(1) in names and chat_page(m.group(1), m.group(2))
        if body: return self.page(body)
        self.page('', 404)

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        raw = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()
        f = urllib.parse.parse_qs(raw, keep_blank_values=True)
        g = lambda n: f.get(n, [''])[0].strip()
        names = [p[0] for p in partners()]
        if u.path == B + '/save':
            return self.go(msg=gl('_save', g('old'), g('name'), g('url'), g('user'), stdin=f.get('pw', [''])[0])[1])
        if u.path == B + '/update':
            d = os.path.join(CONF, 'ask')   # có câu AI đang chạy thì hỏi lại trước, vì cập nhật đóng app = dừng câu đó
            if not g('force') and os.path.isdir(d) and any(x.endswith('.pid') for x in os.listdir(d)): return self.page('BUSY')
            return self.page(gl('_update', UPD.get('t', ''))[1])
        if u.path == B + '/aistat': return self.page(gl('_aistat')[1])
        if u.path == B + '/theme':
            with open(os.path.join(CONF, 'theme'), 'w') as fh: fh.write(g('t') if g('t') in ('light', 'dark') else '')
            return self.page('')
        if u.path == B + '/fav':   # op=t: bật / tắt sao cho đúng phạm vi + câu tìm đang xem; luôn trả về nút sao và danh sách ưa thích
            ids = dict((i, t) for t, i in get_streams(g('name'), live=False) or [])
            sid, tm = g('sid'), g('tm'); sids = sid.split(',') if sid else []
            it = [sid, ', '.join(ids.get(i, '') for i in sids), g('app') if not sid else '', tm, g('q')]
            old = any([x[0]] + x[2:5] == [it[0]] + it[2:] for x in favs(g('name')))   # mục đã lưu thì luôn gỡ được, kể cả khi stream của nó đã bị xoá
            if g('name') not in names or not old and (len(sids) > 20 or any(i not in ids for i in sids) or not (tm in SECS or span(tm))): return self.page('')
            l = favs(g('name'), it if g('op') == 't' else None); on = any([x[0]] + x[2:5] == [it[0]] + it[2:] for x in l)
            return self.page(FAVCSS + '<button type=button id=fvb title="%s">%s</button>' % ('Gỡ khỏi Ưa thích' if on else 'Lưu phạm vi và câu tìm đang xem vào Ưa thích', '♥ Đã lưu' if on else '♡ Lưu bộ lọc')
                             + (l and '<details><summary>Ưa thích (%d)</summary><div>%s</div></details>' % (len(l), rerun(g('name'), [x + [''] for x in l], FAVX)) or ''))
        if u.path == B + '/lastchat':
            m = re.search(r'href="([^"]+)"><b>(.*?)</b>', (history(g('name')) or [''])[0])
            return self.page('<a class=btn href="%s" title="Mở lại hội thoại AI gần nhất: %s">💬 Chat gần nhất</a>' % m.groups() if m else '')
        if u.path == B + '/model':   # /model trong ô chat: chỉ đổi model, giữ nguyên nhà cung cấp và lệnh riêng
            try: d = json.load(open(os.path.join(CONF, 'ai.json'), encoding='utf-8'))
            except (OSError, ValueError): d = {}
            d['model'] = g('m') if g('m') in ('haiku', 'opus', 'fable', 'default') else 'sonnet'
            os.makedirs(CONF, exist_ok=True)
            with open(os.path.join(CONF, 'ai.json'), 'w', encoding='utf-8') as fh: json.dump(d, fh)
            return self.page('')
        if u.path == B + '/ai':
            out = gl('_ai', g('p'), 'check', g('model') if g('model') in ('haiku', 'opus', 'fable', 'default') else 'sonnet', stdin=g('cmd'))[1]
            if sys.argv[2:] == ['app']:   # Graylog.app đọc file .note rồi xoá, hiện thông báo (gl-app.swift)
                os.makedirs(os.path.join(CONF, 'ask'), exist_ok=True)
                with open(os.path.join(CONF, 'ask', '%d.note' % os.getpid()), 'w', encoding='utf-8') as f: f.write(out)
            return self.page(out)   # nút bánh răng: lưu rồi hỏi thử một câu
        if u.path == B + '/test': return self.page(gl('_test', g('old'), g('url'), g('user'), stdin=f.get('pw', [''])[0])[1])
        if g('name') not in names: return self.page('Không có đối tác này', 400)
        if u.path == B+'/journey':
            code = doc_code(g('code'))
            if not code or g('tm') not in SECS and not span(g('tm')): return self.json_reply({'error':'Không phải mã chứng từ.'}, 400)
            return self.json_reply(journey(g('name'), code, g('tm')))
        if u.path == B+'/slow':
            key, a, b = trace_key(g('id')), g('from'), g('to')
            if not key or not re.fullmatch(r'\d{13}', a) or not re.fullmatch(r'\d{13}', b) or not 0 < int(b) - int(a) <= 36e5:
                return self.json_reply({'error':'Request này chưa có thời lượng.'}, 400)
            return self.json_reply(slow_points(g('name'), key, int(a), int(b), set(g('skip').split(','))))
        if u.path in (B+'/record', B+'/nearby', B+'/open-record'):
            ref = g('ref')
            if not re.fullmatch(r'[\w.-]+/[\w-]+', ref) or ref.split('/')[0] in ('.','..'):
                return self.json_reply({'error':'Thiếu mã bản ghi Graylog.'}, 400)
            if u.path == B+'/open-record':
                import webbrowser
                url = message_url(g('name'),ref)
                if not url or not webbrowser.open_new_tab(url):
                    return self.json_reply({'error':'Không mở được trình duyệt.'}, 502)
                return self.json_reply({'opened':True})
            if u.path == B+'/nearby' and (g('scope') not in ('service','thread','all')
                    or g('seconds') not in ('5','30','60') or not re.fullmatch('[0-9]{1,4}',g('offset'))):
                return self.json_reply({'error':'Phạm vi không hợp lệ.'}, 400)
            fields = original_record(g('name'),ref)
            if fields is None:
                return self.json_reply({'error':'Không tải được bản gốc. Kiểm tra kết nối hoặc thời gian lưu log.'},502)
            if u.path == B+'/record':
                # Không đưa ID số lớn qua JSON.parse của trình duyệt.
                return self.json_reply({'raw':json.dumps(fields,ensure_ascii=False,indent=2), 'count':len(fields)})
            return self.json_reply(nearby_logs(g('name'),fields,g('scope'),int(g('seconds')),int(g('offset'))))
        if u.path == B + '/pw': return self.page(gl('_pw', g('name'))[1])   # con mắt ở form Sửa: xem mật khẩu đã lưu
        if u.path == B + '/open': return self.go(msg=gl(g('name'))[1])
        if u.path == B + '/rm': return self.go(msg=gl('rm', g('name'))[1])
        if u.path == B + '/more':
            try: sc = json.load(open(os.path.join(CONF, 'ask', os.path.basename(g('tid')) + '.scope')))
            except (OSError, ValueError): sc = None
            att = []   # hình / file đính kèm ở khung chat -> lưu vào ask/att/<tid>/ rồi đưa đường dẫn cho AI đọc
            if f.get('fn') and re.fullmatch(r'\d{8}-\d{6}', g('tid')):
                import base64
                ad = os.path.join(CONF, 'ask', 'att', g('tid')); os.makedirs(ad, exist_ok=True)
                for i, (n, d) in enumerate(list(zip(f['fn'], f.get('fd', [])))[:5]):
                    try: d = base64.b64decode(d, validate=True)
                    except ValueError: return self.page('', 400)
                    if len(d) > 10 << 20: return self.page('', 413)
                    att.append(os.path.join(ad, '%s-%d-%s' % (time.strftime('%H%M%S'), i, re.sub(r'[^\w.]+', '_', os.path.basename(n))[-80:] or 'file')))
                    open(att[-1], 'wb').write(d)
            code, out = gl('_more', g('name'), g('tid'), g('q'), *att, stdin=trace_logs(g('name'), sc['sid'], sc['app'], sc['tm'], g('q')) if sc else '')
            return self.page('', 400 if code else 200)
        if u.path == B + '/stop' and re.fullmatch(r'\d{8}-\d{6}', g('tid')):
            d = os.path.join(CONF, 'ask')
            try:
                f = open(os.path.join(d, g('tid') + '.thread')).read().split()[-1]
                ai = open(os.path.join(d, f[:-5] + '.meta')).readline().strip()
            except (OSError, IndexError): return self.page('', 404)
            if not os.path.exists(os.path.join(d, f)) and re.fullmatch(UUID, ai):
                open(os.path.join(d, f[:-5] + '.stop'), 'w').close()   # gl đọc cờ này để ghi "Đã dừng theo yêu cầu"
                gl('_stop', f[:-5])
            return self.page('')
        if u.path == B + '/agg':   # Dashboard: Graylog tự đếm log API theo status / api trong đúng phạm vi đang chọn
            ids = [i for t, i in get_streams(g('name'), live=False) or []]
            sid, tm = g('sid'), g('tm')
            if any(i not in ids for i in sid.split(',') if i) or not (tm in SECS or span(tm)): return self.page('', 400)
            code, out = gl('_agg', g('name'), sid, g('app') if not sid else '', rng(tm), g('q'), g('slow'))
            return self.page('' if code else out, 502 if code else 200)
        if u.path == B + '/ask':
            # Bấm "Quay lại" về trang kết quả thì WebView gửi lại đúng form cũ (cùng _t) -> trả trang đã có, không hỏi lại Graylog. Bấm tìm mới thì _t mới.
            if raw in PAGES: return self.page(PAGES[raw])
            m = re.fullmatch(r'https?://\S+?/messages/([\w.-]+)/(%s)/?' % UUID, g('q'))
            if m:   # dán link 1 log của Graylog -> mở cả trace của log đó (không có trace id thì mở đúng log đó), quanh thời điểm ghi log
                host = urllib.parse.urlsplit(g('q')).netloc   # link của đối tác khác đối tác đang mở -> tự chuyển sang đối tác có cùng địa chỉ
                f.update(name=[next((p[0] for p in partners() if urllib.parse.urlsplit(p[1] if '//' in p[1] else '//' + p[1]).netloc == host), g('name'))])
                code, out = gl('_msg', g('name'), m[1], m[2])
                try: msg = json.loads(out)['message']['fields']; t = datetime.datetime.fromisoformat(msg['timestamp'].replace('Z', '+00:00')).astimezone()
                except (ValueError, KeyError, TypeError): return self.page('Không mở được log trong link này ở đối tác %s (địa chỉ trong link không thuộc đối tác nào đã lưu, log đã bị xoá, hoặc không kết nối được).' % E(g('name')), 404)
                # ponytail: lấy ±30 phút quanh log; trace kéo dài hơn thì tự nới thời gian
                key = trace_key(msg.get('trace_id'))
                f.update(sid=[''], app=[''], q=[key or '_id:' + m[2]], act=['process' if key else 'search'],
                         tm=['~'.join((t + datetime.timedelta(minutes=d)).strftime('%Y-%m-%dT%H:%M') for d in (-30, 30))])
            if g('act') == 'process' and not g('scoped'): f.update(sid=[''], app=[''])
            ids = dict((i, t) for t, i in get_streams(g('name'), live=False) or []) if g('sid') else {}
            sid, tm = g('sid'), g('tm')
            sids = sid.split(',') if sid else []
            title = ', '.join(ids.get(i, '') for i in sids)
            if len(sids) > 20 or any(i not in ids for i in sids) or not (tm in SECS or span(tm)): return self.page('Dữ liệu không hợp lệ', 400)
            process = ''
            if g('act') == 'process':
                process = trace_key(g('q'))
                if not process: return self.page('ID không hợp lệ', 400)
            if g('auto'): pass   # tự làm mới: không tính vào hay-dùng / gần đây
            elif sids: [usage(g('name'), 's:' + i) for i in sids]
            elif re.fullmatch(r'[A-Za-z0-9._-]+', g('app')): usage(g('name'), 'a:' + g('app'))
            if g('act') != 'ai' and not g('auto'): searches(g('name'), [sid, title, g('app') if not sid else '', tm, g('q')])
            if g('act') != 'ai':
                out = search_page(g('name'), sid, title, g('app'), tm, g('q'), process, g('act') == 'dashboard', bool(g('scoped')))
                if g('auto') and 'id=serr' in out: return self.page('', 502)   # làm mới tại chỗ gặp lỗi: giữ dữ liệu đang xem, chỉ báo "Làm mới lỗi"
                if g('_t') and not g('auto'):
                    PAGES[raw] = out
                    while len(PAGES) > 5: PAGES.pop(next(iter(PAGES)))   # ponytail: giữ 5 trang gần nhất trong RAM
                return self.page(out)
            if not g('q'): return self.page('Thiếu câu hỏi', 400)
            if g('q').startswith('Giải thích log này:'): f.update(q=[masked(g('q'))])   # nút "Phân tích log" chép nội dung log vào câu hỏi
            app = g('app') if not sid else ''
            code, out = gl('_ask', g('name'), sid, title, g('app'), tml(tm), g('q'), stdin=trace_logs(g('name'), sid, app, tm, g('q')))
            if code: return self.go(msg='Không hỏi được: ' + out)
            json.dump({'sid': sid, 'app': app, 'tm': tm}, open(os.path.join(CONF, 'ask', out + '.scope'), 'w'))
            open(os.path.join(CONF, 'ask', out + '.who'), 'w').write(g('name'))
            return self.go('/c/%s/%s' % (g('name'), out))
        self.page('', 404)



def bye(*_):   # tắt app = không để gì chạy ngầm: dừng luôn các câu AI đang trả lời dở (như bấm nút Dừng)
    # ponytail: câu vừa gửi chưa kịp ghi .pid thì lọt, vẫn tự hết sau tối đa 8 phút
    d = os.path.join(CONF, 'ask')
    for f in os.listdir(d) if os.path.isdir(d) else ():
        if re.fullmatch(r'\d{8}-\d{6}\.pid', f):
            open(os.path.join(d, f[:-4] + '.stop'), 'w').close(); gl('_stop', f[:-4])
    os._exit(0)


if __name__ == '__main__':
    threading.Thread(target=check_update, daemon=True).start()
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
    URL = 'http://127.0.0.1:%d%s' % (srv.server_address[1], B)
    if sys.stdout: print(URL, flush=True)
    if sys.argv[2:] == ['app']:
        # chạy dưới Graylog.app: sống cùng app, app thoát (stdin đóng) thì thoát theo
        import threading
        import signal
        signal.signal(signal.SIGTERM, bye)   # Graylog.app gửi SIGTERM lúc thoát
        threading.Thread(target=lambda: (sys.stdin.read(), bye()), daemon=True).start()
        srv.serve_forever()
    elif sys.argv[2:] == ['browser']:
        # không có app native (Windows): mở một cửa sổ Edge/Chrome dạng app, đóng cửa sổ thì thoát
        import threading, webbrowser
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        pf = [os.environ.get(k, '') for k in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA')]
        exe = next((p for p in [os.path.join(d, r) for r in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe') for d in pf if d]
                    + ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'] if os.path.exists(p)), None)
        if exe:   # profile riêng để tiến trình này sống đúng bằng cửa sổ
            subprocess.call([exe, '--app=' + URL, '--user-data-dir=' + os.path.join(CONF, 'browser-profile'), '--window-size=900,720',
                             '--no-first-run', '--no-default-browser-check', '--disable-background-mode'], stderr=subprocess.DEVNULL)
            bye()
        else:   # ponytail: không tìm thấy Edge/Chrome -> trình duyệt mặc định, server chạy tới khi tắt tiến trình
            webbrowser.open(URL)
            while True: time.sleep(3600)
