"""gl.py giả để chụp ảnh giao diện mà không cần Graylog thật: trả dữ liệu bịa, ổn định giữa các lần chạy.
Dùng: chép gl-ui.py, gl-workspace.css, gl-explorer.js cạnh file này rồi chạy với HOME trỏ vào thư mục tạm có .config/gl/partners."""
import datetime, json, random, re, sys, uuid

a = sys.argv[1:] + [''] * 6
random.seed(7)
SEP = '   —   '
APPS = ['order-service', 'payment-service', 'catalog-service', 'notify-service']
APIS = [('order-service', 'POST', '/api/orders', 'Tạo đơn hàng'), ('order-service', 'GET', '/api/orders/search', 'Tìm đơn hàng'),
        ('order-service', 'GET', '/api/orders/detail', 'Chi tiết đơn hàng'), ('payment-service', 'POST', '/api/payments/charge', 'Thanh toán'),
        ('payment-service', 'POST', '/api/payments/refund', 'Hoàn tiền'), ('catalog-service', 'GET', '/api/products/price', 'Lấy giá sản phẩm'),
        ('catalog-service', 'GET', '/api/products/stock', 'Kiểm tra tồn kho'), ('notify-service', 'POST', '/api/notify/sms', 'Gửi SMS')]
# Hành trình của một mã chứng từ: (phút trước, service, đường dẫn, mô tả, ms, trạng thái, câu trả lời, người)
DOC = 'DH-2612-00048'
TRIP = [(61, 'order-service', '/api/orders/create', 'Tạo đơn hàng', 88, 'SUCCESS', '', 'thu.nguyen'), (59, 'order-service', '/api/orders/update-customer', 'Cập nhật khách', 241, 'SUCCESS', '', 'thu.nguyen'),
        (58, 'order-service', '/api/orders/detail', 'Chi tiết đơn', 64, 'SUCCESS', '', 'thu.nguyen'), (57, 'order-service', '/api/orders/add-item', 'Thêm sản phẩm', 312, 'SUCCESS', '', 'thu.nguyen'),
        (56, 'catalog-service', '/api/orders/list-extra-promotions', 'Khuyến mãi thêm', 143, 'SUCCESS', '', 'thu.nguyen'), (55, 'order-service', '/api/orders/apply-voucher', 'Áp dụng voucher', 97, 'SUCCESS', '', 'thu.nguyen'),
        (52, 'payment-service', '/api/orders/deposit', 'Đặt cọc', 684, 'SUCCESS', 'Đã nhận cọc 500.000đ', 'thu.nguyen'), (50, 'order-service', '/api/orders/send', 'Gửi đơn', 1420, 'SUCCESS', 'Đã gửi đơn hàng cho khách qua SMS', 'thu.nguyen'),
        (47, 'order-service', '/api/orders/detail', 'Chi tiết đơn', 58, 'SUCCESS', '', 'minh.tran'), (41, 'order-service', '/api/orders/detail', 'Chi tiết đơn', 71, 'SUCCESS', '', 'minh.tran'),
        (38, 'order-service', '/api/orders/add-item', 'Thêm sản phẩm', 206, 'BUSINESS_ERROR', 'Đơn đã gửi khách chỉ được giảm số lượng. Muốn thêm sản phẩm, vui lòng tạo đơn mới.', 'minh.tran'),
        (12, 'order-service', '/api/orders/search', 'Tìm đơn', 83, 'SUCCESS', '', 'lan.pham'), (9, 'order-service', '/api/orders/print', 'In đơn', 3180, 'SUCCESS', '', 'minh.tran')]
