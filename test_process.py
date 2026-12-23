"""Regression tests for process lookup. Offline, no account or running app needed."""
import importlib.util
import io
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlencode


def load(name):
    path = Path(__file__).parent / 'graylog_app' / (name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ui, cli = load('gl-ui'), load('gl')
ui.CONF = tempfile.mkdtemp()   # không đọc / ghi ~/.config/gl thật khi chạy test
RID = 'order.1:request-abc'
TRACE = 'a0b1c2d3e4f56789'


def response(rows, total=None):
    return 0, json.dumps(dict(messages=rows, total_results=len(rows) if total is None else total))


def row(sv='bus', msg='api', **fields):
    m = dict(application=sv, timestamp='2026-12-19T03:24:04.240Z', message=msg, trace_id=RID, level=6)
    m.update(fields)
    return dict(message=m)


def main(**fields):
    attrs = dict(api_url='https://pos.test/api/pos/submit', api_method='POST', api_status='SUCCESS', duration_ms=1240)
    attrs.update(fields)
    return row(**attrs)


def data(html):
    return json.loads(html.split('<script>const D=')[1].split('</script>')[0])


class ProcessTests(unittest.TestCase):
    def setUp(self):
        mocks = patch.multiple(ui, get_streams=lambda *a, **kw: [('POS','s1')], partners=lambda: [('demo','x')],
                               usage=lambda *a: {}, searches=lambda *a: [])
        mocks.start()
        self.addCleanup(mocks.stop)

    def render(self, rows):
        with patch.object(ui, 'gl', return_value=response(rows)):
            return data(ui.search_page('demo','','','','1 giờ',''))['T'][0]

    def test_http_status_requires_explicit_evidence(self):
        for fields in ({}, {'http_status': 'SUCCESS'}, {'http_status_code': 600}):
            t = self.render([main(**fields)])
            self.assertEqual(t['st'], 'SUCCESS')
            self.assertEqual(t['logs'][0]['http'], '')
        for key in ('http_status','http_status_code','http_response_code'):
            t = self.render([main(api_status='BUSINESS_ERROR', **{key: 200})])
            self.assertEqual(t['logs'][0]['http'], '200')
            self.assertEqual(t['st'], 'BUSINESS_ERROR')
            self.assertEqual(t['logs'][0]['lv'], 'e')

    def test_http_error_without_duration(self):
        t = self.render([row(url_path='/api/pos/product/search', http_status_code='503')])
        self.assertEqual(t['logs'][0]['http'], '503')
        self.assertEqual(t['logs'][0]['lv'], 'e')
        self.assertTrue(t['logs'][0]['root'])
        self.assertIsNone(t['logs'][0]['ms'])
        self.assertEqual(t['st'], '')

    def test_id_sources(self):
        self.assertEqual(ui.trace_keys({'message':'{"trace_id":"abc","headers":{"x-requestid":"REQ-22"}}'},None), ['REQ-22','abc'])
        self.assertEqual(ui.trace_keys({'trace_id':'abc','traceId':TRACE}, {'Headers':'[x-requestid:"REQ-22"]'}), ['REQ-22','abc',TRACE])
        self.assertEqual(ui.trace_keys({'message':'order: '+RID},None), [])
        self.assertEqual(ui.trace_key('a" OR *'),'')

    def test_process_http_and_bridge(self):
        # Trigger the real /ask handler, with an in-memory HTTP request.
        page = ui.H.__new__(ui.H)
        page.path = ui.B+'/ask'
        raw = urlencode(dict(name='demo',sid='s1',app='bus',act='process',q=RID,tm='1 giờ')).encode()
        page.headers, page.rfile = {'Content-Length':len(raw)}, io.BytesIO(raw)
        page.page = lambda body, code=200: data(body)
        responses = [response([main(traceId=TRACE),row('other',msg=RID,trace_id='different')]),
                     response([row('pricing',trace_id='',traceId=TRACE),main(traceId=TRACE)])]
        with patch.object(ui,'gl',side_effect=responses) as client:
            result = page.do_POST()
        self.assertEqual(result['process'],RID)
        self.assertEqual(len(result['T']),1)
        self.assertEqual({x['sv'] for x in result['T'][0]['logs']},{'bus','pricing'})
        self.assertEqual(len(result['T'][0]['logs']),2)
        for call in client.call_args_list:
            self.assertEqual(call.args[:4],('_search','demo','',''))
        self.assertIn('traceId:"'+TRACE+'"',client.call_args.args[5])

    def test_no_join_on_shared_tracing_id(self):
        with patch.object(ui,'gl',side_effect=[response([main(traceId=TRACE)]),
                response([main(trace_id='second',traceId=TRACE)])]):
            rows,issue=ui.process_search('demo','1 giờ',RID)
        self.assertEqual(len(rows),1)
        self.assertIn('traceId',issue)

    def test_pos_context_path(self):
        t=self.render([main(api_url='http://demo:8080/erp-pos-bus-service/api/pos/store/search',duration_ms=13)])
        self.assertEqual((t['kind'],t['dur']),('ok','13 ms'))

    def test_paging(self):
        pages = [response([row(msg=str(i)) for i in range(500)],501),response([main()],501)]
        with patch.object(ui,'gl',side_effect=pages) as client:
            rows,issue=ui.process_search('demo','1 giờ',RID)
        self.assertEqual((len(rows),issue),(501,''))
        a,b = client.call_args_list
        self.assertEqual(a.args[4],b.args[4])
        self.assertEqual(b.args[-1],'500')

    def test_partial_page(self):
        for page in [(1,'timeout'),(0,'garbage'),response([],2),response([main()],3)]:
            with patch.object(ui,'gl',side_effect=[response([main()],2),page]):
                t = data(ui.search_page('demo','','','','1 giờ',RID,RID))['T'][0]
            self.assertFalse(t['full'])
            self.assertTrue(t['issue'])
            self.assertEqual(t['kind'],'unk')

    def test_expansion_not_proven(self):
        for page in [(1,'timeout'),response([main()],501),response([])]:
            def mock(*args): return response([main()]) if args[-1]=='sku' else page
            with patch.object(ui,'gl',side_effect=mock):
                t=data(ui.search_page('demo','','','','1 giờ','sku'))['T'][0]
            self.assertEqual((t['full'],t['kind']),(False,'unk'))

    def test_root_and_timing(self):
        t=self.render([main(api_status='ERROR',call_seq='2'),row('pricing',api_url='/pricing',api_status='SUCCESS',
                     call_seq='9',duration_ms='690'), row('worker',msg='later',timestamp='2026-12-19T03:24:09.240Z')])
        self.assertEqual((t['kind'],t['dur']),('bad','1240 ms'))
        self.assertEqual(t['path'],'POST /api/pos/submit')

    def test_missing_or_ambiguous_root(self):
        t=self.render([row(api_url='http://child/get',duration_ms='..',api_status='SUCCESS')])
        self.assertEqual(t['kind'],'unk')
        self.assertIsNone(t['logs'][0]['ms'])
        self.assertEqual(self.render([main(),main(call_seq=2)])['kind'],'unk')
        self.assertEqual(self.render([main(parentSpanId='p')])['kind'],'unk')

    def test_dedup_and_related_id(self):
        t=self.render([main(traceId=TRACE),main(traceId=TRACE),row('other',trace_id=TRACE),row('worker',trace_id=TRACE)])
        self.assertEqual(len(t['logs']),3)

    def test_nested_log_formats(self):
        samples = [
            {'payload':json.dumps({'trace_id':RID})},
            {'payload':{'message':'Processing requestId='+RID+', done'}},
            {'payload':json.dumps({'message':'Received '+json.dumps({'requestId':RID})})},
            {'requestHeader':{'X-Requestid':[RID]}},
            {'requestHeader':{'X-REQUEST-ID':RID}}
        ]
        for item in samples:
            self.assertEqual(ui.trace_keys({'message':json.dumps(item)},None), [RID])
        for item in [{'payload':{'message':'orderId='+RID}}, {'payload':{'message':'requestId=1 requestId=2'}},
                     {'requestHeader':{'X-Requestid':['1','2']}}, {'payload':{'message':'notRequestId='+RID}}]:
            self.assertEqual(ui.trace_keys({'message':json.dumps(item)},None), [])

    def test_http_header_request_id(self):
        for sep in ('\r\n', '\n', r'\r\n'):
            text=sep.join(['Received POST /rules HTTP/1.1','X-Requestid: '+RID,'','{"requestId":"unrelated"}'])
            self.assertEqual(ui.trace_keys({'message':text},None),[RID])
            self.assertEqual(ui.trace_keys({'message':text,'traceId':TRACE},None),[RID,TRACE])
            self.assertEqual(ui.trace_keys({'message':text,'trace_id':'other'},None),['other'])
            self.assertEqual(ui.trace_keys({'message':text.replace('X-Requestid:', 'Host:')},None),[])
            duplicate=text.replace('X-Requestid:', 'X-REQUEST-ID: unrelated'+sep+'X-Requestid:')
            self.assertEqual(ui.trace_keys({'message':duplicate},None),[])
        self.assertEqual(ui.trace_keys({'message':'Received '+json.dumps({'requestId':RID})},None),[RID])

        self.assertEqual(ui.trace_keys({'message':'Received POST / HTTP/1.1\r\n\r\nX-Requestid: other'},None),[])
        self.assertEqual(ui.trace_keys({'message':'Received POST / HTTP/1.1\nX-Requestid: invalid value'},None),[])

    def test_pricing_http_join(self):
        def pricing(key):
            return row('pricing',msg='Received POST /rules HTTP/1.1\r\nX-Request-Id: '+key+'\r\n\r\nrequestId=other',
                       trace_id='',traceId=TRACE)
        with patch.object(ui,'gl',side_effect=[response([main(traceId=TRACE)]),
                                              response([pricing(RID),pricing('second')])]):
            rows,issue=ui.process_search('demo','1 giờ',RID)
        self.assertEqual([r['message']['application'] for r in rows],['bus','pricing'])
        self.assertIn('traceId',issue)

    def test_partial_process_interval(self):
        def call(step,time,ms,status='SUCCESS'):
            return row(api_url='https://child/test',call_seq=step,api_status=status,duration_ms=ms,
                       timestamp='2026-12-19T03:58:'+time+'Z')
        rows=[call(1,'50.971',38),call(7,'52.276',11,'BUSINESS_ERROR'),
              call(8,'52.372',87),call(9,'52.400',12)]
        t=self.render(rows)
        self.assertEqual((t['kind'],t['st'],t['dur']),('unk','','Khoảng quan sát ≈ 1467 ms'))
        self.assertNotIn('child',t['path'])
        self.assertFalse(any(x.get('root') for x in t['logs']))
        root=main(api_url='/api/pos/product/search',timestamp='2026-12-19T03:58:52.510Z',duration_ms=1620)
        complete=self.render(rows+[root])
        self.assertEqual((complete['kind'],complete['dur']),('ok','1620 ms'))

    def test_stats_across_queries(self):
        first=main(traceId=TRACE,_id='doc-1')
        second=row('som',msg=json.dumps({'payload':{'message':'requestId='+TRACE}}),trace_id='',_id='doc-2')
        copy=row(**dict(second['message'],_id='doc-3'))
        other=row('other',msg=TRACE,trace_id='unrelated',_id='doc-4')
        for item in (first,second,copy,other):item['index']='demo_0'
        with patch.object(ui,'gl',side_effect=[response([first]),response([first,second,copy,other])]):
            d=data(ui.search_page('demo','','','','1 giờ',RID,RID))
        stats=d['stats']
        self.assertEqual((stats['read'],stats['linked'],stats['duplicates'],stats['visible']),(4,3,1,2))
        self.assertEqual([x['lk'] for x in stats['unmatched']],['demo_0/doc-4'])
        self.assertFalse(d['T'][0]['full'])

    def http(self, path, **args):
        h=ui.H.__new__(ui.H)
        h.path=ui.B+'/'+path
        raw=urlencode(dict(name='demo',**args)).encode()
        h.headers,h.rfile={'Content-Length':len(raw)},io.BytesIO(raw)
        h.json_reply=lambda obj,status=200:(status,obj)
        return h.do_POST()

    def test_record_and_link(self):
        original={'message':{'fields':{'store_id':9007199254740993,'threadName':'worker','message':'raw'}}}
        with patch.object(ui,'gl',return_value=(0,json.dumps(original))) as client:
            status,d=self.http('record',ref='test_1/log-id')
            self.assertEqual(status,200)
            self.assertEqual(d['count'],3)
            self.assertIn('9007199254740993',d['raw'])
            client.assert_called_once_with('_msg','demo','test_1','log-id')
        with patch('webbrowser.open_new_tab',return_value=True) as opener:
            self.assertEqual(self.http('open-record',ref='test_1/log-id')[0],200)
            opener.assert_called_once_with('http://x/messages/test_1/log-id')
            self.assertEqual(self.http('open-record',ref='../x')[0],400)
            self.assertEqual(opener.call_count,1)

    def test_nearby_thread_and_timestamp(self):
        m=main(threadName='worker-4',source='node-1')['message']
        unrelated=row(threadName='worker-42',source='node-1')
        with patch.object(ui,'gl',return_value=response([dict(message=m),unrelated],6)) as client:
            d=ui.nearby_logs('demo',m,'thread',5,0)
        self.assertEqual(len(d['rows']),1)
        self.assertEqual(d['next'],2)
        self.assertEqual(client.call_args.args[4],'2026-12-19T03:23:59.240Z~2026-12-19T03:24:09.240Z')
        self.assertIn('threadName:"worker-4"',client.call_args.args[5])
        self.assertIn('source:"node-1"',client.call_args.args[5])
        self.assertIn('error',ui.nearby_logs('demo',main()['message'],'thread',30,0))

    def test_context_validations(self):
        with patch.object(ui,'gl') as client:
            for args in [('all',300,0),('unsafe',5,0),('thread',60,-1)]:
                self.assertEqual(self.http('nearby',ref='demo/log-1',scope=args[0],seconds=args[1],offset=args[2])[0],400)
            client.assert_not_called()

    def test_html_in_log_cannot_break_page(self):
        # Trang lỗi HTML bị cắt: "<!--" rồi "<script" không có thẻ đóng làm trình duyệt nuốt luôn </script> của trang.
        bad = '<html><!--[if lt IE 9]><script src="a.js">'
        with patch.object(ui, 'gl', return_value=response([row(msg=bad)])):
            page = ui.search_page('demo','','','','1 giờ','')
        payload = page.split('<script>const D=')[1].split('</script>')[0]
        self.assertNotIn('<', payload)
        self.assertEqual(json.loads(payload)['T'][0]['logs'][0]['m'], bad)

    def test_summary_names_the_api(self):
        template = '== INFO API ==\nTrace ID: t1\nStep: 2\nURL: POST http://bus/api/pos/submit\nDescription: Tạo đơn\nStatus: SUCCESS\n====='
        self.assertEqual(ui.row_summary(row(msg=template))['title'], 'Tạo đơn')
        self.assertEqual(ui.row_summary(main(api_description='Tìm hàng'))['title'], 'Tìm hàng')
        self.assertEqual(ui.row_summary(row(msg='plain text'))['title'], 'plain text')

    def test_search_fields(self):
        with patch.object(cli,'api',return_value=b'{}') as api, patch.object(cli.sys,'stdout',io.TextIOWrapper(io.BytesIO())):
            cli.main(['_search','demo','','','3600','"abc"','500'])
        params=dict(api.call_args.args[2])
        self.assertEqual(params['offset'],'500')
        self.assertTrue({'traceId','trace_id','spanId','duration_ms','api_status'}<=set(params['fields'].split(',')))

    def test_entry_is_the_request_that_covers_the_others(self):
        call = lambda sv, url, end, ms: row(sv, api_url=url, api_method='POST', api_status='SUCCESS', duration_ms=ms,
                                            timestamp='2026-12-19T03:24:04.%03dZ' % end)
        web = call('web-service','http://10.0.0.8:80/web-service/api/pending',500,300)
        permit = call('web-service','https://sso.demo/permit-service/api/load',301,100)
        engine = call('engine-service','http://10.0.0.9:80/engine-service/api/me',480,63)
        t = self.render([web, permit, engine])
        self.assertEqual([x['sv'] for x in t['logs'] if x.get('root')], ['web-service'])
        self.assertEqual([x['in'] for x in t['logs']], [False, True, True])   # theo giờ: permit, engine, web
        self.assertEqual(t['dur'], '300 ms')
        # Thiếu log của bên gọi: có lời gọi ra không nằm trong request nào thì không tự nhận đầu vào.
        out = call('pos-service','http://erp.demo/engine-service/api/me',490,90)
        self.assertEqual(self.render([out, engine])['name'], 'Thiếu log API đầu vào')
        late = call('web-service','http://10.0.0.8:80/web-service/api/other',990,100)
        self.assertEqual(self.render([web, late])['name'], 'Nhiều API đầu vào')

    def test_same_millisecond_logs_keep_received_order(self):
        # Graylog trả mới nhất trước; cả đợt log cùng giờ phải theo thứ tự nhận trong _id, không bị đảo ngược.
        rows = [row('som', name, _id='bb9d%04x-fdf4-11f1-8000-000000000001' % n) for n, name in ((3,'ba'), (2,'hai'), (1,'một'))]
        for r in rows: r['index'] = 'erp_1'
        self.assertEqual([x['ti'] for x in self.render(rows)['logs']], ['một', 'hai', 'ba'])
        self.assertEqual(ui.received('erp_1/khong-phai-uuid'), 0)

    def test_process_widens(self):
        asked = []
        def gl(*a):
            asked.append(a[4])
            t0, t1 = (ui.datetime.datetime.fromisoformat(x.replace('Z', '+00:00')) for x in a[4].split('~'))
            return response([main()] if t1 - t0 > ui.datetime.timedelta(days=29) else [])
        def page(tm, **k):
            asked.clear()
            with patch.object(ui, 'gl', gl): out = ui.search_page('demo', '', '', '', tm, RID, RID, **k)
            return json.loads(re.search(r'const D=(.*?)</script>', out, re.S)[1])
        d = page('1 giờ')
        self.assertEqual((d['wide'], len(d['T']), len(asked)), (True, 1, 2))
        d = page('2026-12-01T00:00~2026-12-02T00:00')   # khoảng tự chọn thì không tự nới
        self.assertEqual((d['wide'], len(d['T']), len(asked)), (False, 0, 1))
        self.assertFalse(page('1 giờ', scoped=True)['wide'])

    def test_logs_for_ai(self):
        secret = 'Bearer abc.def-123456'
        for raw, want in (('{"phone":"0912345678","id":"012345678901"}', '{"phone":"[PHONE]","id":"[VN_ID]"}'), ('gọi +84 912 345 678 nhé', 'gọi [PHONE] nhé'),
                          ('[authorization:"%s", host:"demo"]' % secret, '[authorization:"[REDACTED]", host:"demo"]'), ('{\\"accessToken\\":\\"xyz98765\\"}', '{\\"accessToken\\":\\"[REDACTED]\\"}'),
                          ('a.b@demo.vn', '[EMAIL]'), ('"token":null', '"token":null')):
            self.assertEqual(ui.masked(raw), want)
        # mã, số tiền, trace ID giữ nguyên
        for keep in ('trace 0912345678abcdef0912345678abcdef', '01234567-0912-4345-8678-012345678901', 'QT-DEMO-2612-00005 51970000', '2026-12-23T10:36:02.335Z'):
            self.assertEqual(ui.masked(keep), keep)
        logs = [row(message='ngắn 0912345678', _id='1'), row(message='đầu ' + 'x'*90000 + ' cuối', _id='2')]
        with patch.object(ui, 'gl', lambda *a: response(logs)):
            for key in ('0123456789abcdef0123456789abcdef', '01234567-89ab-cdef-0123-456789abcdef'):
                text = ui.trace_logs('demo', '', '', '1 giờ', 'Tổng quan trace %s: có lỗi gì?' % key)
                self.assertIn('ngắn [PHONE]', text)
                self.assertTrue(len(text) < 5000 and 'đầu ' in text and ' cuối' in text)
            self.assertEqual(ui.trace_logs('demo', '', '', '1 giờ', 'hôm nay có lỗi gì?'), '')

    def test_cost_line(self):
        c = {'usd': .0843, 'ms': 32353, 'models': ['claude-haiku-4-5-20251001'], 'in': 46, 'write': 25045, 'read': 207730, 'out': 2696}
        self.assertIn('>Haiku 4.5 · 32 giây · 235.517 token · ≈ 0,084 USD<', ui.cost_line(c))
        self.assertIn('≈ 0,0050 USD · cả hội thoại ≈ 0,089 USD<', ui.cost_line({**c, 'usd': .005}, .0893))
        self.assertNotIn('USD', ui.cost_line({**c, 'usd': None}).split('>', 1)[1])
        self.assertIn('>Opus 5 + llama3 ·', ui.cost_line({**c, 'models': ['claude-opus-5-20260101', 'llama3']}))

    def test_journey_names(self):
        code = 'QT-DEMO-2612-00005'
        for q, want in ((code, code), ('"%s"' % code, code), ('trace_id:' + code, ''), ('order-service', ''), ('v2-api', ''), ('0a6a8f42-29ff-48aa-9d0e-123456789012', ''), ('', '')):
            self.assertEqual(ui.doc_code(q), want)
        for url, want in (('POST http://10.0.0.8/pos/api/pos/quotation/add-item?x=1', ('Thêm sản phẩm', True)), ('POST /api/pos/quotation/send', ('Gửi báo giá', True)),
                          ('POST /som/api/quotation/%s/deposit-recalculate' % code, ('Tính lại tiền cọc', True)), ('POST /api/pos/quotation/deposit', ('Đặt cọc', True)),
                          ('POST /api/pos/quotation/search', ('Tìm báo giá', False)), ("GET /api/orders/123456", ("api/orders", False)),
                          ('POST /api/pos/quotation/frobnicate', ('quotation/frobnicate', True)), ('POST /api/pos/cart/list-extra-promotions', ('Xem danh sách khuyến mãi', False))):
            self.assertEqual(ui.step_name(url, code), want, url)

    def test_journey(self):
        code, asked = 'QT-DEMO-2612-00005', []
        def api(n, sv, sec, path, tid, status='SUCCESS'):
            return row(sv, '', _id='j%d' % n, timestamp='2026-12-23T03:00:%02d.000Z' % sec, trace_id=tid, api_url='http://10.0.0.8/%s%s' % (sv, path), api_method='POST',
                       api_status=status, duration_ms=100, username='u1')
        rows = [api(1, 'pos', 1, '/api/pos/quotation/create', 'a'*32), api(2, 'pos', 2, '/api/pos/quotation/search', 'b'*32), api(3, 'pos', 3, '/api/pos/quotation/send', 'c'*32),
                api(4, 'pos', 5, '/api/pos/quotation/send', 'd'*32, 'BUSINESS_ERROR'), api(5, 'som', 9, '/api/quotation/%s/print' % code, 'e'*32)]
        # request in: mã chỉ có trong lời gọi SOM, API đầu vào của POS lấy ở lượt hỏi thứ hai
        more = [api(6, 'pos', 10, '/api/pos/quotation/print', 'e'*32), rows[4]]
        more[0]['message']['duration_ms'] = 3000
        def gl(*a):
            asked.append(a)
            return response(rows if code in a[5] else more)
        with patch.object(ui, 'gl', gl):
            j = ui.journey('demo', code, '1 giờ')
        self.assertEqual([(x['title'], x['main'], x['sv'], x['ms']) for x in j['steps']], [('Tạo báo giá', True, 'pos', 100), ('Tìm báo giá', False, 'pos', 100),
            ('Gửi báo giá · lần 1', True, 'pos', 100), ('Gửi báo giá · lần 2', True, 'pos', 100), ('In báo giá', True, 'pos', 3000)])
        self.assertEqual([x['lv'] for x in j['steps']], ['i', 'i', 'i', 'e', 'i'])
        self.assertEqual((asked[0][2:5], j['total']), (('', '', str(30 * 86400)), 5))   # mọi dịch vụ, luôn 30 ngày
        self.assertEqual(ui.said({'Response': '{"errorReason":"ngắn","data":{"message":"Đã gửi báo giá"}}'}), 'Đã gửi báo giá')

    def test_json_log_title(self):
        hook = lambda **extra: json.dumps({'payload': json.dumps({'message': None, 'extra': extra}), 'type': 'json'})
        self.assertEqual(ui.json_title(hook(interceptor_report_name='a.b.OrderController->send', execution_time=1291)), 'OrderController->send · 1291 ms')
        self.assertEqual(ui.json_title(json.dumps({'payload': '{"message":"đã gửi"}'})), 'đã gửi')
        for plain in ('chữ thường', '{"a":1}', '{"cắt giữa ch'): self.assertEqual(ui.json_title(plain), plain)

    def test_slow_points_follow_codes_and_guids(self):
        guid, code = '00000000-1111-4222-8333-444455556666', 'QT-DEMO-2612-00005'
        def log(n, sv, msg='api', **f):
            r = row(sv, msg, _id='bb9d%04x-fdf4-11f1-8000-000000000001' % n, **f); r['index'] = 'i'; return r
        first = [log(1,'pos',api_url='http://10.0.0.8/pos/api/pos/print',api_method='POST',api_status='SUCCESS',duration_ms=8900),
                 log(2,'som',api_url='http://10.0.0.9/som/api/quotation/%s/print' % code,api_method='GET',api_status='SUCCESS',duration_ms=8300)]
        by_code = [log(3,'som','[Print] quotationid=%s total=8000ms templateRender=7595ms db.items=4ms' % code,trace_id=None),
                   log(4,'som','[Engine] engine=Template url=http://t.demo/apply duration=7592ms request={"guid":"%s"}' % guid,trace_id=None),
                   log(5,'som','[Print] quotationid=%s total=7000ms' % code,trace_id='request-khac')]   # request khác, trùng mã
        by_guid = [log(6,'template','[Apply] requestId=%s part=PDF parse=548ms render=5150ms' % guid,trace_id=None),
                   log(7,'template','[Apply] requestId=%s part=PDF outcome=ERROR reason=anh qua lon' % guid,trace_id=None)]
        def client(cmd, name, sid, app, window, q, *rest):
            self.assertEqual((sid, app), ('', ''))
            return response(first if RID in q else by_code if code in q else by_guid if guid in q else [])
        with patch.object(ui,'gl',side_effect=client):
            end = 1797650644240   # giờ ghi của các log trên
            d = ui.slow_points('demo', RID, end - 8900, end)
        self.assertEqual([(p['sv'],p['title'],p['ms']) for p in d['points'] if p.get('hot')], [('template','[Apply] PDF render',5150)])
        self.assertEqual([p['ms'] for p in d['points']], [8900,8300,8000,7595,7592,5150,548])
        self.assertEqual([p['sv'] for p in d['errors']], ['template'])
        render = d['logs'][next(p['lk'] for p in d['points'] if p.get('hot'))]   # log một dòng: mượn request bên gọi, lỗi cùng guid
        self.assertEqual((render['call']['sv'], render['call']['request']), ('som', '{"guid":"%s"}' % guid))
        self.assertIn('anh qua lon', render['issues'][0])
        self.assertEqual(ui.business_codes({'URL':'GET http://x/a-service/api/v2/%s?deviceId=%s&id=%s' % (code,guid,code)},'a-service'), [code])

    def test_gateway_log_opens_like_an_api_step(self):
        msg = json.dumps(dict(logType='TrafficGatewayLog',method='POST',fullURL='http://crm.demo/customer/api/search',statusCodeRaw=200,
                              requestHeader={'X-Requestid':[RID]},executeDuration=1144))
        gw = row('gateway', msg, trace_id=None, _id='bb9d0001-fdf4-11f1-8000-000000000001'); gw['index'] = 'i'
        end = 1797650644240
        with patch.object(ui,'gl',return_value=response([gw])):
            d = ui.slow_points('demo', RID, end - 1436, end)
        log = d['logs'][d['points'][0]['lk']]
        self.assertEqual((log['api']['URL'], log['api']['HTTP'], log['api']['Status'], log['ms']), ('POST http://crm.demo/customer/api/search', '200', 'SUCCESS', 1144))
        self.assertIn(RID, log['api']['Headers'])

    def test_slow_points_of_one_api_ignore_its_siblings(self):
        def log(n, sv, sec, msg='api', **f):
            r = row(sv, msg, _id='bb9d%04x-fdf4-11f1-8000-000000000001' % n, timestamp='2026-12-19T03:24:%06.3fZ' % sec, **f); r['index'] = 'i'; return r
        api = lambda n, sv, sec, url, ms: log(n, sv, sec, api_url=url, api_method='POST', api_status='SUCCESS', duration_ms=ms)
        rows = [api(1,'pos',19.0,'http://10.0.0.8/pos/api/pos/print',9000),   # cha
                api(2,'som',15.0,'http://10.0.0.9/som/api/a',5000), log(3,'som',14.0,'[A] db=4000ms'),
                api(4,'price',18.9,'http://10.0.0.7/price/api/b',3000), log(5,'price',18.5,'[B] rule=2500ms')]
        base = 1797650640000   # 03:24:00
        with patch.object(ui,'gl',side_effect=lambda *a: response(rows if RID in a[5] else [])):
            som = ui.slow_points('demo', RID, base+10000, base+15000, {'i/bb9d0001-fdf4-11f1-8000-000000000001','i/bb9d0004-fdf4-11f1-8000-000000000001'})
            price = ui.slow_points('demo', RID, base+15900, base+18900, {'i/bb9d0001-fdf4-11f1-8000-000000000001','i/bb9d0002-fdf4-11f1-8000-000000000001'})
        self.assertEqual([(p['sv'],p['ms']) for p in som['points']], [('som',5000),('som',4000)])
        self.assertEqual([(p['sv'],p['ms']) for p in price['points']], [('price',3000),('price',2500)])

    def test_scoped_process_stays_in_selected_streams(self):
        for scoped, want in ((True, ('s1','')), (False, ('',''))):
            with patch.object(ui,'gl',return_value=response([main()])) as client:
                d = data(ui.search_page('demo','s1','POS','','1 giờ',RID,RID,scoped=scoped))
            self.assertEqual(client.call_args[0][2:4], want)
            self.assertEqual(d['T'][0]['issue'], 'Đang lọc service' if scoped else '')


if __name__=='__main__':
    unittest.main()
