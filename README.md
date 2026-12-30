# Venue fit

A workspace assistant recommends a quiet room at 19:00. The room closes at 19:30. Should it recommend a 45-minute call?

![The last 15 minutes fall outside opening hours.](web/preview.svg)

**Explore the cases.** [Download the project](https://github.com/VTurchynovych/venue-fit-evals/archive/refs/heads/main.zip), extract it and open `web/index.html`. Switch between Polish and English. Choose W03 for a call ending exactly at closing time, W05 for a break between slots, or W13 for two sources that disagree.

## The mistake I wanted to measure

Counting a recommendation as correct just because a place is open when the call starts misses the duration of the request. The assistant also needs permission to take calls and evidence that a quiet room is available. If a necessary fact cannot be established, the useful answer is a follow-up question.

I wrote [20 fictional scenarios](review/cases.py) and a separate [answer key](examples/key.csv). The demo compares two deterministic policies. The first uses only regular opening hours at the start. The second reviews every minute and every relevant source available at the time of the request.

| Rule | Correct decisions | Unsuitable or unverified places recommended | Requests to check |
| --- | ---: | ---: | ---: |
| Open at the start | 7/20 | 13 | 0 |
| Full review | 20/20 | 0 | 6 |
| Ask every time | 6/20 | 0 | 20 |

The set deliberately concentrates on failure cases. Matching a key on a small, known set checks implementation consistency. It cannot establish performance on real venues, independent data or a live language model. The ["ask every time" test](tests/test_review.py) explains why measuring false recommendations alone rewards an unhelpful policy.

## Reproduce the results

Use Python 3.11+ with SQLite and the IANA time zone database. On Windows run `python -m pip install -r requirements.txt`. On minimal systems without time zone files, install `tzdata`. Once installed, the demo and checks run offline.

```sh
python -m unittest discover -s tests
python -m review
python -m review --score examples/guesses.json
```

The [SQL summary](review/score.sql) is computed in memory. [The sample report](examples/report.json) also lists every mismatch. To score another system, give it only [the inputs](examples/input.json) and the rules below. Have it produce one decision per case using [this structure](examples/guesses.json). Supply that new file to `--score`. Omissions, extra case IDs and repeated predictions cause an error rather than silently changing the denominator.

```json
{"id": "W01", "decision": "SKIP"}
```

That object is one entry in a JSON array. The bundled guesses are the opening-only rule, so its score can be independently reproduced. External answers are read only for that evaluation. Regenerate the bundled sample files after a code change with `python -m review --build`.

## Decision rules

- **FIT** needs complete opening coverage, permission to take calls and a quiet room. A call ending at closing time fits.
- **ASK** covers missing, old, premature, malformed or conflicting evidence. An invalid timestamp triggers a check. Only records in the 30 days through `as_of` are considered, including both endpoints. Sources must agree about the requested minutes. Other times do not affect that check.
- **SKIP** requires at least one confirmed blocker. A ban on calls still disqualifies a room when its noise level is unknown. A single disputed rule requires clarification unless another rule independently rules out the place.

Instants are UTC minutes. Weekly intervals start on Monday (0) through Sunday (6) in the venue’s local time. If the end precedes the start, the shift crosses midnight. Equal times are ambiguous. A local closure overrides an overnight shift on that date. Tests cover both daylight-saving transitions using elapsed minutes. Evidence is evaluated as supplied, with no attempt to predict future changes or reserve a room.

## Po polsku

Czy miejsce, które jest otwarte o 19:00, nadaje się na rozmowę do 19:45? Otwórz `web/index.html`, wybierz **PL** i przejdź do przykładu W18. Po północy zaczyna się dzień wolny. Zobaczysz dokładnie, przez ile minut sala będzie zamknięta. Przykład W13 pokazuje, kiedy warto dopytać o zasady rozmów. Wszystkie dane są fikcyjne.
