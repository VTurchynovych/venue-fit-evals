"""Small, synthetic cases. The scoring key lives separately from the input."""
from copy import deepcopy


def hours(*periods, closed=()):
    return {'week': [list(p) for p in periods], 'closed': list(closed)}


def record(key, kind, value, checked='2026-12-15T12:00Z'):
    return {'id': key, 'kind': kind, 'value': value, 'checked': checked}


def examples():
    # 19:00 CET, Wednesday. End time is exclusive.
    normal = hours((2, '08:00', '21:00'))
    basic = {
        'zone': 'Europe/Warsaw', 'start': '2026-12-16T18:00Z',
        'as_of': '2026-12-16T17:00Z', 'minutes': 45,
        'evidence': [record('desk', 'hours', normal),
                     record('rules', 'calls', True),
                     record('room', 'quiet', True)],
    }

    def scenario(key, *, week=None, remove=(), add=(), patch=None, **request):
        row = dict(deepcopy(basic), id=key, **request)
        if week is not None:
            row['evidence'][0]['value'] = week
        row['evidence'] = [
            {**r, **(patch or {}).get(r['id'], {})} for r in row['evidence'] if r['id'] not in remove
        ] + list(add)
        return row

    return [
        scenario('W01', week=hours((2, '08:00', '19:30'))),
        scenario('W02'),
        scenario('W03', week=hours((2, '08:00', '19:45'))),
        scenario('W04', week=hours((2, '08:00', '18:00'))),
        scenario('W05', week=hours((2, '08:00', '19:15'), (2, '19:20', '21:00'))),
        scenario('W06', week=hours((2, '08:00', '21:00'), closed=['2026-12-16'])),
        scenario('W07', patch={'rules': {'value': False}}),
        scenario('W08', patch={'room': {'value': False}}),
        scenario('W09', remove=['room']),
        scenario('W10', patch={'desk': {'checked': '2026-11-15T17:00Z'}}),
        scenario('W11', patch={'desk': {'checked': '2026-11-16T17:00Z'}}),
        scenario('W12', patch={'room': {'checked': '2026-12-16T17:01Z'}}),
        scenario('W13', add=[record('host', 'calls', False)]),
        scenario('W14', add=[record('board', 'hours', hours((2, '09:00', '19:15')))]),
        scenario('W15', remove=['room'], patch={'rules': {'value': False}}),
        scenario('W16', patch={'room': {'value': 'yes'}}),
        scenario('W17', week=hours((2, '22:00', '02:00')), start='2026-12-16T22:40Z'),
        scenario('W18', week=hours((2, '22:00', '02:00'), closed=['2026-12-17']),
                 start='2026-12-16T22:40Z'),
        scenario('W19', week=hours((2, '08:00', '19:20'), (2, '19:20', '20:00'))),
        scenario('W20', add=[record('host', 'calls', False, '2026-12-17T17:01Z')]),
    ]
