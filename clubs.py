from server import (BeautifulSoup, clean, get, media, msk, months, datetime,
                    timedelta, date, time, re, ThreadPoolExecutor, urljoin)

clubs=[
 ('TERRA','https://terragames.ru/#igro',''),
 ('Камин','https://timeclub24.ru/events',''),
 ('USEFUL MEET','https://useful-meet.ru/anonsy','useful_meet'),
 ('Арена эмоций','https://arenaem.ru/events/','emarena_channel'),
 ('Зелёная дверь','https://t.me/s/zdver','zdver'),
 ('Убежище','https://timeclub24.ru/events','')]
week='понедельник вторник среда четверг пятница суббота воскресенье'.split()
def soup(url):
    return BeautifulSoup(get(url),'html.parser')

def dates(text,today):
    pattern=r'(?<!\d)(\d{1,2})\s+('+'|'.join(months)+r')(?:\s+(20\d\d))?'
    for m in re.finditer(pattern,text.lower()):
        day,month,year=m.groups()
        month=months.index(month)+1
        try:
            d=date(int(year or today.year+(today.month==12 and month==1)),month,int(day))
        except ValueError:continue
        if not 0<=(d-today).days<=90:continue
        fragment=text[m.end():m.end()+65]
        t=re.search(r'^[^\d]{0,48}([01]?\d|2[0-3])[:.]([0-5]\d)(?!\d)',fragment)
        if t:yield d,t[1].zfill(2)+':'+t[2]

def collect(spec,today):
    name,url,channel=spec
    rows,news=[],[]
    def add(day,h,title,detail,photo,link=url,end='',note='По расписанию клуба · уточните перед визитом'):
        rows.append(dict(day=str(day),h=h,title=clean(title),detail=detail,photo=photo,
                         link=link,end=end,note=note))
    days=[today+timedelta(days=n) for n in range(7)]
    if name=='TERRA':
        s=soup(url)
        text=clean(s.get_text(' ',strip=True)).lower()
        photo=s.select_one('meta[property="og:image"]')['content']
        for d in days:
            w=d.weekday()
            if w>=5 and 'с 12.00 до 00.00 суббота и воскресенье' in text:
                add(d,'12:00','Дневная игротека','Можно прийти одному. Мастера помогут найти компанию, подобрать настолку и разобраться в правилах. Выберите филиал на сайте клуба.',photo,end='24:00')
            if w<=3 and 'с 18.00 до 00.00 понедельник-четверг' in text:
                add(d,'18:00','Вечерняя игротека','Можно прийти одному. Мастера подберут компанию и объяснят правила настольных игр. Адрес филиала уточните на сайте.',photo,end='24:00')
            if w in (4,5) and 'с 18.00 до 06.00 пятница / суббота' in text:
                add(d,'18:00','Ночная игротека','Можно прийти одному. Настольные игры с помощью мастеров до 06:00 следующего дня. Уточните филиал и тариф у клуба.',photo)
        if not rows:raise ValueError('TERRA schedule')
    elif not channel:
        s=soup(url)
        tab=next(a for a in s.select('[data-tab-rec-ids]') if clean(a.text)==name)
        for rid in tab['data-tab-rec-ids'].split(','):
            rec=s.select_one('#rec'+rid)
            if not rec:continue
            f=list(rec.stripped_strings)
            if len(f)<5:continue
            period=f[0].lower()
            times=re.findall(r'\d\d:\d\d',f[1])
            if len(times)!=2:continue
            img=rec.select_one('[data-original]')
            for d in days:
                if week[d.weekday()] not in period:continue
                if 'месяца' in period:
                    left=0
                    while (d+timedelta(days=7*(left+1))).month==d.month:left+=1
                    if left!=int(period.startswith('предпоследнее')):continue
                detail=' · '.join([name,f[0],f[1]]+f[5:])
                add(d,times[0],f[4],detail,img['data-original'] if img else '',end='24:00' if times[1]=='00:00' else times[1])
        if not rows:raise ValueError('Time Club schedule')
    else:
        if channel=='useful_meet':
            s=soup(url)
            for card in s.select('li.t-card__col'):
                title=card.select_one('.t-card__title')
                a=card.select_one('a[href]')
                if not title or not a:continue
                link=urljoin(url,a['href'])
                if not link.startswith('https://useful-meet.ru/'):continue
                text=clean(card.get_text(' ',strip=True))
                img=card.select_one('[data-original]')
                for d,h in dates(text,today):
                    add(d,h,title.text,text,img['data-original'] if img else '',link,note='По анонсу клуба')
        s=soup('https://t.me/s/'+channel)
        posts=s.select('[data-post] .tgme_widget_message_text')
        if not posts:raise ValueError('Telegram feed')
        for a in reversed(posts):
            parent=a.find_parent(attrs={'data-post':True})
            stamp=parent.select_one('time[datetime]')
            if not stamp:continue
            published=datetime.fromisoformat(stamp['datetime']).astimezone(msk).date()
            text=a.get_text('\n',strip=True)
            link='https://t.me/'+parent['data-post']
            photo=media.telegram_picture(a)
            if len(news)<4:
                news.append(dict(title=published.strftime('%d.%m.%Y')+' · '+clean(text)[:150],detail=text,link=link,photo=photo))
            if (today-published).days>90 or re.search('отмен|перенос|мест нет|мест не осталось',text,re.I):continue
            for d,h in dates(clean(text),today):
                if any(x['day']==str(d) and x['h']==h for x in rows):continue
                title=next((line for line in text.splitlines() if len(line)>9),text)
                add(d,h,title[:95],text,photo,link,note='Из анонса · уточните наличие мест')
    label='Расписание на неделю' if not channel else 'Анонсы клуба'
    if channel and not rows:label='Нет новых дат · смотрите раздел «Публикации»'
    if channel=='zdver' and not rows:label='Клуб искал новое помещение · новых дат пока нет'
    return dict(name=name,url=url,rows=rows,news=news,info=label,checked=time.time())

def update(data):
    previous={v['name']:v for v in data['places']}
    today=datetime.now(msk).date()
    def fetch(spec):
        name,url,_=spec
        try:return collect(spec,today)
        except Exception as exc:
            print(name,type(exc).__name__)
            return dict(previous.get(name,dict(name=name,url=url,rows=[])),error=True)
    with ThreadPoolExecutor(5) as pool:
        data['places']=data['places'][:12]+list(pool.map(fetch,clubs))

