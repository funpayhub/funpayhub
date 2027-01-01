from __future__ import annotations

import html
import asyncio
from typing import TYPE_CHECKING, Any

from aiohttp import ClientSession, ClientTimeout
from aiogram.types import InputMediaPhoto, BufferedInputFile, InputRichMessageMedia
from aiohttp_socks import ProxyConnector
from funpaybotengine.client.session.aiohttp_session import AioHttpSession

from conclave.loggers import funpay_component as logger

from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuContext,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
    MenuBuildingState,
)

from conclave.app.components.telegram_component.ui.general import OpenMenuCallback
from conclave.app.components.telegram_component.ui.components import (
    ComponentsUIMenuIDs,
)
from conclave.app.components.telegram_component.ui.properties import (
    NodeMenuContext,
    PropertiesMenuIDs,
)
from conclave.app.components.telegram_component.ui.general.finalizers import (
    StripAndNavigationFinalizer,
)
lazy from conclave.app.components.funpay_component.component import FunPayBotState

from .menu_ids import ComponentMenuIDs
from .callbacks import UpdateProfileCallback
from .profile_card import render_profile_card
from ..offers_raiser.menu_ids import OffersRaiserMenuIDs
from ..first_response_cache.menu_ids import FirstResponseCacheMenuIDs


if TYPE_CHECKING:
    from funpaybotengine import Bot
    from funpaybotengine.types.pages import ProfilePage
    from funpaybotengine.types.common import MoneyValue

    from conclave.app.components.funpay_component import FunPayComponent, FunPayProperties


PROFILE_CARD_MEDIA_ID = 'funpay_profile_card'

_profile_card: tuple[tuple[Any, ...], bytes] | None = None
"""The last drawn profile card: ``(profile fields drawn on it, PNG)``."""


async def _profile_card_png(profile: ProfilePage, bot: Bot) -> bytes:
    """Returns the profile card, drawing it again only if the profile has changed."""
    global _profile_card

    header = profile.header
    key = (
        profile.username,
        profile.user_id,
        profile.avatar_url,
        profile.registration_date_text,
        profile.rating,
        header.balance,
        header.sales,
        header.purchases,
    )
    if _profile_card is not None and _profile_card[0] == key:
        return _profile_card[1]

    avatar = None
    if isinstance(bot.session, AioHttpSession):
        proxy = bot.session.proxy
        try:
            # Not a session of the bot: it would send the golden key to the avatars host.
            async with (
                ClientSession(
                    'https://funpay.com',
                    connector=ProxyConnector.from_url(proxy) if proxy else None,
                ) as http,
                http.get(profile.avatar_url, timeout=ClientTimeout(total=10)) as response,
            ):
                response.raise_for_status()
                avatar = await response.read()
        except Exception:
            logger.warning('Unable to download FunPay avatar for the profile card.', exc_info=True)

    png = await asyncio.to_thread(render_profile_card, profile, avatar)
    _profile_card = key, png
    return png


def _format_money(money: MoneyValue | None) -> str:
    if money is None:
        return '—'
    return f'{money.value:,} {money.character}'.replace(',', ' ')


async def _count_categories(profile: ProfilePage, bot: Bot) -> tuple[int, int]:
    """Returns ``(categories amount, subcategories amount)`` of profile offers."""
    if not profile.offers:
        return 0, 0

    subcategories = {(type_, i) for type_, offers in profile.offers.items() for i in offers}
    subcategory_to_category = {
        (subcategory.type, subcategory.id): category.id
        for category in await bot.storage.get_categories()
        if category is not None
        for subcategory in category.subcategories
    }
    categories = {
        subcategory_to_category[i] for i in subcategories if i in subcategory_to_category
    }
    return len(categories), len(subcategories)


