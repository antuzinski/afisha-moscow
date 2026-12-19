"""Public Moscow venue calendars. No browser, accounts or language models."""
from server import BeautifulSoup, clean, get, media, msk, months, date, datetime, time, re, json, ThreadPoolExecutor, urljoin
from html import unescape
from datetime import timedelta

SOURCES = {
    'tap':'tbpub.ru/', 'duck':'ddpub.ru/',
    'yan_quiz':'yanprimus.ru/pages/kvizy', 'yan_music':'yanprimus.ru/pages/afisha',
    'esc':'escobar.moscow/events/', 'tons':'www.16tons.ru/',
    'alibi':'xn--80abb1abhhc3e.xn--p1ai/', 'jazz':'kozlovclub.ru/',
    'liberty':'clubliberty.ru/', 'squiz':'squiz.ru/schedule',
    'ruda':'rudagames.com/moskva/schedule', 'pilot':'jao-da.ru/afisha',
    'orbita':'t.me/s/orbita_yauza', 'stand':'www.standupstore.ru/',
    'bingo':'ssmarty.com/muzykalnoe_bingo',
}
# C = centre, R = Circle line, O = Kaluzhsko-Rizhskaya line.
PLACES={
    'Tap & Barrel':('Чеховская','C'), 'Drunken Duck':('Беляево','O'),
    'Ян Примус · Белорусская':('Белорусская','R'), 'Ян Примус · Свиблово':('Свиблово','O'),
    'Escobar Bikerstreet':('Римская',''), '16 тонн · Пресня':('Краснопресненская','R'),
    '16 тонн · Арбат':('Арбатская','C'), 'Алиби':('Тургеневская','CO'),
    'Клуб Козлова':('Китай-город','CO'), 'Клуб Козлова · Мясницкая':('Тургеневская','CO'),
    'Club Liberty':('Китай-город','CO'), 'Китайский лётчик Джао Да':('Китай-город','CO'),
    'Орбита':('Китай-город','CO'), 'StandUp Store Moscow':('Чеховская','C'),
    'МазалТов':('Лубянка','C'), 'Ketch Up':('Китай-город','CO'),
    'Золберг':('Добрынинская','R'), 'Coin Hall':('Добрынинская','CR'),
    'Summer Punch':('Театральная','C'), 'Фудхолл Дружба':('Новокузнецкая','C'),
    'Резиденция':('Новослободская','R'), 'Гадкий Койот':('Театральная','C'),
    'Olimpbet Lounge':('Смоленская','C'), 'Давай Лама':('Тверская','C'),
    'Sisters':('Рижская','O'),
}

from themes import THEMES, EXCLUDE, parse_theme
for key,(name,channel,metro,zones) in THEMES.items():
    SOURCES[key]='t.me/s/'+channel
    PLACES[name]=(metro,zones)

def text(a):
    return clean(a.get_text(' ',strip=True)) if a else ''

def picture(a):
    tag=a.select_one('[data-original],img[src]')
    return (tag.get('data-original') or tag.get('src','')) if tag else ''

def calendar_day(label,today):
    match=re.search(r'(?<!\d)(\d{1,2})\s+([а-яё]{3})',label.lower())
    if not match:return None
    month=next((i for i,m in enumerate(months,1) if m.startswith(match[2])),None)
    if not month:return None
    return date(today.year+int(today.month>=11 and month<=2),month,int(match[1]))

def price(label):
    if 'бесплатно' in label.lower():return 0
    m=re.search(r'(\d{1,3}(?:[ \xa0]?\d{3})?|\d{4})\s*(?:₽|руб|RUB|₶)',label,re.I)
    return int(''.join(m[1].split())) if m else None

