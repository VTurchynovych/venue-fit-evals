'use strict'
const get = id => document.getElementById(id)
const show = (id, value) => { get(id).textContent = value }
const tag = (name, value, cls) => {
  const el = document.createElement(name)
  if (value !== undefined) el.textContent = value
  if (cls) el.className = cls
  return el
}
const i18n = {
  en: {
    question: 'Can I finish my call here?',
    subtitle: 'A quiet room, a 45-minute video call and a closing time. Change one detail and see when the answer changes.',
    caseLabel: 'Scenario', next: 'Next example', prev: 'Previous example', basis: 'What the evidence says',
    FIT: 'Fits', ASK: 'Check first', SKIP: 'Skip', simple: 'Open at the start', policy: 'Full review',
    hours: 'Opening hours', calls: 'Calls allowed', quiet: 'Quiet room',
    verified: 'Confirmed', invalid: 'Invalid value', conflict: 'Sources disagree', future: 'Too late',
    stale: 'Out of date', missing: 'Unknown', no_calls: 'Prohibited', no_quiet: 'Unavailable',
    closed: 'Closed', available: 'Open for the entire call.', positive: 'Yes', negative: 'No',
    uncertain: 'The available hours do not establish coverage. Verify the schedule first.',
    missingSource: 'No record for this room.', outside: 'min outside opening hours', from: 'First interruption at',
    note: 'Cutoff', age: 'Evidence window of 30 days. All times on the strip are local.',
    scoreTitle: 'How often did the initial check miss a problem?',
    headers: ['Rule', 'Correct', 'False fits', 'Check first'],
    caveat: '20 fictional cases with an answer key. A false fit means recommending a place that needs checking or should be skipped. These figures describe this set only.',
    download: 'Save this case · JSON', excluded: 'excluded', badData: 'invalid format'
  },
  pl: {
    question: 'Czy zdążę tu skończyć rozmowę?',
    subtitle: 'Cicha sala, 45 minut rozmowy wideo i godzina zamknięcia. Zmień jeden szczegół i sprawdź, kiedy zmieni się odpowiedź.',
    caseLabel: 'Scenariusz', next: 'Następny przykład', prev: 'Poprzedni przykład', basis: 'Co wynika z danych',
    FIT: 'Pasuje', ASK: 'Sprawdź', SKIP: 'Odpada', simple: 'Otwarte na początku', policy: 'Pełna kontrola',
    hours: 'Godziny otwarcia', calls: 'Zgoda na rozmowy', quiet: 'Cicha sala',
    verified: 'Potwierdzono', invalid: 'Błędna wartość', conflict: 'Sprzeczne dane', future: 'Po terminie',
    stale: 'Nieaktualne', missing: 'Brak danych', no_calls: 'Zakaz', no_quiet: 'Niedostępna',
    closed: 'Zamknięte', available: 'Otwarte przez cały czas rozmowy.', positive: 'Tak', negative: 'Nie',
    uncertain: 'Nie można potwierdzić dostępności. Sprawdź aktualne godziny.',
    missingSource: 'Brak wpisu dotyczącego tej sali.', outside: 'min poza godzinami otwarcia', from: 'Pierwsza przerwa o',
    note: 'Stan na', age: 'Dane z ostatnich 30 dni. Na osi widzisz czas lokalny.',
    scoreTitle: 'Ile błędów popełniła prosta reguła?',
    headers: ['Reguła', 'Trafne', 'Błędne „pasuje”', 'Sprawdź'],
    caveat: '20 fikcyjnych przypadków z kluczem odpowiedzi. Błędne „pasuje” oznacza polecenie miejsca, które trzeba jeszcze sprawdzić albo odrzucić. Wynik dotyczy tylko tego zestawu.',
    download: 'Zapisz przykład · JSON', excluded: 'pominięto', badData: 'błędny format'
  }
}
let lang = new URLSearchParams(location.search).get('lang') === 'pl' ? 'pl' : 'en'
const samples = CARD_SET.views
let pos = Math.max(0, samples.findIndex(s => s.case.id === location.hash.slice(1)))

