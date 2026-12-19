"""Read current Moscow offers from the venues' own pages."""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from server import get, BeautifulSoup, clean
from urllib.parse import urljoin

sources={
    'ramenclub':('Рамен-Клаб','https://ramenclub.ru/','Мясницкая, 16 · Пятницкая, 82/34с1 · Садовническая набережная, 75 · Олимпийский проспект, 14'),
    'ramen':('RA’MEN','https://ramen.moscow/#stocks','Мясницкая, 11 · Пятницкая, 45 · Цветной бульвар, 21с7 · Бауманская, 56/17 · Большая Серпуховская, 23 · 4-й Сыромятнический пер., 1с3'),
    'mitzva':('Mitzva Bar · Мицва Бар','https://mitzva.bar/mitzva-loyalty/','Пятницкая, 3/4с1 · Новокузнецкая, Третьяковская'),
    'ten':('Ramen Ten','https://www.ramenten.ru/','Покровка, 4с1 · Сущёвская, 27с2'),
    'yan':('Ян Примус','https://yanprimus.ru/pages/actions','Москва · условия зависят от филиала'),
    'club':('Time Club','https://timeclub24.ru/hot','Гнездо · Камин · Убежище'),
    'plg':('Pub Life Group','https://publifegroup.ru/loyaltycard','Jim’s · Tap & Barrel · Drunken Duck · Abbey Players'),
}

def text(a):
    return clean(a.get_text(' ',strip=True))

def parse(key,raw):
    s=BeautifulSoup(raw,'html.parser')
    t=text(s)
    name,url,address=sources[key]
    items=[]
    def add(title,kind,detail,photo=''):
        items.append(dict(source=key,name=name,address=address,url=url,title=clean(title),
                          kind=kind,detail=clean(detail),photo=urljoin(url,photo) if photo else '',
                          checked=int(time.time())))
    if key=='ramenclub':
        if 'Рамен-Клаб' not in t:raise ValueError('Unexpected restaurant page')
        for card in s.select('.t-card__col, .t-item, article'):
            title=card.select_one('.t-card__title,h2,h3')
            detail=text(card)
            if not title or not re.search(r'скидк|в подарок|бесплатно|кешбэк',detail,re.I):continue
            if re.search(r'\d{1,2}[./]\d{1,2}|\d{1,2} (?:янв|фев|мар|апр|мая|июн|июл|авг|сен|окт|ноя|дек)',detail,re.I):continue
            kind='Скидки' if 'скидк' in detail.lower() else 'Бонусы' if 'кешбэк' in detail.lower() else 'Подарки'
            add(text(title),kind,detail)
    elif key=='ramen':
        for board in s.select('.t396__artboard'):
            if 'АКЦИ' not in text(board) and 'РАМЕН ЗА КОСПЛЕЙ' not in text(board):continue
            atoms=board.select('.tn-atom')
            for i,a in enumerate(atoms[:-1]):
                title=text(a)
                if not re.match(r'^(СКИДКА |РАМЕН ЗА |БИЗНЕС-ЛАНЧ|АНИМЕ КОКТЕЙЛИ|ДЕНЬ РОЖДЕНИЯ)',title):continue
                detail=text(atoms[i+1]).replace('иполучите','и получите')
                if not detail:continue
                if title.startswith('РАМЕН ЗА'):
                    detail+=' Одного аксессуара или футболки с принтом недостаточно.'
                if title.startswith('БИЗНЕС'):title='Бизнес-ланч · '+detail.split('. ')[1].split('.')[0] if '. ' in detail else title
                kind='Бонусы' if 'бонус' in detail else 'Подарки' if 'в подарок' in detail else 'Скидки' if '%' in title else 'Спеццены'
                add(title.replace('6-ой','6-й').capitalize().replace("ra'men",'RA’MEN'),kind,detail+' Предложения не суммируются.',atoms[i-1].get('data-original',''))
    elif key=='mitzva':
        m=re.search(r'кешбэк (\d+%) при каждом посещении Оплачивайте баллами до (\d+%) суммы чека',t,re.I)
        if m:
            img=s.select_one('img[src*="/uploads/"]')
            add('Кешбэк '+m[1]+' баллами','Бонусы','Оформите карту Mitzva Loyalty до визита. Баллы начисляются при каждом посещении. Ими можно оплатить до '+m[2]+' чека.',img['src'] if img else '')
    elif key=='ten':
        m=re.search(r'заказ с собой со скидкой (\d+%)',t,re.I)
        if m:
            img=s.select_one('[data-original$=".jpg"]')
            add('−'+m[1]+' на заказ с собой','Скидки','Оформите заказ навынос в ресторане. Скидка указана на сайте сети в разделе контактов.',img['data-original'] if img else '')
    elif key=='yan':
        for a in s.select('.promo-card'):
            h=a.select_one('h2')
            if not h:continue
            title=text(h)
            if 'доставк' in title.lower():continue
            img=a.select_one('img[src]')
            detail=text(a).split(title,1)[-1].replace('Подробнее об акции','')
            if 'именинника 15%' in detail:title='−15% ко дню рождения · до 20% с бонусами'
            add(title,'Скидки' if '%' in title else 'Спеццены',detail,img['src'] if img else '')
    elif key=='club':
        if 'Приведи друга на мероприятие' in t and '50% скидку на следующее' in t:
            desc=t.split('Приведи друга на мероприятие',1)[1].split('Получи месячный',1)[0]
            add('−50% за нового участника встречи','Скидки',desc)
        if 'Именинник получит' in t and 'бесплатное посещение' in t:
            add('Бесплатный визит имениннику','Подарки',t.split('Условия такие:')[-1].split('Подробности по ссылке')[0])
    elif key=='plg':
        if 'При регистрации на карту' in t and 'до 30%' in t:
            m=re.search(r'При регистрации на карту начисляется \+(\d+) бонусов',t)
            if m:
                add(m[1]+' бонусов за регистрацию','Бонусы',t.split('Правила использования:')[-1].split('*Карта действует')[0])
    return list({x['title']:x for x in items}.values())

def refresh(old):
    def fetch(key):
        previous=[x for x in old if x['source']==key]
        if previous and time.time()-previous[0]['checked']<3600:return previous
        try:
            rows=parse(key,get(sources[key][1]))
            if not rows and key!='ramenclub':raise ValueError('offer section missing')
            return rows
        except Exception as exc:
            print('Deals',key,type(exc).__name__)
            return [dict(x,cached=True) for x in previous if time.time()-x['checked']<86400]
    with ThreadPoolExecutor(5) as pool:
        return [x for batch in pool.map(fetch,sources) for x in batch]

