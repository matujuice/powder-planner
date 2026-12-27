"""Open Data Hub, South Tyrol (CC0): lifts, runs, season dates and measured base for the Dolomites and Alto Adige, and closed passes."""
import re, urllib.parse
from datetime import date, datetime, timedelta, timezone
from .net import getj
B = 'https://tourism.api.opendatahub.com/v1/'
# Dolomiti Superski sub-resort number (skiresort_rid) -> our resort
DSS = dict(cortina='1 2 4 5 6 7 8', kronplatz='9', altabadia='10 11 12 13 14', gardena='16 17 18 19 20 21 22', siusi='23', carezza='30',
  ciampac='25', canazei='26', campitello='27', arabba='55', marmolada='65', trezinne='32 33 35 36 37 38 77', cermis='39', obereggen='41',
  pampeago='40 42', plose='69', gitschberg='70', civetta='51 52 53 54', sanpellegrino='62', lusia='67 43', sanmartino='46 47 48 49')
# ski area id in ODH -> our resorts (season dates; areas shared by several resorts carry one date for all)
AREA = {'DSS_SKIAREA_1': 'cortina', 'DSS_SKIAREA_6A': 'arabba marmolada', 'DSS_SKIAREA_12': 'civetta', 'DSS_SKIAREA_11': 'lusia sanpellegrino',
  'DSS_SKIAREA_9': 'sanmartino', 'DSS_SKIAREA_5A': 'canazei campitello ciampac', 'DSS_SKIAREA_8A': 'cermis pampeago'}
SHORT = dict(DSS10a='plose', DSS10b='gitschberg', DSS2='kronplatz', DSS3='altabadia', DSS5='carezza', DSS7='trezinne', DSS8='obereggen',
  KlausB='klausberg', SpeikB='speikboden', OSA1='schoeneben', OSA10='merano2000', OSA4='watles', OSA6='solda', OSA8='senales', WIPPTAL1='racines')
SHORT['DSS4.1'] = 'gardena siusi'
LTS = 'klausberg speikboden schoeneben merano2000 watles solda senales racines'.split()  # lifts/runs come from the SnowReport
# measuring points: valley id, mountain id
MP = dict(plose=('C3728E0CF955421E9CBACB4A78AC3BFA', '9053CC55A4404040A5C119245F1A9497'),
  gitschberg=('C166B8446655F57E0768DBB83A80D307', 'D730C67C2D7C54B7ED8DC93C66DFC7DF'),
  kronplatz=('D6D502944310A6DA0A946A0F0878B9D0', '3F0762BB7C0D201D6AFFE3577663749C'),
  altabadia=('C3F4DB9C5E004818A41324034316590A', 'AEDD9C645F744648873E6EEFF61E9E8D'),
  siusi=('3C461DDEDCE84E25BB8125B0E051344C', '9FC741AE77344A379606CD179F5DD44C'),
  gardena=('24CDDA322DB441B1A611F10D7E5BC509', '5B63FDACF24C419BA85805309D8A04B8'),
  carezza=('105E7E26C55543DC9144F9CED553814C', '5F16C756CCE54C3A88E13E7F49DEA3EA'),
  trezinne=('CA79783E7378441D9B75410F790960F3', '09726FB2DBE34198A60483B14BE830C1'),
  obereggen=('4A837429A59A43748C97E44955160CF3', 'B85639BED99D487DB98B016BC8BD3CF7'),
  klausberg=('92F5B16C3B10B8D920EC8967684A13B0', 'CF481D419AA0A8E209E064492FE9E59B'),
  speikboden=('65E260A757B870BBC1C1C98F4CE41539', '9846CA31AB741C9824C39A653DB2C107'),
  schoeneben=('B9CBEADB4FFCE1E8FA5A114419B10ECB', '90782A4E8692F5BAE9F86C51F9CDE854'),
  merano2000=('BB7C00D024A1FE834D3FEEC7706A4310', 'F1299C27091351821511B896C97FC244'),
  watles=('8603F52C6FB7864662B4A37AC100E5D1', '8F659AEFD9DE298BDB79926DB973C129'),
  solda=(None, '487B71F07326061E7F1B2FE2C1060BD1'),
  senales=('EF3AB1ECE467BD4CE9564AC014B0E9C3', '84CE205F4A0CE7E9E59273B1C3428DE9'),
  racines=('8297CEB0064538392DD4F1148A9D24B3', 'FC5D3A476A558A3A1350A4F674F868D4'))


def pages(q):
    out, n = [], 1
    while True:
        d = getj(f'{B}{q}&pagesize=500&pagenumber={n}'); out += d['Items']
        if n >= d['TotalPages']: return out
        n += 1

def lifts(L, S, today):
    """lift and run rows of one resort -> facts"""
    o = dict(lifts_open=sum(i['IsOpen'] for i in L), lifts_total=len(L))
    w = [(s['Start'][:10], s['Stop'][:10]) for i in L for s in i.get('OperationSchedule') or [] if s['Stop'][:10] >= today.isoformat() and (date.fromisoformat(s['Start'][:10]) - today).days < 60]
    if w: o.update(opens=min(w)[0], closes=max(b for a, b in w))   # first lift to open, last to close
    if S: o.update(runs_open=sum(i['IsOpen'] for i in S), runs_total=len(S))
    return o

def base(v, t, today):
    """valley and mountain measuring point -> depths; a row untouched for 7 days or switched off is not a reading"""
    o = {}
    for key, i in (('depth_valley', v), ('depth_mountain', t)):
        if not i or not i['Active'] or (i.get('SnowHeight') or '') == '' or (today - date.fromisoformat(i['LastUpdate'][:10])).days > 7: continue
        o[key] = int(float(i['SnowHeight']))
        if key == 'depth_mountain' and not o[key] and i.get('newSnowHeight') and (i.get('LastSnowDate') or '')[:10] > str(today - timedelta(7)): return {}   # 0 cm on the ground right after a snowfall: never filled in
    return o