function render() {
  const {case: c, result: r, expected: ex} = samples[pos]
  const t = i18n[lang]
  const localClock = new Intl.DateTimeFormat('en-GB', {timeZone: c.zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23'})
  const tick = i => localClock.format(new Date(Date.parse(c.start) + i * 60000))
  document.documentElement.lang = lang
  document.title = t.question + ' · Venue fit'
  for (const id of ['question', 'subtitle', 'prev', 'next', 'caseLabel', 'basis', 'scoreTitle', 'caveat', 'download']) {
    if (['prev', 'next'].includes(id)) get(id).setAttribute('aria-label', t[id])
    else show(id, t[id])
  }
  for (const code of ['pl', 'en']) get(code).setAttribute('aria-pressed', String(lang === code))
  show('counter', c.id + ' / ' + samples.length)
  get('scenario').replaceChildren(...samples.map(s => tag('option', s.expected[lang])))
  get('scenario').selectedIndex = pos
  get('call').replaceChildren(tag('span', c.zone), tag('span', r.start_local.slice(0,10) + ' · ' + c.minutes + ' min'))
  show('clock', tick(0) + ' – ' + tick(c.minutes))
  const bits = r.coverage ?? '?'.repeat(c.minutes)
  const blocked = [...bits].filter(x => x === '0').length
  get('rail').replaceChildren(...[...bits].map(bit => tag('span', '', bit === '0' ? 'bad' : bit === '1' ? 'yes' : 'maybe')))
  get('ruler').replaceChildren(...[0, 15, 30, 45].map(i => tag('span',tick(i))))
  show('gap', !r.coverage ? t.uncertain : blocked ? blocked + ' ' + t.outside + '. ' + t.from + ' ' + tick(bits.indexOf('0')) + '.' : t.available)
  get('simple').replaceChildren(tag('small',t.simple),tag('strong', t[r.baseline]))
  get('policy').replaceChildren(tag('small',t.policy),tag('strong', t[r.decision],r.decision))
  const boxes = r.checks.map(check => {
    const box = tag('div')
    const line = tag('div', undefined, 'row')
    line.append(tag('strong', t[check.kind]),tag('b', t[check.reason],check.decision))
    box.append(line)
    const sources = c.evidence.filter(src => src.kind === check.kind)
    if (!sources.length) box.append(tag('small', t.missingSource))
    for (const src of sources) {
      let label = t.badData
      if (src.kind === 'hours') {
        label = src.value.week.map(([,a,b]) => a + '–' + b).join(' / ')
        if (src.value.closed.length) label += ' · ' + t.closed + ' ' + src.value.closed.join(', ')
      } else if (typeof src.value === 'boolean') label = src.value ? t.positive : t.negative
      const ignored = check.used.includes(src.id) ? '' : ' · ' + t.excluded
      box.append(tag('small', label + ' · ' + src.id + ' · ' + src.checked.replace('T',' ') + ignored))
    }
    return box
  })
  get('details').replaceChildren(...boxes)
  show('note', t.note + ' ' + c.as_of.replace('T',' ') + '. ' + t.age)
  const tab = tag('table'), th = tab.createTHead().insertRow()
  th.append(...t.headers.map(h => tag('th', h)))
  const body = tab.createTBody()
  for (const row of CARD_SET.summary) {
    const item = body.insertRow()
    item.append(tag('th',row.model === 'review' ? t.policy : t.simple),tag('td',row.correct + '/' + row.examples),
      tag('td',row.false_fits),tag('td',row.clarifications))
  }
  get('table').replaceChildren(tab)
  show('live', ex[lang] + '. ' + t[r.decision] + '. ' + get('gap').textContent)
}
function move(step) {
  pos = (pos + step + samples.length) % samples.length
  render()
}
get('scenario').onchange = e => {pos = e.target.selectedIndex; render()}
get('prev').onclick = () => move(-1)
get('next').onclick = () => move(1)
for (const code of ['pl', 'en']) get(code).onclick = () => {lang = code; render()}
get('download').onclick = () => {
  const sample = samples[pos]
  const a = tag('a')
  a.href = URL.createObjectURL(new Blob([JSON.stringify(sample,null,2)], {type:'application/json'}))
  a.download = 'venue-' + sample.case.id + '.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1500)
}
render()
