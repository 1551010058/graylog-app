# chạy: python3 test_gl.py — kiểm tra việc đổi giá trị status (mã HTTP / level) về 3 nhóm của Dashboard
import importlib.util, os
s = importlib.util.spec_from_file_location('glmod', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'graylog_app', 'gl.py'))
g = importlib.util.module_from_spec(s); s.loader.exec_module(g)
assert [g.bucket('level', x) for x in ('3', '4', '6')] == ['ERROR', 'BUSINESS_ERROR', 'SUCCESS']
assert [g.bucket('http_status', x) for x in ('200', '404.0', '503', 'OK')] == ['SUCCESS', 'BUSINESS_ERROR', 'ERROR', 'OK']
assert g.bucket('api_status', '500') == '500'
assert g.why('{"message":"","toastMessage":"Hết hàng\\nchi tiết","errorReason":"E1"}') == ('Hết hàng', '"Hết hàng"')
assert g.why('{"error":true,"errorReason":"no.map"}')[0] == 'no.map' and g.why('<html>502 "x"</html>') == ('<html>502 "x"</html>', '"<html>502 \\"x\\"</html>"')
# chi phí AI: câu hỏi tiếp không tính trùng các câu trước; không chắc thì thôi, không đoán
u = lambda usd, read, **k: {'claude-haiku-4-5-20251001': dict(costUSD=usd, inputTokens=9, cacheCreationInputTokens=47, cacheReadInputTokens=read, outputTokens=55, **k)}
log = '{"type":"assistant"}\nrác\n' + g.json.dumps({'type': 'result', 'duration_ms': 1500, 'total_cost_usd': .1, 'modelUsage': u(.1, 9999), 'model_usage_since_last_result': u(.005, 100)})
c = g.ai_cost(g.ai_result(log), True)
assert (c['usd'], c['in'], c['write'], c['read'], c['out'], c['ms']) == (.005, 9, 47, 100, 55, 1500)
assert g.ai_cost({'modelUsage': u(.1, 1)}, True) is None and g.ai_cost({'modelUsage': u(.1, 1)}, False)['usd'] == .1
assert g.ai_cost({'modelUsage': u(.1, 1, costBasis='unknown')}, False)['usd'] is None and g.ai_cost(None, False) is None
print('ok')
