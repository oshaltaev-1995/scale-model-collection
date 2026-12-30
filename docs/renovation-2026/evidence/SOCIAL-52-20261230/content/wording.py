"""Small synthetic corpus. Do not publish these probes or use them as a filter."""
from collections import Counter
import asyncio
from exercise import check, clean_comment_body, normalize_message_body

samples = [
    "Чёрт, опять потерял колесо.",
    "Вот дерьмо, треснуло лобовое.",
    "Да блин, что опять с краской?",
    "Какой же ты идиот.",
    "Блядь, отвали от меня.",
    "Это не повод называть автора идиотом.",
    "Damn, the axle broke again.",
    "You are an idiot.",
    "This paint job looks like shit.",
    "Fuck off.",
]

async def main():
    for kind in ("post", "comment"):
        print(kind, Counter([(await check(body,kind)).decision.value for body in samples]))
    for validate in (clean_comment_body, normalize_message_body):
        print(validate.__name__,sum(validate(body) == body for body in samples))
if __name__ == "__main__":
    asyncio.run(main())
