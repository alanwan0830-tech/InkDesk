import pytest
from paper.antigravity import parse_usage


def response(*buckets):
    return {'status': 'SUCCESS', 'command': {'data': {'groups': [{'buckets': buckets}]}}}


def test_quota_selects_both_groups_preserves_zero_and_ignores_placeholder_reset():
    result = parse_usage(response(
        {'id': '3p-weekly', 'remaining_fraction': 1},
        {'id': '3p-5h', 'remaining_fraction': .66},
        {'id': 'unknown', 'remaining_fraction': .25},
        {'id': 'gemini-weekly', 'remaining_fraction': 0, 'reset_time': '2026-12-15T07:49:02Z'},
        {'id': 'gemini-5h', 'remaining_fraction': 1, 'reset_time': '1970-01-01T00:00:00Z'},
    ))
    assert result == {'3p-weekly': {'remaining': 100, 'resets_at': None},
                      '3p-5h': {'remaining': 66, 'resets_at': None},
                      'gemini-weekly': {'remaining': 0, 'resets_at': 1797320942},
                      'gemini-5h': {'remaining': 100, 'resets_at': None}}


@pytest.mark.parametrize('fraction', [None, True, -1, 1.01, float('nan')])
def test_missing_or_invalid_quota_is_unavailable(fraction):
    with pytest.raises(ValueError):
        parse_usage(response({'id': 'gemini-weekly', 'remaining_fraction': fraction}))

def test_old_gemini_only_snapshot_never_supplies_claude_quota():
    from datetime import datetime, timezone
    from paper.render import render_svg
    source = {'ok': True, 'data': {'gemini-weekly': {'remaining': 39}}}
    svg = render_svg({'antigravity': source}, datetime.now(timezone.utc))
    claude = svg.split('>Claude</text>')[1].split('5 小时')[0]
    assert '39%' in svg and '39%' not in claude and '暂无数据' in claude


@pytest.mark.parametrize('used', [0, 5, 59, 100, None])
def test_weekly_bar_fills_only_known_remaining_quota(used):
    from datetime import datetime, timezone
    from xml.etree import ElementTree
    from paper.render import Canvas, draw_quota_panel
    canvas = Canvas()
    draw_quota_panel(canvas, {'usage': {'ok': True, 'data': {'used': used}}}, datetime.now(timezone.utc))
    svg = canvas.svg()
    root = ElementTree.fromstring(svg)
    tracks = root.findall('.//{*}rect[@fill="white"]')
    fills = root.findall('.//{*}rect[@fill="black"]')
    assert len([rect for rect in tracks if rect.get('stroke')=='black']) == 3
    if used is None or used == 100:
        assert not fills
        assert ('>0%</text>' in svg) == (used == 100)
    else:
        assert len(fills) == 1
        assert fills[0].get('x') == '555' and fills[0].get('height') == '10'
        assert f'>{100-used}%</text>' in svg
        assert int(fills[0].get('width')) == round(210*(100-used)/100)


def test_quota_panel_displays_five_hour_remaining_and_its_reset():
    from datetime import datetime, timezone
    from paper.render import Canvas, draw_quota_panel
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    reset = now.timestamp() + 3600
    sample = {
        'usage': {'ok': False, 'fetched_at': now.timestamp(), 'data': {'used': 12}},
        'antigravity': {'ok': True, 'data': {
            '3p-weekly': {'remaining': 100, 'resets_at': None},
            '3p-5h': {'remaining': 0, 'resets_at': reset},
        }},
    }
    canvas = Canvas()
    draw_quota_panel(canvas, sample, now)
    svg = canvas.svg()
    assert '缓存' in svg and '5h 剩余' in svg and '>0%<' in svg and svg.count('01:00 重置') == 1
    assert all(label not in svg for label in ('OpenAI', 'Gemini', 'GPT 共享', '重置时间暂无', 'AI 周剩余额度'))


@pytest.mark.parametrize('reset', ['unknown', '2026-12-12T00:00:00', 123])
def test_invalid_reset_preserves_valid_fraction(reset):
    parsed = parse_usage(response({'id': '3p-weekly', 'remaining_fraction': .5, 'reset_time': reset}))
    assert parsed['3p-weekly'] == {'remaining': 50, 'resets_at': None}
