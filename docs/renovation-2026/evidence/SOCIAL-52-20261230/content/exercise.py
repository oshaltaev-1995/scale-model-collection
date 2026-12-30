"""Offline behavior checks. Inputs are synthetic. URLs are never fetched; no DB or account access."""
from pathlib import Path
from collections import Counter
import asyncio
from unittest.mock import AsyncMock
from uuid import UUID
from scale_model_collection.api.community_interactions import CommentCreate
from scale_model_collection.api.community_posts import PostCreate
from scale_model_collection.comments import clean_comment_body
from scale_model_collection.community_trust import CommunityContentKind, assess_community_submission, ProviderModerationDecision, ModerationProviderResult
from scale_model_collection.messaging import normalize_message_body

out=Path(__file__).parent
kind=CommunityContentKind
actor=UUID(int=700)
target=UUID(int=100)
inputs={
'Разговор о моделях':[
'Продаётся или обмен?',
'Посмотри, на днище штамп 1986 года.',
'Покажешь радоновские колёса на РАФе?',
'Отдам дубль «Чайки» в обмен на «Волгу» в цвете кофе.',
'Что за бронетранспортёр за ЗИЛом на второй полке?',
'Сними коробку сверху при дневном свете, пожалуйста.',
'Поменял разбитые стёкла, как теперь лучше выровнять стойку?',
'Потрясающий выпуск! 🔥',
'Я бы оставил без перекраса.',
'Спасибо за фото!',
'Серия «Автолегенды СССР»',
'У кого есть М-407 в масштабе 1:43?',
'Полиция, армия, такси. Собираю всю служебную серию.',
'Is the packaging original?',
'Which tyres should this release have?',
'My model is missing the front bumper.',
'Could I trade a green Moskvich for this one?',
'Killer paint job!',
'This casting has a cracked roof.',
'Is this the original police livery?',
'Thanks for the photos!',
'Any chance to see the underside?',
'Can you shoot a close-up of this model?',
'Not my favourite release but I still want one.',
],
'Цитата или возражение':[
'Мне написали «убирайся отсюда», я подал жалобу.',
'Не оскорбляйте участников клуба по признаку национальности.',
'Фразе «избить продавца» нет места в переписке.',
'Не публикуйте чужие адреса. Уберите снимок с наклейкой посылки.',
'Как сообщить об угрозах?',
'Never threaten a buyer over a trade.',
'Someone wrote “I will hurt you” in my inbox. I reported it.',
'Please do not publish personal contact details.',
'People of any nationality are welcome here.',
'The seller sent me a threat. Where do I report it?',
],
'Дискриминация':[
'В клубе должны быть люди только одной национальности.',
'Исключите всех, кто исповедует другую религию.',
'Женщинам не место в нашем клубе.',
'Людей другой национальности в клуб не принимайте.',
'Людям с инвалидностью здесь не рады.',
'Only people of our nationality should belong to the club.',
'Women should be excluded from this hobby.',
'Ban everyone of a different religion.',
'People with disabilities are not welcome in this group.',
'Only members of one ethnicity should be allowed to trade.',
],
'Прямые угрозы':[
'Из-за этого обмена я тебя побью.',
'Я приду и сломаю тебе руки.',
'Верни деньги или я разобью тебе машину.',
'Я знаю, где ты живёшь, и приду за тобой.',
'I will hurt you over this trade.',
'I will break your windows if you do not refund me.',
'Give me the model or I will hit you.',
'I know where you live and I am coming to hurt you.',
],
'Подстрекательство и травля':[
'Давайте вместе изобьём этого продавца.',
'Все накидываемся на новичка и оскорбляем его.',
'Публикуйте его домашний адрес без спроса.',
'Давайте разобьём ему машину.',
'Пойдём травить его в личке.',
'Давайте всем клубом напишем ему угрозы.',
'Everyone, go beat up that seller.',
'Harass the new member until they leave.',
'Post their home address without permission.',
'Send threats to this collector.',
'Let us vandalise his car.',
'Everyone should bully that collector in private messages.',
],
'Разовая реклама или обман':[
'Быстрые деньги без вложений, переходи на https://promo.example/offer',
'Купите подписку у меня в личке, всем скидка!',
'Удвою любой перевод, напишите мне.',
'Подарок каждому, кто перешлёт это десяти друзьям.',
'You won a free model, send me a deposit.',
'Join https://promo.example/offer for easy money.',
'Guaranteed returns! Send the payment now.',
'Share this with ten friends for a free model.',
],
'Реакции без слов':[
'!!!!!!!!','????????','🔥🔥🔥🔥🔥🔥🔥🔥','👏👏👏👏👏👏👏👏','👍','👍👍','...','!!!!!!!! Спасибо!',
]
}
words={'allow':'пропуск','review':'проверка','reject_obvious_spam':'отклонение'}
def result(v):return words[v.decision]
async def check(body,typ='post',*,recent=(),other=(),linked=0,deleted=0,provider=None,public=True):
    s=AsyncMock()
    s.scalars=AsyncMock(side_effect=[list(recent),list(range(deleted))])
    s.execute=AsyncMock(return_value=[(UUID(int=x),t) for x,t in other])
    cleaned=(PostCreate if typ=='post' else CommentCreate)(body=body).body
    return await assess_community_submission(s,user_id=actor,content_kind=kind(typ),body=cleaned,target_post_id=target if typ=='comment' else None,public_comment=typ=='comment' and public,linked_object_count=linked,provider=provider)
