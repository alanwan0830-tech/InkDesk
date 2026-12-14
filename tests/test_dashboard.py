import json,time
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from paper.codex import select_usage,task_state
from paper.hook import reduce_event
from paper.data import parse_yahoo,forecast_hours
from paper.render import render_svg,GLYPHS,reset_label
from paper import common

def test_weekly_in_primary_and_no_fake_five_hour():
    assert select_usage({'rateLimitsByLimitId':{'codex':{'primary':{'windowDurationMins':10080,'usedPercent':51,'resetsAt':123}}}})['used']==51
    assert select_usage({'rateLimits':{'primary':{'windowDurationMins':300,'usedPercent':0}}}) == {
        'short': {'remaining': 100, 'resets_at': None}}

@pytest.mark.parametrize('reverse', [True, False])
def test_codex_windows_by_duration(reverse):
    windows = [{'windowDurationMins': 300, 'usedPercent': 100, 'resetsAt': 111},
               {'windowDurationMins': 10080, 'usedPercent': 23, 'resetsAt': 222}]
    if reverse: windows.reverse()
    bucket = dict(zip(('primary', 'secondary'), windows))
    data = select_usage({'rateLimitsByLimitId': {'codex': bucket}})
    assert data == {'used': 23, 'duration_minutes': 10080, 'resets_at': 222,
                    'short': {'remaining': 0, 'resets_at': 111}}

@pytest.mark.parametrize('duration,used', [(43200, 1), (300, True), (300, -1), (10080, 101),
                                          (300, float('nan')), (10080, None)])
def test_invalid_limits(duration, used):
    with pytest.raises(ValueError):
        select_usage({'rateLimits': {'primary': {'windowDurationMins': duration, 'usedPercent': used}}})

def test_codex_short_only():
    now = datetime(2026, 12, 14, 9, tzinfo=ZoneInfo('Asia/Shanghai'))
    data = {'short': {'remaining': 17, 'resets_at': now.timestamp()+3600}}
    svg = render_svg({'usage': {'ok': True, 'data': data}}, now).split('Codex')[-1].split('Antigravity')[0]
    assert '周剩余' in svg and '>--<' in svg and '17%' in svg and '10:00 重置' in svg
    assert '暂无数据' not in svg

def test_invalid_cached_reset_does_not_break_dashboard():
    now = datetime(2026, 12, 14, 9, tzinfo=ZoneInfo('Asia/Shanghai'))
    data = {'used': 25, 'resets_at': 1797300000000}
    svg = render_svg({'usage': {'ok': False, 'data': data}}, now).split('Codex')[-1].split('Antigravity')[0]
    assert '75%' in svg and '缓存' in svg and '重置时间暂无' in svg

def test_other_limit_id_is_not_codex():
    bucket = {'limitId': 'other', 'primary': {'windowDurationMins': 300, 'usedPercent': 1}}
    with pytest.raises(ValueError):
        select_usage({'rateLimits': bucket})

def test_independent_reset_dates_across_midnight():
    now = datetime(2026, 12, 14, 22, tzinfo=ZoneInfo('Asia/Shanghai'))
    data = select_usage({'rateLimits': {
        'primary': {'windowDurationMins': 300, 'usedPercent': 0, 'resetsAt': now.timestamp()+3600},
        'secondary': {'windowDurationMins': 10080, 'usedPercent': 100, 'resetsAt': now.timestamp()+86400},
    }})
    svg = render_svg({'usage': {'ok': True, 'data': data}}, now).split('Codex')[-1].split('Antigravity')[0]
    week, short = svg.split('5h 剩余')
    assert '>0%<' in week and '12/15 22:00 重置' in week
    assert '>100%<' in short and '23:00 重置' in short

