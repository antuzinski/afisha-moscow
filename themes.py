"""Parse public schedules published by five themed venues."""
import re
from datetime import datetime
from server import media,months,msk

THEMES={
    'raskol':('Раскол','raskolbarmsk','Новослободская','R'),
    'witcher':('Под ведьмачьим мечом','thewitchertavern','Театральная','C'),
    'vader':('Папа Вейдер','cafepapavader','Лубянка','C'),
    'geralt':('Дядя Геральт','geralttavern','Таганская','R'),
    'dungeon':('Dungeon Pub','dungeon_pub','Бауманская',''),
}
MONTH='(?:'+'|'.join(months)+')'
DATE=r'\d{1,2}\s+'+MONTH
EXCLUDE=re.compile(r'гарри\s*поттер|хогвартс|harry\s*potter|hogwarts|поттериан',re.I)

def parse_theme(key,s,today,calendar_day,add):
    name=THEMES[key][0]
    seen=set()
    for a in reversed(s.select('[data-post] .tgme_widget_message_text')):
        post=a.find_parent(attrs={'data-post':True})
        stamp=post.select_one('time[datetime]')
        if not stamp or (today-datetime.fromisoformat(stamp['datetime']).astimezone(msk).date()).days>48:continue
        link='https://t.me/'+post['data-post']
        img=media.telegram_picture(a)
        if not img and key=='raskol':
            related='ЙОЛЬ' if 'ЙОЛЬ' in a.text.upper() else 'НОВОГОДН' if 'НОВОГОДН' in a.text.upper() else None
            if related:img=next((media.telegram_picture(x) for x in reversed(s.select('.tgme_widget_message_text')) if related in x.text.upper() and media.telegram_picture(x)), '')
        body=' '.join(a.get_text(' ',strip=True).split())
        lines=list(a.stripped_strings)
        def emit(day,h,title,kind,detail):
            d=calendar_day(day,today)
            if not d or (d,h) in seen and key!='dungeon':return
            if EXCLUDE.search(title+' '+detail) or re.search('отмен[её]н|мест нет|все места заняты|без добора|добра нет|❌',detail,re.I):return
            deposit=re.search(r'депозит\D{0,6}(\d+)',detail,re.I)
            fee=re.search(r'(?:стоимость|вход)\D{0,8}(\d+)\s*р',detail,re.I)
            cost=0 if re.search('вход свободный|вход бесплатный',detail,re.I) else int(fee[1]) if fee else None
            note='Депозит '+deposit[1]+' ₽' if deposit else 'По предварительной брони' if 'предварительной брон' in detail else ''
            add(name,d,h,title,kind,detail,link,img,cost,note)
            seen.add((d,h))
        if key=='dungeon':
            if 'Расписание на' not in body:continue
            sections=re.split(r'(?:понедельник|вторник|среда|четверг|пятница|суббота|воскресенье),\s*('+DATE+')',body,flags=re.I)
            for day,section in zip(sections[1::2],sections[2::2]):
                for slot in section.split('•')[1:]:
                    m=re.match(r'\s*(\d\d:\d\d)\s+(.+?)\s+Мастер',slot)
                    if m and re.search('добор открыт|есть места|есть место|свободн|идет набор|идёт набор',slot,re.I):
                        emit(day,m[1],m[2],'Игры',slot.split('Для записи')[0])
            break
        if key=='witcher':
            if 'АФИША' not in body.upper():continue
            matches=list(re.finditer(r'(?<!\d)((?:\d{1,2},\s*)*\d{1,2})\s+('+MONTH+r')\b',body,re.I))
            for j,m in enumerate(matches):
                part=body[m.start():matches[j+1].start() if j+1<len(matches) else None]
                clock=re.search(r'начало(?: развлекательной программы)?\s*[:в]?\s*(\d\d:\d\d)',part,re.I)
                if not clock:continue
                prefix=body[:m.start()]
                title=next((x for x in ['Ведьмафия','Гвинт','Покер на костях','Ваншот сессия НРИ','Новиградское веселье'] if prefix.lower().rstrip().endswith(x.lower())),None)
                if not title and 'новогодняя ночь' in part.lower():title='Новогодняя ночь в таверне'
                if not title:continue
                for n in m[1].split(','):
                    emit(n.strip()+' '+m[2],clock[1],title,'Вечеринки' if 'ночь' in title or 'веселье' in title else 'Игры',part[:clock.end()])
            continue
        m=re.search(r'('+DATE+r')\s*(?:[^\w\d]{0,8})?(?:начало\s*)?(?:в\s*|:\s*)?(\d\d:\d\d)',body,re.I)
        if not m or re.search('стартует новое тематическое меню|скидка на меню',body,re.I):continue
        title=next((x for x in lines if len(x)>6),name)
        if key=='geralt' and title.endswith(' с'):title+=' '+lines[lines.index(title)+1]
        if key=='vader' and 'новогодней вечеринке' in body:title='Новогодняя вечеринка на борту «Папы Вейдера»'
        if key=='raskol' and 'йоль' in body.lower():title='Йоль в «Расколе»'
        kind='Игры' if re.search('турнир|игротека|квиз',title,re.I) else 'Концерты' if key=='geralt' else 'Вечеринки'
        emit(m[1],m[2],title[:100],kind,body)

