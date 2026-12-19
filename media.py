import json,re,time,hashlib,threading
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin,urlsplit

def zifer(s):
    def find(obj):
        if isinstance(obj,dict):
            if 'culturalEvents' in obj and 'gallery' in obj:return obj
            obj=obj.values()
        elif not isinstance(obj,list):return
        for child in obj:
            value=find(child)
            if value:return value
    branch=find(json.loads(s.select_one('#__NEXT_DATA__').text))
    def src(obj):
        return obj['url']+'.'+obj['contentType'].split('/')[-1]
    photos=[src(g['media']) for g in branch['gallery'] if g.get('media',{}).get('contentType','').startswith('image')]
    result={}
    for n,event in enumerate(branch['culturalEvents']):
        pics=event.get('images') or []
        pic=src(pics[0]['image']) if pics else photos[n%len(photos)] if photos else ''
        result[event['id']]=(pic,event.get('publicDescription') or '',not pics)
    return result

def vk_picture(raw,pos):
    start=raw.rfind('"attachments":',0,pos)
    if start<0:return ''
    urls=re.findall(r'"url":("https:[^"]+userapi.com[^"]+")',raw[start:pos])
    return json.loads(urls[-1]) if urls else ''

def telegram_picture(a):
    tag=a.find_parent(attrs={'data-post':True}).select_one('.tgme_widget_message_photo_wrap')
    m=re.search(r"url\(['\"]?(https://[^'\")]+)",tag.get('style','')) if tag else None
    return m[1] if m else ''

def teplo(lines,k,s):
    rec=next((x for x in s.select('[id^=rec]') if 'РЕГУЛЯРНЫЕ КЛУБЫ' in x.get_text()),None)
    if not rec:return '',''
    n=lines[:k].count('О клубе')
    images=rec.select('[data-original]')
    links=rec.select('a[href]')
    return (images[n]['data-original'] if n<len(images) else '',
            links[n]['href'] if n<len(links) else '')

folder=Path(__file__).parent/'details'
gate=threading.Semaphore(3)
def description(url,get):
    host=urlsplit(url).hostname
    if host not in ('ges-2.org','teplo.moscow','chpoint.ru'):return ''
    folder.mkdir(exist_ok=True)
    file=folder/(hashlib.sha256(url.encode()).hexdigest()+'.txt')
    with gate:
        if file.exists() and time.time()-file.stat().st_mtime<86400:return file.read_text('utf8')
        try:
            s=BeautifulSoup(get(url),'html.parser')
            if host=='teplo.moscow':
                text=s.get_text(' ',strip=True).split('Отправить',1)[-1].split('Есть вопросы')[0].split('Оставьте заявку')[0]
            else:
                tags=s.select('main p' if host=='ges-2.org' else 'article p, .field--name-body p')
                text='\n\n'.join(dict.fromkeys(x.get_text(' ',strip=True) for x in tags if len(x.get_text(strip=True))>20))
            if text.strip():
                file.write_text(text.strip(),'utf8')
                return text.strip()
        except Exception:pass
        return file.read_text('utf8') if file.exists() else ''