def test_change_uses_previous_session_not_range_start():
    payload={'chart':{'result':[{'meta':{'currency':'USD','regularMarketPrice':110,'regularMarketTime':1704240000,'exchangeTimezoneName':'UTC','chartPreviousClose':50},'timestamp':[1704067200,1704153600,1704240000],'indicators':{'quote':[{'close':[90,100,110]}]}}]}}
    assert parse_yahoo(payload,'X','USD')['change']==pytest.approx(10)

def test_missing_close_is_unknown_not_zero():
    payload={'chart':{'result':[{'meta':{'currency':'USD','regularMarketPrice':110,'regularMarketTime':1704240000,'chartPreviousClose':50}}]}}
    assert parse_yahoo(payload,'X','USD')['change'] is None

def test_approval_is_not_completion_and_hooks_never_decide():
    event={'session_id':'abc','cwd':'/tmp/Paper','hook_event_name':'PermissionRequest'}
    row=reduce_event(None,event,100)
    assert row['state']=='approval'
    assert 'decision' not in row
    row=reduce_event(row,{**event,'hook_event_name':'PostToolUse'},101)
    assert row['state']=='running'
    row=reduce_event(row,{**event,'hook_event_name':'Stop'},102)
    assert row['state']=='completed'

def test_child_cannot_finish_parent():
    row={'state':'running'}
    assert reduce_event(row,{'hook_event_name':'Stop','agent_id':'sub'},100)==row

def test_async_input_does_not_claim_execution_blocked():
    assert reduce_event(None,{'hook_event_name':'PreToolUse','tool_name':'request_user_input_async'},100)['state']=='running'

def test_forecast_crosses_midnight_and_is_future_only():
    now=datetime(2026,11,7,23,30,tzinfo=ZoneInfo('Asia/Shanghai'))
    h={'time':['2026-11-07T23:00','2026-11-08T00:00','2026-11-08T03:00','2026-11-08T06:00','2026-11-08T09:00'], 'temperature_2m':[1,2,3,4,5],'weather_code':[0]*5}
    assert [x['time'] for x in forecast_hours({'hourly':h},now)]==['00:00','03:00','06:00','09:00']

def test_no_data_renders_without_demo_prices_or_usage():
    svg=render_svg({},datetime(2026,11,8,tzinfo=ZoneInfo('Asia/Shanghai')))
    assert '任务通知未连接' not in svg and 'Antigravity' in svg and '暂无数据' in svg
    assert '73,635' not in svg and '21%' not in svg
    for digit in '0123456789':assert len(GLYPHS[digit])==12

def test_cache_failure_keeps_original_timestamp(tmp_path,monkeypatch):
    monkeypatch.setattr(common,'RUNTIME',tmp_path)
    good=common.cached_source('x',lambda:{'price':5})
    def bad():raise ValueError('network error')
    cached=common.cached_source('x',bad)
    assert not cached['ok'] and cached['data']==good['data'] and cached['fetched_at']==good['fetched_at']

def test_expired_reset_is_not_fake_new_window():
    now=datetime(2026,11,8,tzinfo=ZoneInfo('Asia/Shanghai'))
    assert '待更新' in reset_label(now.timestamp()-10,now)

def test_stale_event_does_not_claim_running(tmp_path,monkeypatch):
    from paper import codex
    monkeypatch.setattr(codex,'RUNTIME',tmp_path)
    (tmp_path/'events.json').write_text(json.dumps({'threads':{'a':{'state':'running','cwd':'/anything','updated_at':10}}}))
    result=codex.task_state({'scope':'all','event_stale_seconds':60},now=1000)
    assert result['selected']['state']=='stale' and result['running']==0

