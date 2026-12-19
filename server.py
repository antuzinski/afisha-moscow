import media
from datetime import datetime,timedelta,timezone,date
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import requests,json,re,html,threading,time
from bs4 import BeautifulSoup
from urllib.parse import urljoin

root=Path(__file__).parent
cache=root/'events.json'
msk=timezone(timedelta(hours=3))
venues=[
('Циферблат · Маяковская','ziferblat.net/moscow/mayak'),
('Циферблат · Кузнецкий Мост','ziferblat.net/moscow/most'),
('Циферблат · Тверская','ziferblat.net/moscow/pushkin'),
('Тёплое место','teplo.moscow/events'),('ЧТИВО ДОМ','dom.chtv.ru/'),
('Белый лист','vk.com/belylistru'),('Ex:Libris','t.me/s/exlibriskafe'),
('ГЭС-2','ges-2.org/calendar'),('Гнездо','timeclub24.ru/events'),
('Книжная гостиная','www.tretyakovgallery.ru/for-visitors/museums/korpus-na-kadashevskoi-naberejnoi/knizhnaya-gostinaya-kadashyovskij/'),
('CheckPoint','chpoint.ru/news'),('Данж','vk.com/dungeon')]
months='января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
def get(url):
    r=requests.get(url,timeout=12,headers={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36'})
    r.raise_for_status()
    return r.content.decode('cp1251' if '1251' in r.headers.get('Content-Type','') else 'utf8',errors='replace')
def clean(s):
    return ' '.join(html.unescape(s).split())
def collect(i,today):
    name,host=venues[i]
    url='https://'+host
    photo=detail=''
    room=False
    rows=[]
    news=[]
    def add(day,h,title,link=url,note='',end='',image=None):
        day=str(day)
        if day<str(today) or not re.fullmatch(r'[012]\d:[0-5]\d',h):return
        link=urljoin(url,link)
        if link.startswith('https://'):
            rows.append(dict(day=day,h=h,title=clean(title),link=link,note=note,end=end,photo=image if image else urljoin(url,photo) if photo else '',detail=detail,room=room))
    def weekly(days,h,title,target=''):
        for j in range(7):
            day=today+timedelta(days=j)
            if day.weekday() in days:add(day,h,title,target or url,'По расписанию клуба · уточните перед визитом')
    def post(body,link,title):
        nonlocal detail
        detail=body.strip()
        body=clean(body)
        news.append(dict(title=body[:180],link=urljoin(url,link),detail=detail,photo=urljoin(url,photo) if photo else ''))
        for m in re.finditer(r'\b(\d{1,2})\s+('+'|'.join(months)+r')\b([^0-9]{0,80})([012]?\d)[:.]([0-5]\d)\b',body.lower()):
            n,month,_,hour,minute=m.groups()
            try:day=date(today.year,months.index(month)+1,int(n))
            except ValueError:continue
            if (day-today).days in range(32):
                add(day,hour.zfill(2)+':'+minute,title,link,'Из анонса · проверьте наличие мест')
    if i==7:
        def ges(j):
            day=today+timedelta(days=j)
            try:s=BeautifulSoup(get(url if j==0 else url+'?date='+str(day)),'html.parser')
            except requests.RequestException:return False
            found=False
            for a in s.select('a[href][aria-label]'):
                parts=re.split(r'\.\s+(?=\d\d:\d\d)',a['aria-label'],1)
                if len(parts)<2:continue
                for h,end in re.findall(r'(\d\d:\d\d)[–—-](\d\d:\d\d)',parts[1]):
                    found=True
                    img=a.select_one('img[src]')
                    add(day,h,parts[0],a['href'],'',end,urljoin(url,img['src']) if img else '')
            return found
        with ThreadPoolExecutor(3) as pool:
            ok=list(pool.map(ges,range(7)))
            for j,success in zip([j for j,v in enumerate(ok) if not v],pool.map(ges,[j for j,v in enumerate(ok) if not v])):
                ok[j]=success
        if not all(ok):
            previous=json.loads(cache.read_text('utf8'))['places'][i]['rows'] if cache.exists() else []
            failed={str(today+timedelta(days=j)) for j,success in enumerate(ok) if not success}
            rows.extend(x for x in previous if x['day'] in failed)
            return dict(name=name,url=url,rows=rows,failed=sorted(failed),error=True,checked=time.time())
    else:
        raw=get(url)
        s=BeautifulSoup(raw,'html.parser')
        if i<3:
            events=media.zifer(s)
            for a in s.select('a[href*="/202"]'):
                photo,detail,room=events.get(a['href'].split('/')[-1],('','',False))
                m=re.search(r'/(\d{4}/\d{1,2}/\d{1,2})/',a['href'])
                if m:add(datetime.strptime(m[1],'%Y/%m/%d').date(),list(a.stripped_strings)[-1][-5:],next(a.stripped_strings),a['href'])
            if not rows:raise ValueError('empty')
        elif i==3:
            lines=list(s.stripped_strings)
            for k,x in enumerate(lines):
                m=re.match(r'Кажд\w+ (понедельник|пятницу|субботу), (\d\d:\d\d)',x)
                if m:
                    photo,target=media.teplo(lines,k,s)
                    detail=x
                    weekly([{'понедельник':0,'пятницу':4,'субботу':5}[m[1]]],m[2],lines[k-1],target)
            if not rows:raise ValueError('clubs')
        elif i==4:
            d=json.loads(s.select_one('#__NUXT_DATA__').text)
            for x in d:
                if isinstance(x,dict) and 'dateFormatted' in x and 'title' in x:
                    if any(d[x[k]] for k in ('isCancelled','hideInCalendar') if k in x):continue
                    day,h=d[x['date']],d[x['time']]
                    img=d[x['image']]
                    photo=d[img['w640Url']] if isinstance(img,dict) and 'w640Url' in img else ''
                    detail=BeautifulSoup(d[x['description']] or '','html.parser').get_text(' ',strip=True)
                    before=len(rows)
                    if day and h:add(day,h,BeautifulSoup(d[x['title']],'html.parser').get_text(),url+'?date='+day+'&time='+h.replace(':','-'))
                    if len(rows)>before:rows[-1]['kind']=d[x['type']]
        elif i in (5,11):
            posts=list(re.finditer(r'"id":(\d+),"owner_id":(-\d+).{0,240}?"post_type":"post".{0,240}?"text":("(?:[^"\\]|\\.)*")',raw))
            if not posts:raise ValueError('vk')
            for match in posts:
                pid,owner,body=match.groups()
                photo=media.vk_picture(raw,match.start())
                body=html.unescape(json.loads(body))
                title=body.strip().split('\n')[0][:90] if i==5 else 'Настольная ролевая игра · '+('открытый ваншот' if 'ваншот' in body.lower() else 'набор игроков')
                post(body,'https://vk.com/wall'+owner+'_'+pid,title)
        elif i==6:
            for a in s.select('[data-post] .tgme_widget_message_text'):
                body=a.get_text(' ',strip=True)
                photo=media.telegram_picture(a)
                title=re.split(r'\b\d{1,2} (?:'+'|'.join(months)+r')\s+',body,maxsplit=1,flags=re.I)[-1]
                post(body,'https://t.me/'+a.find_parent(attrs={'data-post':True})['data-post'],title.split('Начало')[0][:85] or body[:85])
            news.reverse()
        elif i==8:
            tab=next(a for a in s.select('[data-tab-rec-ids]') if a.get_text(strip=True)=='Гнездо')
            for rid in tab['data-tab-rec-ids'].split(','):
                fields=list(s.select_one('#rec'+rid).stripped_strings)
                img=s.select_one('#rec'+rid+' [data-original]')
                photo=img['data-original'] if img else ''
                detail=' · '.join(fields[5:])+'\n'+fields[0]+', '+fields[1]
                if fields[0]=='Вторник, четверг':weekly([1,3],fields[1][:5],fields[4])
        elif i==10:
            for a in s.select('a[href^="/news/"]'):
                body=a.get_text(' ',strip=True)
                img=a.select_one('img')
                photo=img['src'] if img else ''
                if 'Когда:' in body:post(body,a['href'],body.split('Когда:')[0])
        elif i==9 and 'Книжная гостиная' not in s.get_text():raise ValueError('museum')
    return dict(name=name,url=url,news=news[:4],rows=rows,checked=time.time())

warming=threading.Lock()
def warm(data):
    if not warming.acquire(False):return
    try:
        urls=set(x['link'] for x in data['places'][7]['rows'])
        for attempt in range(2):
            with ThreadPoolExecutor(3) as pool:
                results=list(pool.map(lambda link:media.description(link,get),sorted(urls)))
            urls={link for link,body in zip(sorted(urls),results) if not body}
            if not urls:break
            time.sleep(3)
    finally:warming.release()

def serve_data(saved):
    descriptions={}
    for row in saved['places'][7]['rows']:
        link=row['link']
        if link not in descriptions:
            file=media.folder/(media.hashlib.sha256(link.encode()).hexdigest()+'.txt')
            descriptions[link]=file.read_text('utf8') if file.exists() else ''
        row['detail']=descriptions[link]
    return saved

lock=threading.Lock()
def refresh():
    old=json.loads(cache.read_text('utf8')) if cache.exists() else {}
    if time.time()-old.get('stamp',0)<900:return old
    if not lock.acquire(False):return old
    try:
        today=datetime.now(msk).date()
        def fetch(i):
            try:return collect(i,today)
            except Exception as e:
                if __import__('sys').stdout:print(i,repr(e),flush=True)
                prev=old['places'][i] if old else dict(name=venues[i][0],url='https://'+venues[i][1],rows=[])
                return dict(prev,error=True)
        with ThreadPoolExecutor(9) as pool:
            data=dict(stamp=time.time(),places=list(pool.map(fetch,range(len(venues)))))
        tmp=cache.with_suffix('.new')
        tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
        tmp.replace(cache)

        return data
    finally:lock.release()
