# chạy: python3 test_trace.py — trace mất log API đầu vào không lấy bước con làm tên/thời gian; trace đủ log giữ nguyên
import importlib.util, json, os, tempfile
s = importlib.util.spec_from_file_location('ui', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'graylog_app', 'gl-ui.py')); u = importlib.util.module_from_spec(s)
try: s.loader.exec_module(u)
except SystemExit: pass
u.CONF = tempfile.mkdtemp()   # không ghi streams-x.json vào ~/.config/gl thật
def m(ts, sv, step, url, dur): return {'message': {'timestamp': '2026-12-18T03:54:%sZ' % ts, 'application': sv, 'level': 6,
    'message': '== INFO API ==\nTrace ID: 11111111-1111-1111-1111-111111111111\nStep: %d\nURL: POST %s\nDescription: d%d\nDuration: %d ms\nStatus: SUCCESS\n=====' % (step, url, step, dur)}}
def run(msgs):
    u.gl = lambda *a, **k: (0, json.dumps({'messages': msgs, 'total_results': len(msgs)}))
    h = u.search_page('x', '', '', '', '1 giờ', ''); return h
sub = [m('48.186', 'bus', 1, 'http://a/x', 19), m('51.824', 'pricing', 1, '/resolves', 3615), m('56.049', 'bus', 9, 'http://c/getKeys', 8)]
h = run(sub); assert 'Thiếu log API đầu vào' in h and '7882 ms' in h, 'missing entry not detected'
h = run(sub + [m('56.200', 'bus', 10, '/api/pos/product/search', 8040)]); assert 'Thiếu log API đầu vào' not in h and '8040 ms' in h
print('ok')
