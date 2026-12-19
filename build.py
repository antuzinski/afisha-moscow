import json, shutil, os
import server as s
import clubs, formats, bars, deals
from pathlib import Path

seed=Path('initial.json')
out=Path('public')
out.mkdir(exist_ok=True)
if any(f.name not in ('index.html','events.json') for f in out.iterdir()):
    raise RuntimeError('Unexpected files in publication directory')
shutil.copyfile('index.html',out/'index.html')
data=json.loads(seed.read_text('utf8'))
try:
    r=s.requests.get('https://antuzinski.github.io/afisha-moscow/events.json',timeout=20)
    r.raise_for_status()
    previous=r.json()
    if len(previous['places'])>=len(s.venues):
        data=previous
except Exception as exc:
    print('Previous snapshot unavailable:',type(exc).__name__)
extra=json.loads(Path('extra.json').read_text('utf8'))['places']
if len(data['places'])==12:data['places'].extend(extra)
previous_bars=data.pop('bars',[]) or bars.group(json.loads(Path('bars-seed.json').read_text('utf8')))
previous_deals=data.get('deals') or json.loads(Path('deals-seed.json').read_text('utf8'))
saved=data['places'][12:]
data['places']=data['places'][:12]
if os.getenv('GITHUB_EVENT_NAME')!='push':
    s.cache.write_text(json.dumps(data),'utf8')
    s.media.folder.mkdir(exist_ok=True)
    for row in data['places'][7]['rows']:
        if row.get('detail'):
            path=s.media.folder/(s.media.hashlib.sha256(row['link'].encode()).hexdigest()+'.txt')
            path.write_text(row['detail'],'utf8')
            os.utime(path,(data.get('detailStamp',0),)*2)
    fresh=s.refresh()
    for old,new in zip(data['places'],fresh['places']):
        if old['rows'] and not new['rows']:
            new.update(old,error=True)
    s.warm(fresh)
    for i in [3,10]:
        for row in fresh['places'][i]['rows']:
            row['detail']=s.media.description(row['link'],s.get) or row.get('detail','')
    fresh['detailStamp']=data.get('detailStamp',0)
    if s.time.time()-fresh['detailStamp']>=86400:
        fresh['detailStamp']=s.time.time()
    data=s.serve_data(fresh)
data['places'].extend(saved)
clubs.update(data)
for v in data['places']:
    for row in v['rows']:formats.labels(row)
data['bars']=bars.update(previous_bars)
data['deals']=deals.refresh(previous_deals)
data['bars'].append(dict(name='Mitzva Bar · Мицва Бар',url='https://mitzva.bar/',metro='Новокузнецкая, Третьяковская',
                         zones='CO',rows=[],info='Пятницкая, 3/4с1 · м. Новокузнецкая, Третьяковская · предложения в разделе «Акции»'))
print('Deals',len(data['deals']))
assert any(v['rows'] for v in data['places'])
for v in data['places']:
    print(v['name'],len(v['rows']), 'cached' if v.get('error') else 'ok')
(out/'events.json').write_text(json.dumps(data,ensure_ascii=False),'utf8')