def test_hmi_never_deletes_unowned_designs(tmp_path,monkeypatch):
    from paper import hmi
    monkeypatch.setattr(hmi,'RUNTIME',tmp_path)
    client=object.__new__(hmi.HmiClient);client.key='test'
    calls=[];page_ids=iter([101,102,103,104])
    def request(method,path,body=None):
        calls.append((method,path,body))
        if path.endswith('/device/list'):return [{'id':1234,'mac_address':'TEST'}]
        if path.endswith('/playlist'):return {'id':20}
        if path.endswith('/oss/upload'):return {'url':'https://example.com/frame.png'}
        if path.endswith('/page') and method=='POST':return {'ids':[next(page_ids)]}
        if path.endswith('/deploy'):
            assert body=={'mode':'refresh','playlist_id':20,'mac_addresses':['TEST']}
            return {'devices':[{'mac_address':'TEST','playlist_id':20}]}
        return True
    client.request=request
    for _ in range(4):client.deploy_once(b'png',1234)
    deletes=[body['id'] for method,path,body in calls if method=='DELETE']
    assert deletes==[101]
    manifest=json.loads((tmp_path/'hmi.json').read_text())
    assert manifest['owned_page_ids']==[102,103,104]

def test_hmi_failure_preserves_existing_page(tmp_path,monkeypatch):
    from paper import hmi
    monkeypatch.setattr(hmi,'RUNTIME',tmp_path)
    client=object.__new__(hmi.HmiClient);client.key='test';calls=[]
    def request(method,path,body=None):
        calls.append((method,path))
        if path.endswith('/device/list'):return [{'id':1,'mac_address':'TEST'}]
        if path.endswith('/playlist'):return {'id':20}
        if path.endswith('/oss/upload'):return {'url':'https://example.com/frame.png'}
        if path.endswith('/page'):return {'ids':[100]}
        if path.endswith('/deploy'):raise TimeoutError()
        return True
    client.request=request
    with pytest.raises(TimeoutError):client.deploy_once(b'png',1)
    assert not any(method=='DELETE' for method,path in calls)
    assert 'last_sent_at' not in json.loads((tmp_path/'hmi.json').read_text())

def test_hmi_photo_survives_repeated_dashboard_refresh(tmp_path,monkeypatch):
    from paper import hmi
    monkeypatch.setattr(hmi,'RUNTIME',tmp_path)
    state={'owner':'paper-dashboard','device_id':1,'playlist_id':20,
           'extra_page_ids':[900],'owned_page_ids':[900,101,102,103]}
    (tmp_path/'hmi.json').write_text(json.dumps(state))
    client=object.__new__(hmi.HmiClient);client.key='test';calls=[]
    def request(method,path,body=None):
        calls.append((method,path,body))
        if path.endswith('/device/list'):return [{'id':1,'mac_address':'TEST'}]
        if path.endswith('/oss/upload'):return {'url':'https://example.com/frame.png'}
        if path.endswith('/page') and method=='POST':return {'ids':[104]}
        if path.endswith('/deploy'):return {'devices':[{'mac_address':'TEST','playlist_id':20}]}
        return True
    client.request=request
    client.deploy_once(b'png',1)
    pages=next(body['pages'] for _,path,body in calls if path.endswith('/upsert_pages'))
    assert pages==[{'id':104,'sort':0},{'id':900,'sort':1}]
    assert not any(method=='DELETE' and body['id']==900 for method,_,body in calls)
    assert json.loads((tmp_path/'hmi.json').read_text())['extra_page_ids']==[900]

def test_retired_cat_setting_keeps_original_archives(tmp_path,monkeypatch):
    from paper import hmi
    monkeypatch.setattr(hmi,'RUNTIME',tmp_path)
    state={'owner':'paper-dashboard','device_id':1,'playlist_id':20,
           'extra_page_ids':[900,901],'owned_page_ids':[99,100,101,102], 'cat_page_id':99, 'cat_screen_enabled':True}
    (tmp_path/'hmi.json').write_text(json.dumps(state))
    client=object.__new__(hmi.HmiClient);calls=[];ids=iter([103,104,105,106])
    def request(method,path,body=None):
        calls.append((method,path,body))
        if path.endswith('/device/list'):return [{'id':1,'mac_address':'TEST'}]
        if path.endswith('/oss/upload'):return {'url':'https://example.com/frame.png'}
        if path.endswith('/page') and method=='POST':return {'ids':[next(ids)]}
        if path.endswith('/deploy'):return {'devices':[{'mac_address':'TEST','playlist_id':20}]}
        return True
    client.request=request
    client.deploy_once(b'png',1);client.deploy_once(b'new',1)
    pages=[body['pages'] for _,path,body in calls if path.endswith('/upsert_pages')]
    assert pages[-1]==[{'id':104,'sort':0},{'id':900,'sort':1},{'id':901,'sort':2}]
    assert sum(path.endswith('/oss/upload') for _,path,_ in calls)==2
    assert not any(method=='DELETE' and body['id'] in [99,900,901,104] for method,_,body in calls)

