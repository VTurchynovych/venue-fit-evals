"""Score decisions, including an optional file of externally prepared guesses."""
import csv
import json
import sqlite3
from pathlib import Path
from contextlib import closing

from .cases import examples
from .policy import CODES, decide

ROOT = Path(__file__).resolve().parent.parent


def load_key():
    with (ROOT / 'examples/key.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    ref = {r['id']: r for r in rows}
    if len(ref) != len(rows) or any(r['decision'] not in CODES for r in rows):
        raise ValueError('Check the answer key')
    return ref


def validate(rows, ids):
    """External guesses have to be complete and unique. Do not repair them."""
    if not isinstance(rows, list):
        raise ValueError('Supply a JSON array')
    result = {}
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {'id', 'decision'}
                or not isinstance(row['id'], str) or row['id'] not in ids
                or row['id'] in result or row['decision'] not in CODES):
            raise ValueError('Invalid or duplicate prediction')
        result[row['id']] = row['decision']
    if set(result) != set(ids):
        raise ValueError('Missing predictions')
    return result


def compare(rows):
    with closing(sqlite3.connect(':memory:')) as db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE observations(
            id TEXT NOT NULL, model TEXT NOT NULL, expected TEXT NOT NULL,
            predicted TEXT NOT NULL, PRIMARY KEY(id,model))""")
        db.executemany("INSERT INTO observations VALUES(?,?,?,?)", rows)
        sql = (ROOT / 'review/score.sql').read_text(encoding='utf-8')
        summary = [dict(r) for r in db.execute(sql)]
        errors = [dict(r) for r in db.execute("""
            SELECT model, id, expected, predicted FROM observations
            WHERE expected <> predicted ORDER BY model, id""")]
    return {'summary': summary, 'errors': errors}


def evaluate(guesses=None):
    labels = load_key()
    cases = examples()
    if len(cases) != len(labels) or {r['id'] for r in cases} != set(labels):
        raise ValueError('Check case IDs against the key')
    rows, views, reasons = [], [], []
    if guesses is not None:
        guesses = validate(guesses, labels)
    for case in cases:
        key = case['id']
        ref = labels[key]
        decision = decide(case)
        rows.extend([(key, 'opening_only', ref['decision'], decision['baseline']),
                     (key, 'review', ref['decision'], decision['decision'])])
        if guesses is not None:
            rows.append((key, 'external', ref['decision'], guesses[key]))
        if ref['reason'] != decision['reason']:
            reasons.append(key)
        views.append({'case': case, 'expected': ref, 'result': decision})
    return {**compare(rows), 'wrong_reasons': reasons}, views


def fmt(data):
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n'


def build():
    """Only bundled fixtures feed the demo. Never embed a user's predictions."""
    report, views = evaluate()
    payload = {'summary': report['summary'], 'views': views}
    demo = 'const CARD_SET = ' + json.dumps(
        payload, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c') + ';\n'
    baseline = [{'id': v['case']['id'], 'decision': v['result']['baseline']} for v in views]
    return {
        'web/data.js': demo,
        'examples/input.json': fmt(examples()),
        'examples/guesses.json': fmt(baseline),
        'examples/report.json': fmt(report),
    }