def fell(v, t):
    """the resort's own last snowfall: cm and day, from the mountain point, else the valley one"""
    for i in (t, v):
        if i and i['Active'] and float(i.get('newSnowHeight') or 0) > 0 and i.get('LastSnowDate'): return dict(last_snow_cm=round(float(i['newSnowHeight'])), last_snow_date=i['LastSnowDate'][:10])
    return {}

def read():
    out, err, today = {}, {}, date.today()
    def lift_rows():
        F = '&fields=' + urllib.parse.quote('Active,IsOpen,Mapping,OperationSchedule')
        ls, rs = (pages(f'ODHActivityPoi?source=dss&tagfilter={k}{F}') for k in ('lifts', 'slopes'))
        for r, rid in DSS.items():
            rid = rid.split(); own = lambda a: [i for i in a if i['Active'] and i['Mapping']['dss'].get('skiresort_rid') in rid]
            L = [i for i in own(ls) if i['Mapping']['dss'].get('lifttype_rid') not in ('14', '15')]   # 14 bus, 15 train
            if L: out[r] = lifts(L, own(rs), today)
    def reports():
        ids = {}
        for i in getj(B + 'SkiArea?pagesize=200')['Items']:
            ids[i['Shortname']] = i['Id']
            w = [(s['Start'][:10], s['Stop'][:10]) for s in i.get('OperationSchedule') or [] if s['Start'][5:7] in ('09', '10', '11', '12') and s['Stop'][:10] >= today.isoformat()]
            for r in (AREA.get(i['Id']) or SHORT.get(i['Shortname']) or '').split():
                if w: out.setdefault(r, {}).setdefault('opens', w[0][0]); out[r].setdefault('closes', w[0][1])
        for r in LTS:
            j = getj(f"{B}Weather/SnowReport?skiareaid={ids[next(k for k, v in SHORT.items() if v == r)]}&lang=it")
            out.setdefault(r, {}).update({k: int(j[o]) for k, o in dict(lifts_open='openskilift', lifts_total='totalskilift', runs_open='openskislopes', runs_total='totalskislopes').items() if j.get(o) not in (None, '')})
    def bases():
        m = getj(B + 'Weather/Measuringpoint?pagesize=500'); m = {i['Id']: i for i in (m if isinstance(m, list) else m['Items'])}
        for r, (v, t) in MP.items(): out.setdefault(r, {}).update({**base(m.get(v), m.get(t), today), **fell(m.get(v), m.get(t))})
    for f in (lift_rows, reports, bases):
        try: f()
        except Exception as e: err[f.__name__] = repr(e)[:150]
    return out, err

def shut(items, now):
    """names of the passes in the province's current 'CHIUSI per motivi di sicurezza' line; a notice older than 24 h says nothing"""
    names = set()
    for i in items:
        if datetime.fromisoformat(re.sub(r'\.\d+', '', i['LastChange'])) < now - timedelta(hours=24) or (i.get('EndTime') or '9') < now.isoformat(): continue
        t = ((i.get('Detail') or {}).get('it') or {}).get('BaseText') or ''
        for s in re.findall(r'(?i)chius[io] per motivi di sicurezza:?([^.\n]*)', t): names |= {n.strip() for n in re.findall(r'Passo (?:di |del |dello |delle )?([A-Z][\w ]*?)(?= e |,|$|;| \()', s)}
    return sorted(names)

def passes():
    q = dict(rawfilter="and(in(TagIds.[*],'announcement:traffic-event'),eq(Source,'PROVINCE_BZ'))", pagesize=1000, removenullvalues='true', rawsort='-LastChange')
    return shut(getj('https://tourism.opendatahub.com/v1/Announcement?' + urllib.parse.urlencode(q))['Items'], datetime.now(timezone.utc))

def test():
    d = date(2026, 12, 25); L = lambda o, a='2026-11-28T00:00:00': dict(IsOpen=o, OperationSchedule=[dict(Start=a, Stop='2027-04-11T00:00:00')])
    assert lifts([L(True), L(False, '2026-12-05T00:00:00')], [L(True)], d) == dict(lifts_open=1, lifts_total=2, opens='2026-11-28', closes='2027-04-11', runs_open=1, runs_total=1)
    p = lambda h, up='2026-12-24T09:00', **k: dict(Active=True, SnowHeight=h, LastUpdate=up, **k)
    assert base(p('20'), p('80'), d) == dict(depth_valley=20, depth_mountain=80) and base(None, p('80', '2026-12-01T09:00'), d) == {} and base(p('10'), p('0', newSnowHeight='80', LastSnowDate='2026-12-22T00:00'), d) == {}
    assert fell(p('10', newSnowHeight='33', LastSnowDate='2026-12-25T00:00'), p('0', newSnowHeight='41', LastSnowDate='2026-12-25T00:00')) == dict(last_snow_cm=41, last_snow_date='2026-12-25') and fell(None, p('80')) == {}
    n = lambda t, c='2026-12-25T10:40:00.3407522+00:00': dict(LastChange=c, Detail=dict(it=dict(BaseText=t))); now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
    assert shut([n('CHIUSURA INVERNALE: Passo dello Stelvio.\nCHIUSI per motivi di sicurezza: Passo Gardena e Passo Sella.')], now) == ['Gardena', 'Sella']
    assert shut([n('CHIUSI per motivi di sicurezza: Passo Gardena.', '2026-12-23T10:40:00.1+00:00'), n('Riaperto il Passo Gardena.')], now) == []
