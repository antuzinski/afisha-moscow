"""Deterministic labels from public titles and announcements."""
import re

def labels(row):
    title=row['title'].casefold().replace('ё','е')
    text=' '.join((title+' '+(row.get('detail') or '')).casefold().replace('ё','е').split())
    def match(rx):return bool(re.search(rx,text))
    def named(rx):return bool(re.search(rx,title))
    friends=named(r'френдинг|нетворкинг|встреч[аи][- ]знакомств|дружеские знакомства|новых знакомств|^знакомства$|свидания|speed friending') or match(r'знакомимся друг с другом|знакомимся,|знакомиться с новыми людьми|найти новых друзей|познакомиться друг с другом')
    detective=named(r'мафи[яию]|детективн\w* игр|кровь на часовой|детективная игротека')
    board=named(r'настолк|настольн\w* игр|игротек|шахмат|нарды|покер|alias|шляпа|dungeons & dragons|настольная ролевая|d&d') or detective
    film=named('кинопоказ|киноклуб|киновечер|киноночь|фильм') or row.get('kind')=='кино'
    discussion=match(r'обсуждени|обсудим|обсуждаем|делимся впечатлениями|дискусси') and not match('без обсуждения')
    dinner=named('ужин|посиделк|чаепити|общий стол|завтрак с|бранч') or match('готовим вместе|за общим столом')
    types={'Настолки':board,'Мафия и детективы':detective,'Знакомства':friends,'Кино с обсуждением':film and discussion,'Посиделки и ужины':dinner}
    row.pop('formats',None)
    row['tags']=[key for key,yes in types.items() if yes]

