from __future__ import annotations


__all__ = ['registry']

import html
from typing import TYPE_CHECKING
from itertools import chain
from contextlib import suppress

from pyconfigtree import Properties

from conclave.platform.i18n import i
from conclave.platform.telegram.ui import (
    MenuSpec,
    UIRegistry,
    MenuBuildContext,
    MenuBuildingSpec,
    KeyboardBlockSpec,
    MenuBuildingState,
)

from conclave.app.components.telegram_component.ui.properties import (
    NodeMenuContext,
    PropertiesMenuIDs,
)
from conclave.app.components.telegram_component.ui.general.widgets import cancel_button
from conclave.app.components.telegram_component.ui.general.finalizers import (
    StripAndNavigationFinalizer,
)
from conclave.app.components.funpay_component.properties.first_response import (
    FirstResponseOfferOverrides,
)
from conclave.app.components.funpay_component.properties.offer_overrides import OffersByName

from .menu_ids import OfferOverridesMenuIDs
from .callbacks import AddOfferOverrideCallback, OpenAddOfferOverrideMenuCallback


if TYPE_CHECKING:
    from conclave.app.components.funpay_component import FunPayComponent


registry = UIRegistry()


@registry.add_menu_builder(
    menu_id=OfferOverridesMenuIDs.add_offer_menu,
    context_type=NodeMenuContext,
)
async def add_offer_override_menu(
    ctx: MenuBuildContext[NodeMenuContext],
    properties: Properties,
    funpay: FunPayComponent,
) -> MenuBuildingSpec:
    offers_node = properties.get_typed_node(ctx.context.node_path, OffersByName)
    # Orders have no offer ID, so only the first response can find an offer by its ID.
    by_id = isinstance(offers_node, FirstResponseOfferOverrides)

    menu = MenuSpec()
    menu.header_text = i('<h2>➕ Новый лот</h2>')
    menu.body_text = (
        i(
            '<p>Выберите лот из списка ниже или отправьте его название.</p>'
            '<p><i>Название должно полностью совпадать с названием лота.</i></p>',
        )
        if by_id
        else i(
            '<p>Выберите лот из списка ниже или отправьте его название.</p>'
            '<p><i>Можно отправить только часть названия: настройки сработают для всех лотов, '
            'в названии которых она есть.</i></p>',
        )
    )

    profile = None
    with suppress(Exception):
        profile = await funpay.profile()

    added_names: set[str] = set()
    offers = (profile.offers or {}) if profile is not None else {}
    for offer in chain(k for group in offers.values() for j in group.values() for k in j):
        title = offer.title.strip() if offer.title else ''

        if isinstance(offers_node, FirstResponseOfferOverrides):
            if offers_node.has_id(offer.id):
                continue
            callback = AddOfferOverrideCallback(
                node_path=ctx.context.node_path,
                offer_id=str(offer.id),
            )
        else:
            # Different offers may have the same name, but they share the same settings.
            if not title or title in added_names or offers_node.has_name(title):
                continue
            added_names.add(title)
            callback = AddOfferOverrideCallback(node_path=ctx.context.node_path, offer_name=title)

        menu.main_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id=f'app-funpay_component-telegram_extension-offer_overrides-add-{offer.id}',
                text=html.escape(title[:128] or str(offer.id)),
                callback_data=callback,
            ),
        )

    menu.footer_keyboard.append(
        KeyboardBlockSpec.prerendered_block(
            block_id='app-funpay_component-telegram_extension-offer_overrides-cancel',
            block=cancel_button(),
        ),
    )

    return MenuBuildingSpec(menu=menu, finalizer=StripAndNavigationFinalizer())


@registry.add_menu_modification(
    menu_id=PropertiesMenuIDs.properties_menu,
    modification_id='app-funpay_component-telegram_extension-offer_overrides-add_offer_override_button',
)
class AddOfferOverrideButtonModification:
    async def filter(
        self,
        ctx: MenuBuildContext[NodeMenuContext],
        state: MenuBuildingState,
        properties: Properties,
    ) -> bool:
        node = properties.get_node(ctx.context.node_path, _raise=False)
        return isinstance(node, OffersByName)

    async def __call__(
        self,
        ctx: MenuBuildContext[NodeMenuContext],
        state: MenuBuildingState,
    ) -> MenuBuildingState:
        state.menu.footer_keyboard.append(
            KeyboardBlockSpec.callback_button(
                block_id='app-funpay_component-telegram_extension-offer_overrides-open_add_menu',
                text=i('➕ Добавить лот'),
                callback_data=OpenAddOfferOverrideMenuCallback(node_path=ctx.context.node_path),
                style='success',
            ),
        )
        return state