async def _add_profile(menu: MenuSpec, funpay_component: FunPayComponent) -> None:
    """Adds the profile card and the profile table to the menu body."""
    state = funpay_component.bot_state
    if state is FunPayBotState.NOT_AUTHENTICATED:
        menu.body_text = '<p>🔴 Не удалось войти в аккаунт: неверный golden key</p>'
        return
    if state is FunPayBotState.GOLDEN_KEY_CHECK_FAILED:
        menu.body_text = '<p>⚠️ Не удалось подключиться к FunPay</p>'
        return

    try:
        profile = await funpay_component.profile()
        categories, subcategories = await _count_categories(profile, funpay_component.bot)
    except Exception:
        logger.error('Unable to get profile for FunPay component menu.', exc_info=True)
        menu.body_text = '<p>❌ Не удалось получить профиль FunPay</p>'
        return

    card = ''
    try:
        png = await _profile_card_png(profile, funpay_component.bot)
    except Exception:
        logger.error('Unable to draw FunPay profile card.', exc_info=True)
    else:
        card = f'<img src="tg://photo?id={PROFILE_CARD_MEDIA_ID}"/>'
        menu.media.append(
            InputRichMessageMedia(
                id=PROFILE_CARD_MEDIA_ID,
                media=InputMediaPhoto(media=BufferedInputFile(png, 'profile_card.png')),
            ),
        )

    header = profile.header
    user_id = header.user_id if header.user_id is not None else funpay_component.bot.userid
    username = html.escape(header.username or funpay_component.bot.username or str(user_id))
    profile_url = f'https://funpay.com/users/{user_id}/'
    sales = header.sales if header.sales is not None else '—'

    menu.body_text = (
        f'{card}'
        '<table bordered compact>'
        f'<tr><td>👤 Аккаунт</td><td><a href="{profile_url}">{username}</a></td></tr>'
        f'<tr><td>🪪 ID</td><td><a href="{profile_url}">{user_id}</a></td></tr>'
        f'<tr><td>💰 Баланс</td><td>{_format_money(header.balance)}</td></tr>'
        f'<tr><td>📦 Открытые продажи</td><td>{sales}</td></tr>'
        f'<tr><td>🗂 Категории</td><td>{categories}</td></tr>'
        f'<tr><td>🧩 Подкатегории</td><td>{subcategories}</td></tr>'
        '</table>'
    )


registry: UIRegistry = UIRegistry()


@registry.add_menu_builder(menu_id=ComponentMenuIDs.main)
async def funpay_component_menu(
    ctx: MenuBuildContext[MenuContext],
    funpay_component: FunPayComponent,
    funpay_props: FunPayProperties,
) -> MenuBuildingSpec:
    menu = MenuSpec()
    menu.header_text = '<h2>🔷 FunPay</h2>'
    await _add_profile(menu, funpay_component)

    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-funpay_component-telegram_extension-component-settings',
            text='⚙️ Настройки компонента',
            callback_data=OpenMenuCallback(
                menu_id=PropertiesMenuIDs.properties_menu,
                context=NodeMenuContext(node_path=list(funpay_props.path)).dump(),
            ),
        ),
    )
    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-funpay_component-telegram_extension-component-offers_raiser',
            text='🔺 Автоподнятие',
            callback_data=OpenMenuCallback(
                menu_id=OffersRaiserMenuIDs.main,
                context=MenuContext().dump(),
            ),
        ),
    )
    menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-funpay_component-telegram_extension-component-first_response_cache',
            text='✉️ Кэш приветствий',
            callback_data=OpenMenuCallback(
                menu_id=FirstResponseCacheMenuIDs.chats_list,
                context=MenuContext().dump(),
            ),
        ),
    )

    if funpay_component.bot_state is FunPayBotState.RUNNING:
        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id='app-funpay_component-telegram_extension-component-update_profile',
                text='👤 Обновить профиль',
                callback_data=UpdateProfileCallback(),
            ),
        )

    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@registry.add_menu_modification(
    menu_id=ComponentsUIMenuIDs.components_menu,
    modification_id='app-funpay_component-telegram_extension-component-add_to_components_menu',
)
async def add_to_components_menu(
    ctx: MenuBuildContext[MenuContext],
    state: MenuBuildingState,
) -> MenuBuildingState:
    state.menu.main_keyboard.append(
        KeyboardBlockSpec.callback_button(
            block_id='app-funpay_component-telegram_extension-component-open_component_menu',
            text='🔷 FunPay',
            callback_data=OpenMenuCallback(
                menu_id=ComponentMenuIDs.main,
                context=MenuContext().dump(),
            ),
        ),
    )
    return state
