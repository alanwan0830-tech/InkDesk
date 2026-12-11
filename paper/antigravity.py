"""Read subscription quota from the logged-in Antigravity CLI."""
import json
import math
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from .common import cached_source


def parse_usage(payload):
    if payload.get('status') != 'SUCCESS':
        raise ValueError('Quota request failed')
    windows = {}
    for group in payload['command']['data']['groups']:
        for bucket in group['buckets']:
            key = bucket['id']
            if key not in ('gemini-weekly', 'gemini-5h', '3p-weekly', '3p-5h'):
                continue
            fraction = bucket.get('remaining_fraction')
            if type(fraction) not in (int, float) or not math.isfinite(fraction) or not 0 <= fraction <= 1:
                continue
            reset = bucket.get('reset_time')
            try:
                parsed = datetime.fromisoformat(reset) if isinstance(reset, str) else None
                stamp = parsed.timestamp() if parsed and parsed.tzinfo else None
            except (ValueError, OverflowError, OSError):
                stamp = None
            windows[key] = {'remaining': 100 * fraction, 'resets_at': stamp if stamp and stamp > 0 else None}
    if not windows:
        raise ValueError('Antigravity quota unavailable')
    return windows


def fetch():
    cli = shutil.which('agy') or str(Path.home() / '.local/bin/agy')
    result = subprocess.run([cli, 'usage', '--json'], capture_output=True, timeout=35, check=True)
    return parse_usage(json.loads(result.stdout))


def usage():
    return cached_source('antigravity_usage', fetch)
