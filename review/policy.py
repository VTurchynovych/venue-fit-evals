"""Classify a proposed call using fictional evidence. Local, read-only decisions."""
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
import re

RULES = ('hours', 'calls', 'quiet')
CODES = ('FIT', 'ASK', 'SKIP')
DAY = timedelta(days=1)
MIN = timedelta(minutes=1)


def parse_instant(value):
    """The input is a UTC minute, so even repeated local hours are unambiguous."""
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\dZ', value):
        raise ValueError('Use YYYY-MM-DDTHH:MMZ')
    return datetime.fromisoformat(value[:-1]).replace(tzinfo=timezone.utc)


def clock(text):
    if not isinstance(text, str) or not re.fullmatch(r'\d\d:\d\d', text):
        raise ValueError('Local clock must use HH:MM')
    t = time.fromisoformat(text)
    return 60 * t.hour + t.minute


def inside(minute, periods):
    """Opening periods start on a weekday and may spill into the following day."""
    local = minute.hour * 60 + minute.minute
    for day, start, end in periods:
        if minute.weekday() == day and start <= local < end:
            return True
        if (minute.weekday() - 1) % 7 == day and local + 1440 < end:
            return True
    return False


def read_periods(raw):
    if not isinstance(raw, list):
        raise ValueError('Weekly hours must be a list')
    result = []
    for period in raw:
        if not isinstance(period, list) or len(period) != 3:
            raise ValueError('Expected [weekday, open, close]')
        day, start, end = period
        if type(day) is not int or day not in range(7):
            raise ValueError('Monday is 0, Sunday is 6')
        start, end = clock(start), clock(end)
        if end == start:
            raise ValueError('An empty interval is ambiguous')
        result.append((day, start, end if end > start else end + 1440))
    return result


def decide(example, max_days=30):
    """SKIP wins over ASK. A call needs positive evidence for all three checks."""
    if type(max_days) is not int or max_days < 0:
        raise ValueError('Invalid age limit')
    start = parse_instant(example['start'])
    as_of = parse_instant(example['as_of'])
    length = example['minutes']
    if type(length) is not int or not 1 <= length <= 180:
        raise ValueError('Use a duration of 1 to 180 minutes')
    if as_of > start:
        raise ValueError('Evidence cutoff is after the start')
    zone = ZoneInfo(example['zone'])
    last = start + length * MIN
    local = [(start + i * MIN).astimezone(zone) for i in range(length)]
    evidence = example['evidence']
    if not isinstance(evidence, list):
        raise ValueError('Evidence must be a list')
    by_kind = {key: [] for key in RULES}
    ids = set()
    for row in evidence:
        if (not isinstance(row, dict) or row.get('kind') not in RULES
                or not isinstance(row.get('id'), str) or not row['id'].strip()
                or row['id'] in ids):
            raise ValueError('Unknown evidence or duplicate ID')
        ids.add(row['id'])
        by_kind[row['kind']].append(row)
    checks = []
    covered = None

    for kind in RULES:
        fresh, stale, future, bad = [], [], [], []
        for record in by_kind[kind]:
            try:
                when = parse_instant(record['checked'])
                if when > as_of:
                    future.append(record['id'])
                    continue
                if as_of - when > max_days * DAY:
                    stale.append(record['id'])
                    continue
                value = record['value']
                if kind == 'hours':
                    if not isinstance(value, dict):
                        raise ValueError('Expected a schedule')
                    periods = read_periods(value['week'])
                    if not isinstance(value.get('closed', []), list):
                        raise ValueError('Expected closed dates')
                    closed = set()
                    for d in value.get('closed', []):
                        if not isinstance(d, str) or not re.fullmatch(r'\d{4}-\d\d-\d\d', d):
                            raise ValueError('Expected YYYY-MM-DD')
                        closed.add(date.fromisoformat(d))
                    verdict = tuple(inside(m, periods) and m.date() not in closed for m in local)
                else:
                    if type(value) is not bool:
                        raise ValueError('Expected a boolean')
                    verdict = (value,)
            except (TypeError, ValueError, KeyError):
                bad.append(record['id'])
                continue
            fresh.append((record['id'], verdict))
        states = {v for _, v in fresh}
        if bad:
            code, reason = 'ASK', 'invalid'
        elif not states:
            code = 'ASK'
            reason = 'future' if future else ('stale' if stale else 'missing')
        elif len(states) > 1:
            code, reason = 'ASK', 'conflict'
        elif not all(next(iter(states))):
            code, reason = 'SKIP', {'hours': 'closed', 'calls': 'no_calls', 'quiet': 'no_quiet'}[kind]
        else:
            code, reason = 'FIT', 'verified'
        if kind == 'hours' and code != 'ASK':
            covered = ''.join('1' if bit else '0' for bit in next(iter(states)))
        checks.append({
            'kind': kind, 'decision': code, 'reason': reason,
            'used': sorted(r[0] for r in fresh),
            'outdated': sorted(stale), 'future': sorted(future), 'invalid': sorted(bad),
        })
    # Blind spot in the naive baseline: it only checks the first minute.
    # It also ignores freshness, calls policy, room suitability and special closures.
    hours = sorted(by_kind['hours'], key=lambda r: r['id'])
    try:
        regular = read_periods(hours[0]['value']['week'])
        naive = 'FIT' if inside(local[0], regular) else 'SKIP'
    except (TypeError, IndexError, KeyError, ValueError):
        naive = 'ASK'
    result = max(checks, key=lambda x: CODES.index(x['decision']))
    return {'decision': result['decision'], 'reason': result['reason'],
            'focus': result['kind'] if result['decision'] != 'FIT' else None,
            'start_local': local[0].isoformat(timespec='minutes'),
            'end_local': last.astimezone(zone).isoformat(timespec='minutes'),
            'baseline': naive, 'coverage': covered, 'checks': checks}