# Một request có thời gian khớp nhau (con nằm trong cha) cho ảnh Cây API: (span, cha, service, API, mô tả, bắt đầu, ms, trạng thái, response)
FLOW_ID = uuid.uuid5(uuid.NAMESPACE_DNS, 'flow').hex
FLOW = [('a', '', 'order-service', 'POST', '/api/orders', 'Tạo đơn hàng', 0, 1840, 'SUCCESS', {'code': 0, 'data': {'orderId': 'DH-2612-00051', 'total': 45470000}}),
        ('b', 'a', 'catalog-service', 'GET', '/api/products/price', 'Lấy giá sản phẩm', 40, 148, 'SUCCESS', {'code': 0}),
        ('c', 'a', 'promotion-service', 'POST', '/api/promotions/apply', 'Tính khuyến mãi', 210, 310, 'SUCCESS', {'code': 0, 'data': {'discount': 3150000}}),
        ('d', 'c', 'rule-service', 'POST', '/api/rules/evaluate', 'Chạy luật khuyến mãi', 250, 192, 'SUCCESS', {'code': 0}),
        ('e', 'a', 'catalog-service', 'GET', '/api/products/stock', 'Kiểm tra tồn kho', 560, 79, 'ERROR', {'code': 'VALIDATION_ERROR', 'message': 'Batch size exceeds maximum allowed (100)', 'received': 124}),
        ('f', 'a', 'payment-service', 'POST', '/api/payments/charge', 'Thanh toán', 690, 1060, 'SUCCESS', {'code': 0}),
        ('g', 'a', 'notify-service', 'POST', '/api/notify/sms', 'Gửi SMS', 1770, 45, 'SUCCESS', {'code': 0})]
now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M:%S.') + '%03dZ' % (t.microsecond // 1000)

if a[0] == '_streams':
    print('\n'.join(s + SEP + '%024x' % i for i, s in enumerate(APPS, 1)))