def test_single_page_preserves_archived_screens(tmp_path,monkeypatch):
    from paper import hmi
    monkeypatch.setattr(hmi,'RUNTIME',tmp_path)
    state={'owner':'paper-dashboard','device_id':1,'playlist_id':20,
           'extra_page_ids':[],'owned_page_ids':[900,101,102,103],
           'archived_page_ids':[900,901,902],'cat_screen_enabled':False}
    (tmp_path/'hmi.json').write_text(json.dumps(state))
    client=object.__new__(hmi.HmiClient);calls=[]
    def request(method,path,body=None):
        calls.append((method,path,body))
        if path.endswith('/device/list'):return [{'id':1,'mac_address':'TEST'}]
        if path.endswith('/oss/upload'):return {'url':'https://example.com/frame.png'}
        if path.endswith('/page') and method=='POST':return {'ids':[104]}
        if path.endswith('/deploy'):return {'devices':[{'mac_address':'TEST','playlist_id':20}]}
        return True
    client.request=request
    client.deploy_once(b'png',1)
    pages=next(body['pages'] for _,path,body in calls if path.endswith('/upsert_pages'))
    assert pages==[{'id':104,'sort':0}]
    assert not any(method=='DELETE' and body['id'] in [900,901,902] for method,_,body in calls)

@pytest.mark.parametrize('status,last_seen',[(3,100000),(1,1000),(1,None),(0,100000)])
def test_sleeping_device_never_replaces_playlist(tmp_path,monkeypatch,status,last_seen):
    from paper import hmi
    monkeypatch.setattr(hmi,'RUNTIME',tmp_path)
    monkeypatch.setattr(hmi.time,'time',lambda:100)
    state={'owner':'paper-dashboard','device_id':1,'playlist_id':20,'publish_only_when_awake':True}
    (tmp_path/'hmi.json').write_text(json.dumps(state))
    client=object.__new__(hmi.HmiClient);calls=[]
    def request(method,path,body=None):
        calls.append(method)
        return [{'id':1,'mac_address':'TEST','online_status':status,'last_seen':last_seen}]
    client.request=request
    with pytest.raises(hmi.DeviceNotAwake):client.deploy_once(b'png',1)
    assert calls==['GET']
    assert json.loads((tmp_path/'hmi.json').read_text())==state

def test_awake_report_gate(monkeypatch):
    from paper import hmi
    monkeypatch.setattr(hmi.time,'time',lambda:100)
    object.__new__(hmi.HmiClient).require_awake({'online_status':1,'last_seen':99000})


def test_dashboard_font_without_optional_install(tmp_path, monkeypatch):
    from paper import render
    monkeypatch.setattr(render.sys, 'platform', 'darwin')
    monkeypatch.setattr(render, 'ROOT', tmp_path)
    monkeypatch.setenv('HOME', str(tmp_path))
    render.load_dashboard_font.cache_clear()
    try:
        assert render.load_dashboard_font() == 'PingFang SC'
        svg = render.render_svg({}, datetime(2026, 12, 11))
        assert 'font-family="PingFang SC"' in svg and 'MiSans' not in svg
    finally:
        render.load_dashboard_font.cache_clear()
