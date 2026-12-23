# official website per resort: the logo link on its skiresort.info page -> resorts.json "web"
# run: PYTHONUTF8=1 python -I tools/sites.py   (from powder-planner/)
import json, re, time, urllib.request

R = json.load(open('resorts.json', encoding='utf8'))
logo = re.compile(r'class="resort-logo[^"]*">.{0,200}?<a target="_blank" href="(https?://[^"]+)" rel="nofollow external"', re.S)
for r in R:
    if not r.get('sr'):
        continue
    req = urllib.request.Request(f"https://www.skiresort.info/ski-resort/{r['sr']}/", headers={'User-Agent': 'board-builder/1.0'})
    try:
        m = logo.search(urllib.request.urlopen(req, timeout=20).read().decode('utf8', 'replace'))
    except Exception as e:
        print('!', r['id'], e); continue
    r['web'] = m.group(1) if m else None
    print(r['id'], r['web'])
    time.sleep(1)
json.dump(R, open('resorts.json', 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=0)