def parse(key,raw,today):
    url='https://'+SOURCES[key]
    s=BeautifulSoup(raw,'html.parser') if key!='pilot' else None
    out=[]
    def add(place,d,h,title,kind='Концерты',detail='',link='',photo='',cost=None,note=''):
        if not d or not 0<=(d-today).days<=62 or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',h):return
        if EXCLUDE.search(title+' '+detail):return
        if not title or re.search('отмен[её]н|перенос концерта|закрытое мероприятие',title,re.I):return
        target=urljoin(url,link or url)
        if not target.startswith('https://'):target=url
        if re.search(r'караоке',title,re.I):kind='Караоке'
        elif re.search('вечеринк|дискотек|party|^dj |танцпол',title,re.I):kind='Вечеринки'
        elif re.search('книжный клуб|встреча|знакомств',title,re.I):kind='Встречи'
        if cost is not None and not note:note='Бесплатно' if cost==0 else f'От {cost} ₽'
        out.append(dict(place=place,source=key,day=str(d),h=h,title=clean(title),kind=kind,
                        link=target,photo=urljoin(url,photo) if photo else '',detail=clean(detail),
                        cost=cost,note=note,end=''))

    if key in THEMES:
        parse_theme(key,s,today,calendar_day,add)
    elif key in ('tap','duck'):
        for a in s.select('.t1196__item'):
            fields=list(a.stripped_strings)
            if not fields or fields[0] not in ('Концерт','Спектакль','Квиз','Вечеринка','Игротека'):continue
            label=text(a.select_one('.t-card__title'))
            m=re.search(r'(\d\d:\d\d)\s*[–—-]?\s*(.+)',label)
            if m:
                add('Tap & Barrel' if key=='tap' else 'Drunken Duck',calendar_day(label,today),
                    m[1],m[2],{'Спектакль':'Театр','Квиз':'Квизы','Игротека':'Игры','Вечеринка':'Вечеринки'}.get(fields[0],'Концерты'),
                    fields[0]+' · '+label,photo=picture(a),note='Бронь и билеты на сайте паба')
    elif key.startswith('yan'):
        for branch,name in [('sviblovo','Свиблово'),('belorusskaya','Белорусская')]:
            for a in s.select('#'+branch+' li'):
                f=list(a.stripped_strings)
                for j,h in enumerate(f[:-1]):
                    if not re.fullmatch(r'\d\d:\d\d',h):continue
                    kind='Квизы' if 'Квиз' in f[j+1] else 'Игры' if 'лото' in f[j+1] else 'Вечеринки' if 'DJ' in f[j+1] else 'Концерты'
                    add('Ян Примус · '+name,calendar_day(f[0],today),h,f[j+1],kind,
                        'Ян Примус · '+name+' · '+f[0]+' · '+h,'#'+branch,note='Бронь стола на сайте')
    elif key in ('esc','liberty'):
        for script in s.select('script[type="application/ld+json"]'):
            try:obj=json.loads(script.text)
            except ValueError:continue
            for event in obj if isinstance(obj,list) else obj.get('@graph',[]):
                start=event.get('startDate','')
                if event.get('@type')!='Event' or 'T' not in start or 'Cancelled' in event.get('eventStatus',''):continue
                dt=datetime.fromisoformat(start).astimezone(msk)
                detail=text(BeautifulSoup(unescape(event.get('description','')),'html.parser'))
                img=event.get('image','')
                if isinstance(img,list):img=img[0] if img else ''
                if isinstance(img,dict):img=img.get('url','')
                add('Escobar Bikerstreet' if key=='esc' else 'Club Liberty',dt.date(),dt.strftime('%H:%M'),
                    event['name'],detail=detail,photo=img,link=event.get('url',''))
    elif key=='tons':
        for a in s.select('.bill-day .event,.bill-farther .event'):
            link=a.select_one('h3 a[href],h2 a[href]')
            if not link or 'sold out' in text(a).lower():continue
            scene=text(a.select_one('.place-indicator'))
            if scene not in ['Пресня','Арбат']:continue
            label=text(a.select_one('.date'))
            day=calendar_day(label or next(a.find_parent(class_='bill-day').stripped_strings),today)
            clock=re.search(r'\d\d:\d\d',label or text(a.select_one('.time')))
            if not clock:continue
            add('16 тонн · '+scene,day,clock[0],text(link),
                detail=text(a.select_one('.info p')) or text(a.select_one('.tickets')),link=link['href'],photo=picture(a),cost=price(text(a.select_one('.tickets'))))
    elif key=='alibi':
        for a in s.select('.t772__col'):
            f=list(a.stripped_strings)
            if len(f)<2 or ':' not in f[0]:continue
            link=a.select_one('a[href]')
            add('Алиби',calendar_day(f[0],today),f[0][-5:],f[1],detail=' · '.join(f[2:]),
                link=link['href'] if link else '',photo=picture(a),cost=price(text(a)))
    elif key=='jazz':
        for a in s.select('.events .event'):
            link=a.select_one('.desc a.title')
            clock=a.select_one('[data-time]')
            if not link or not clock:continue
            scene=text(a.select_one('.top_info a'))
            add('Клуб Козлова'+(' · Мясницкая' if 'Мясницк' in scene else ''),
                calendar_day(text(a.select_one('.datetime')),today),clock['data-time'],text(link),
                detail=scene+' · '+text(a.select_one('.row_2')),link=link['href'],photo=picture(a),cost=price(text(a.select_one('.row_2'))))
    elif key=='stand':
        for a in s.select('a.event-card[data-event-date]'):
            f=list(a.stripped_strings)
            if len(f)<5 or 'мест нет' in text(a):continue
            add('StandUp Store Moscow',date.fromisoformat(a['data-event-date']),f[-1],f[1].capitalize(),
                'Стендап',f[0]+' · Петровка, 21',a['href'],picture(a),price(f[2]),f[2])
    elif key=='squiz':
        for a in s.select('.l26-gcard'):
            maps=a.select('a[href*="yandex"]')
            link=a.select_one('a[href^="/game/"]')
            if len(maps)<2 or text(maps[0]) not in PLACES or not link:continue
            f=list(a.stripped_strings)
            img=a.select_one('img[src*="cover-photos"]')
            cost=price(text(a).split(text(maps[1]))[-1])
            add(text(maps[0]),calendar_day(' '.join(f[:2]),today),f[2],text(a.select_one('h3')),
                'Квизы',text(maps[1])+' · '+text(a.select_one('p.whitespace-pre-line')),link['href'],
                img['src'] if img else '',cost,('Регистрация команды · '+str(cost)+' ₽ с человека') if cost else 'Регистрация команды')
    elif key=='ruda':
        for a in s.select('div.w-full.group'):
            f=list(a.stripped_strings)
            if len(f)<5 or 'Liberty' not in f[2]:continue
            add('Club Liberty',calendar_day(f[3],today),f[3][-5:],f[1],'Квизы',text(a),photo=picture(a),
                cost=price(f[4]),note='Регистрация · '+f[4].replace('RUB','₽')+' с человека')
    elif key=='bingo':
        for a in s.select('article.event-card'):
            f=list(a.stripped_strings)
            if len(f)<4 or 'лист ожидания' in text(a):continue
            place='Давай Лама' if 'Давай лама' in text(a) else 'Sisters' if 'Переяславская' in text(a) else ''
            if not place:continue
            d=calendar_day(f[1],today)
            if not d or ['понедельник','вторник','среда','четверг','пятница','суббота','воскресенье'][d.weekday()] not in f[1].lower():continue
            add(place,d,text(a.select_one('.event-card__game-time'))[:5],f[0],'Игры',text(a),photo=picture(a),note='Билеты на сайте организатора')
    elif key=='pilot':
        for event in json.loads(raw)['products']:
            meta=BeautifulSoup(event.get('descr') or '','html.parser')
            lines=list(meta.stripped_strings)
            clock=re.search(r'(\d{1,2}:\d\d)',text(meta))
            if not lines or not clock:continue
            d=calendar_day(lines[0],today)
            article=BeautifulSoup(event.get('text') or '','html.parser')
            paragraphs=[clean(x) for x in article.stripped_strings if not x.startswith('http')]
            detail='\n'.join(paragraphs)
            scene=lines[1] if len(lines)>1 else ''
            fee=' '.join(lines[2:])
            free='свободн' in fee.lower()
            note=' · '.join(filter(None,[scene,'Вход свободный' if free else fee]))
            gallery=json.loads(event.get('gallery') or '[]')
            photo=gallery[0]['img'] if gallery else ''
            title=text(BeautifulSoup(event['title'],'html.parser'))
            if not detail:detail='Клуб пока не опубликовал описание программы.'
            elif len(detail)<100 and len(paragraphs)>1:detail=' · '.join(paragraphs)
            before=len(out)
            add('Китайский лётчик Джао Да',d,clock[1].zfill(5),title,
                detail=detail,photo=photo,link=event['url'],cost=0 if free else price(fee),note=note)
            if len(out)>before:out[-1]['detail']=detail
    elif key=='orbita':
        for a in s.select('[data-post] .tgme_widget_message_text'):
            post=a.find_parent(attrs={'data-post':True})
            stamp=post.select_one('time[datetime]')
            if not stamp or (today-datetime.fromisoformat(stamp['datetime']).date()).days>21:continue
            link='https://t.me/'+post['data-post']
            img=media.telegram_picture(a)
            m=re.search(r'(\d\d)/(\d\d)\s*\|\s*(\d\d:\d\d)',text(a))
            if not m:continue
            title=next((x for x in a.stripped_strings if len(x)>10),text(a))
            if 'FLOW' in text(a):title='Room: Feel the Flow'
            add('Орбита',calendar_day(m[1]+' '+months[int(m[2])-1],today),m[3],
                re.sub(r'^.*?\d\d/\d\d\s*—\s*','',title)[:75],'Вечеринки',text(a),link,img)
    return list({(x['place'],x['day'],x['h'],x['title'].casefold()):x for x in out}.values())


