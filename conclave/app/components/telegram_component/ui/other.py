from __future__ import annotations

from contextlib import suppress

from aiogram import Bot
from aiogram.exceptions import AiogramError

from conclave.platform.telegram import Router


router = Router(name='app-telegram_component-ui-bot_description')


BOT_DESCRIPTION = (
    '🎮 Продаёшь на игровых маркетплейсах? Пусть бот работает, пока ты спишь.\n\n'
    'Conclave сам выдаёт товары, поднимает лоты и отвечает покупателям. '
    'О каждой продаже, сообщении и отзыве ты узнаёшь сразу и отвечаешь прямо из Telegram.\n\n'
    '⚡️ Ни одного пропущенного заказа\n'
    '🧩 Плагины и настройка под себя\n'
    '🆓 Бесплатно и с открытым кодом\n'
    '🚀 FunPay уже здесь, другие площадки на подходе\n\n'
    'Жми «Старт» и переводи продажи на автопилот.\n\n'
    '💻 GitHub: https://github.com/conclaveapp/conclave\n'
    '💬 Канал: https://t.me/conclaveapp'
)


@router.startup()
async def set_bot_description(bot: Bot) -> None:
    with suppress(AiogramError):
        await bot.set_my_description(BOT_DESCRIPTION)
