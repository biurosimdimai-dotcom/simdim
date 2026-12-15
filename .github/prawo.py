"""Sprawdza aktualny stan ustawy Prawo budowlane (Dz.U. 1994 nr 89 poz. 414) w API Sejmu (ELI / ISAP)
i zapisuje wynik do prawo.json, który aplikacja SIMDIM pobiera przy uruchomieniu.
Gdy API jest niedostępne lub zwróci coś nieoczekiwanego – plik NIE jest zmieniany (aplikacja zostaje przy ostatnim wyniku)."""
import json, re, sys, urllib.request, datetime

API = 'https://api.sejm.gov.pl/eli/acts/'
ACT = 'DU/1994/414'

def get(path):
    rq = urllib.request.Request(API + path, headers={'Accept': 'application/json', 'User-Agent': 'simdim-prawo-check'})
    with urllib.request.urlopen(rq, timeout=60) as r:
        return json.load(r)

def opis(a):
    y, p = a.get('year'), a.get('pos')
    return f"Dz. U. z {y} r. poz. {p}" if y and p else a.get('displayAddress') or a.get('ELI') or ''

def main():
    act = get(ACT)
    if 'budowlan' not in (act.get('title') or '').lower():
        sys.exit('nieoczekiwany tytuł aktu: %r' % act.get('title'))
    refs = act.get('references') or {}
    tj_ids = [x['id'] for k, v in refs.items() if 'jednolit' in k.lower() for x in v if x.get('id')]
    zm_ids = [x['id'] for k, v in refs.items() if 'zmieniaj' in k.lower() for x in v if x.get('id')]
    if not tj_ids:
        sys.exit('brak informacji o tekście jednolitym; klucze: %s' % list(refs))
    tjs = [get(i) for i in sorted(set(tj_ids), key=lambda i: tuple(int(n) for n in re.findall(r'\d+', i)))[-3:]]
    tj = max(tjs, key=lambda a: a.get('announcementDate') or a.get('promulgation') or '')
    tj_date = tj.get('announcementDate') or tj.get('promulgation') or ''
    # zmiany ogłoszone po tekście jednolitym („z późn. zm.”) – sprawdzamy ostatnie 20 aktów zmieniających
    zm = []
    for i in sorted(set(zm_ids), key=lambda i: tuple(int(n) for n in re.findall(r'\d+', i)))[-20:]:
        try:
            a = get(i)
        except Exception:
            continue
        d = a.get('announcementDate') or a.get('promulgation') or ''
        if d and d > tj_date:
            zm.append({'id': i, 'opis': opis(a) + (' – ' + a['title'] if a.get('title') else ''), 'ogloszono': d, 'wejscie': a.get('entryIntoForce') or ''})
    zm.sort(key=lambda z: z['ogloszono'], reverse=True)
    dzu = 't.j. ' + opis(tj) + (' z późn. zm.' if zm else '')
    out = {'ok': True, 'sprawdzono': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), 'zrodlo': 'api.sejm.gov.pl (ELI / ISAP)',
           'akt': opis(act), 'tytul': act.get('title'), 'wMocy': act.get('inForce'), 'tj': {'id': tj.get('ELI') or '', 'opis': opis(tj), 'ogloszono': tj_date},
           'dzu': dzu, 'zmiany': zm[:10]}
    try:
        old = json.load(open('prawo.json', encoding='utf-8'))
    except Exception:
        old = {}
    if {k: v for k, v in old.items() if k != 'sprawdzono'} == {k: v for k, v in out.items() if k != 'sprawdzono'}:
        old['sprawdzono'] = out['sprawdzono']; out = old   # bez zmian w ustawie – aktualizujemy tylko datę sprawdzenia
    json.dump(out, open('prawo.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(dzu, '| zmian po t.j.:', len(zm))

if __name__ == '__main__':
    main()