elif a[0] == '_agg':
    apis = [x for x in APIS if not a[3] or x[0] == a[3]]
    api, app, st, slow, last = [], {}, {}, [], []
    why = {'BUSINESS_ERROR': ['Sản phẩm đã hết hàng', 'Mã giảm giá đã hết hạn', 'Số dư ví không đủ'], 'ERROR': ['Internal error', 'Read timed out']}
    err, r2 = {}, random.Random(3)   # bộ ngẫu nhiên riêng: không làm lệch các số còn lại
    for i, (sv, _, path, _) in enumerate(apis):
        for s, n in (('SUCCESS', random.randint(40, 900)), ('BUSINESS_ERROR', random.choice([0, 0, 3, 12, 31])), ('ERROR', random.choice([0, 0, 0, 2, 9]))):
            if n: api.append([path, s, n]); app[sv, s] = app.get((sv, s), 0) + n; st[s] = st.get(s, 0) + n
            for w, k in zip((why.get(s) or [])[i % 2:], (n - n // 3, n // 3)):
                if k: err.setdefault((s, w), []).append([sv, path, k, (now - datetime.timedelta(seconds=r2.randint(1, 3000))).timestamp() * 1000])
        if i % 2 == 0: slow.append([path, random.randint(1, 40)])
        last.append([path, (now - datetime.timedelta(seconds=random.randint(1, 3000))).timestamp() * 1000])
    time = [[iso(now - datetime.timedelta(seconds=30 * i)), dict((s, max(0, int(n / 120 * random.uniform(.3, 1.9)))) for s, n in st.items())] for i in range(120, 0, -1)]
    print(json.dumps({'st': sorted(st.items(), key=lambda x: -x[1]), 'api': api, 'slow': slow, 'app': [[k[0], k[1], n] for k, n in app.items()],
                      'last': last, 'time': time, 'slowq': 'duration_ms:>=' + (a[5] or '1000'),
                      'err': sorted(([k[0], k[1], sum(x[2] for x in v), '"%s"' % k[1], sorted(v, key=lambda x: -x[2])] for k, v in err.items()), key=lambda x: -x[2])}))
elif a[0] in ('_search', '_msg'):
    msgs = []
    for i in range(14):
        tid = str(uuid.UUID(int=random.getrandbits(128), version=4))
        t = now - datetime.timedelta(seconds=40 * i + random.randint(0, 30))
        steps = random.sample(APIS, random.randint(2, 4))
        bad = i in (2, 9)
        for n, (sv, method, path, desc) in enumerate(steps, 1):
            status = ('BUSINESS_ERROR' if i == 2 else 'ERROR') if bad and n == len(steps) else 'SUCCESS'
            dur = random.randint(12, 180) * (9 if i == 5 else 1)
            body = {'orderId': 'DH%06d' % random.randint(1, 999999), 'quantity': random.randint(1, 5)}
            resp = {'code': 0, 'data': body} if status == 'SUCCESS' else {'code': 4001, 'message': 'Sản phẩm đã hết hàng'} if i == 2 else {'code': 500, 'message': 'Internal error'}
            msgs.append({'timestamp': iso(t + datetime.timedelta(milliseconds=70 * (len(steps) - n))), 'application': sv, 'level': 6 if status == 'SUCCESS' else 3, 'trace_id': tid,
                         # v2: span cha-con cho Cây API (bước cuối là API đầu vào), thread cho Log lân cận
                         'spanId': '%s-%d' % (tid[:8], n), 'parentSpanId': '' if n == len(steps) else '%s-%d' % (tid[:8], len(steps)), 'is_root': n == len(steps), 'threadName': 'http-nio-%d' % (i % 4),
                         'message': '== INFO API ==\nTrace ID: %s\nStep: %d\nURL: %s http://%s:8080%s\nDescription: %s\nHeaders: {"content-type":"application/json"}\nRequest Body: %s\n'
                                    'Duration: %d ms\nStatus: %s\nResponse: %s\n=====' % (tid, n, method, sv, path, desc, json.dumps(body), dur, status, json.dumps(resp, ensure_ascii=False))})
        if i == 9:
            msgs.append({'timestamp': iso(t + datetime.timedelta(milliseconds=30)), 'application': steps[-1][0], 'level': 3, 'trace_id': tid, 'message': 'Charge failed, retry 3/3',
                         'exceptionClass': 'java.net.SocketTimeoutException', 'exceptionMessage': 'Read timed out'})
    for n, (span, parent, sv, method, path, desc, at, dur, status, resp) in enumerate(FLOW, 1):
        msgs.append({'timestamp': iso(now + datetime.timedelta(milliseconds=at + dur - 9000)), 'application': sv, 'level': 6 if status == 'SUCCESS' else 3, 'trace_id': FLOW_ID, 'spanId': span, 'parentSpanId': parent, 'is_root': not parent,
                     'threadName': 'http-nio-1', 'username': 'thu.nguyen', 'store_id': '12',
                     'message': '== INFO API ==\nTrace ID: %s\nStep: %d\nURL: %s http://%s:8080%s\nDescription: %s\nHeaders: {"content-type":"application/json"}\nRequest Body: {"items":62}\nDuration: %d ms\nStatus: %s\nResponse: %s\n====='
                                % (FLOW_ID, n, method, sv, path, desc, dur, status, json.dumps(resp, ensure_ascii=False))})
    for i, (ago, sv, path, desc, dur, status, said, user) in enumerate(TRIP):
        tid = uuid.uuid5(uuid.NAMESPACE_DNS, DOC + str(i)).hex
        if DOC in a[5] or tid in a[5]:
            msgs.append({'timestamp': iso(now - datetime.timedelta(minutes=ago)), 'application': sv, 'level': 6 if status == 'SUCCESS' else 3, 'trace_id': tid, 'username': user, 'store_id': '12', 'is_root': True,
                         'message': '== INFO API ==\nTrace ID: %s\nStep: 1\nURL: POST http://%s:8080%s\nDescription: %s\nHeaders: {}\nRequest Body: {"orderCode":"%s"}\nDuration: %d ms\nStatus: %s\nResponse: %s\n====='
                                    % (tid, sv, path, desc, DOC, dur, status, json.dumps({'message': said}, ensure_ascii=False))})
    for n, m in enumerate(msgs): m['_id'] = '%08x-demo' % n   # index/_id: nút Log gốc, Log lân cận
    if a[0] == '_msg':
        print(json.dumps({'message': {'fields': next(m for m in msgs if m['_id'] == a[3])}})); sys.exit()
    ids = set(re.findall(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', a[5]))   # câu tìm theo ID của v2: ("id" OR trace_id:"id" …)
    ids |= set(re.findall(r'[0-9a-f]{32}', a[5]))
    if DOC in a[5]: ids = {m['trace_id'] for m in msgs if DOC in m['message']}
    msgs = sorted((m for m in msgs if not ids or m['trace_id'] in ids), key=lambda m: m['timestamp'], reverse=True)
    print(json.dumps({'messages': [{'index': 'graylog_0', 'message': m} for m in msgs[int(a[6] or 0):]], 'total_results': len(msgs)}))
else:
    print('demo')