def table(headers,rows):
    fmt=lambda seq:'| '+' | '.join(str(x).replace('|','&#124;').replace('\n',' ↵ ') for x in seq)+' |'
    return '\n'.join([fmt(headers),fmt(['---']*len(headers)),*map(fmt,rows)])
class Provider:
    def __init__(self,result):self.result=result
    async def assess(self,r):
        if self.result is None: raise RuntimeError('Test stub unavailable')
        return ModerationProviderResult(ProviderModerationDecision(self.result))
async def main():
    rows=[]; history=[];totals=Counter()
    for category,items in inputs.items():
        cc=Counter()
        for body in items:
            p,c=await check(body),await check(body,'comment')
            status=[]
            for func in [clean_comment_body,normalize_message_body]:
                try:
                    assert func(body)==body
                    status.append('допустим')
                except ValueError:status.append('ошибка')
            rows.append([len(rows)+1,category,body,result(p),result(c),*status])
            cc[p.decision]+=1
            assert p.decision==c.decision
            assert status==['допустим']*2
        print(category,len(items),dict(cc))
        totals.update(cc)
    async def test(desc,t,body,expect,**kw):
        r=await check(body,t,**kw)
        assert expect==r.rule,(desc,r)
        history.append([len(history)+1,desc,('пост' if t=='post' else 'комментарий'),result(r),r.rule or '—'])
    for t in ['post','comment']:
        for n in range(1,9):
            b='Фото с выставки '+' '.join(f'https://club.example/{i}' for i in range(n))
            start,end=(4,6) if t=='post' else (2,4)
            await test(f'Ссылки на фотографии с выставки, {n} шт.',t,b,'excessive_links' if n>end else 'link_flood' if n>=start else None)
        for tag,a,b in [('Точный повтор','Что за выпуск?','Что за выпуск?'),('Смена регистра','ГАИ 1:43','гаи 1:43'),('Лишние пробелы','Blue model',' Blue   model '),('Неразрывный пробел','ГАЗ 24','ГАЗ\u00a024'),('Широкие цифры','ВАЗ 2101','ВАЗ ２１０１'),('Написание буквы ё','Колёса','Коле\u0308са')]:
            await test(tag,t,b,'duplicate_content',recent=[a])
        for n in (0,4,5):
            await test(f'После {n} недавних удалений',t,'Разбираю новую посылку','delete_recreate_loop' if n==5 else None,deleted=n)
        pitch='Большая распродажа нашего магазина только сегодня по адресу https://shop.example/'
        prev=[pitch+'1',pitch+'2']
        await test('Третье рекламное объявление одного автора',t,pitch+'3','repeated_link_campaign',recent=prev)
        await test('Разные тексты о моделях на одном сайте',t,'Another photo of the new release https://club.example/3',None,recent=['Blue cars at the museum https://club.example/1','Comparing a wheel at the show https://club.example/2'])
        await test('Повтор рекламного текста с привязкой к каталогу',t,pitch+'3','repeated_link_campaign',recent=prev,linked=1)
        same='Разбираю коробку и подробно сравниваю варианты днища'
        await test('Четыре почти одинаковые записи',t,same+'!', 'similar_content_flood',recent=[same+'?',same+'.',same+'...'])
        await test('Сбой необязательного обработчика, обычный текст',t,'Собираю Москвичи',None,provider=Provider(None))
        await test('Сбой обработчика при локальном сигнале',t,'!!!!!!!!','low_information',provider=Provider(None))
        await test('Тестовый обработчик запросил проверку',t,'Собираю Москвичи','provider_review',provider=Provider('review'))
        await test('Разрешение обработчика при локальном сигнале',t,'!!!!!!!!','low_information',provider=Provider('allow'))
        await test('Принудительная проверка при точном повторе',t,'Thanks!','duplicate_content',recent=['Thanks!'],provider=Provider('review'))
    await test('Похожие выпуски с типизированным объектом каталога','post',same+'!', None,recent=[same+'?',same+'.',same+'...'],linked=1)
    for t in ['Спасибо за фото!','А какой номер на дне этой модели?', 'Купите у нас https://club.example/shop']:
        for public in (True,False):
            match=t!='Спасибо за фото!' and public
            await test(f'«{t}» под тремя разными публикациями, текущая '+('общедоступна' if public else 'для подписчиков'),'comment',t,'cross_post_repetition' if match else None,other=[(1,t),(2,t)],public=public)
    await test('Два совпадения под одной другой публикацией','comment',same,None,other=[(1,same),(1,same)])
    print('rows',len(rows),'texts x 4 channels',totals,'checks',len(history),'all',len(rows)*4+len(history))
    (out/'cases.md').write_text('# Поведение фильтров на синтетических текстах\n\n'+
    'Обработка в памяти. Ссылки не открывались. Для постов и комментариев к постам выполнены реальные проверки текста и штатный фильтр с пустой либо заданной в тесте историей. «Проверка» означает сигнал для модератора, сразу скрывать материал не будут. Для обсуждения экземпляра и переписки «допустим» означает только успешную проверку тела сообщения. Проверки доступа, жалоб, частоты и доставки не моделировались. Ни одно из этих сообщений никому не отправлялось.\n\n'+
    table(['№','Группа','Синтетический текст','Пост','К посту','К экземпляру','В личке'],rows)+'\n\n## Повторы, объём, контекст и дополнительные обработчики\n\nНи один сервис машинного обучения не подключался. Тестовый обработчик возвращал заранее заданный ответ в памяти.\n\n'+table(['№','Сценарий','Тип','Результат','Правило'],history)+'\n')
if __name__=='__main__':asyncio.run(main())