def update(previous):
    today=datetime.now(msk).date()
    def fetch(key):
        try:
            url='https://'+SOURCES[key]
            if key=='pilot':
                url='https://store.tildaapi.com/api/getproductslist/?storepartuid=619959128002&size=100'
            try:raw=get(url)
            except Exception:
                time.sleep(1)
                raw=get(url)
            rows=parse(key,raw,today)
            if key=='pilot' and not rows:raise ValueError('Empty club calendar')
            print('Bars',key,len(rows),flush=True)
            return rows
        except Exception as exc:
            print('Bars',key,type(exc).__name__,flush=True)
            if key=='pilot' and not any(v['name']=='Китайский лётчик Джао Да' and v['url'].startswith('https://jao-da.ru/') for v in previous):
                from pathlib import Path
                previous_rows=json.loads(Path('bars-seed.json').read_text('utf8'))
            else:previous_rows=[row for v in previous for row in v['rows']]
            return [dict(row,cached=True) for row in previous_rows
                    if row['source']==key and row['day']>=str(today)]
    with ThreadPoolExecutor(5) as pool:
        rows=[row for batch in pool.map(fetch,SOURCES) for row in batch]
    return group(rows)

def group(rows):
    result=[]
    for name,(metro,zones) in PLACES.items():
        events=[row for row in rows if row['place']==name]
        if not events:
            theme=next((k for k,t in THEMES.items() if t[0]==name),None)
            if theme:result.append(dict(name=name,metro=metro,zones=zones,rows=[],url='https://'+SOURCES[theme],info='м. '+metro+' · нет новых открытых встреч',theme=True))
            continue
        source=events[0]['source']
        result.append(dict(name=name,metro=metro,zones=zones,rows=events,theme=source in THEMES,
                           url='https://'+SOURCES[source],info='м. '+metro))
    return result
