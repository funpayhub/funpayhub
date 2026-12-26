from __future__ import annotations

from funpaybotengine.types.pages import ProfilePage

from conclave.loggers import funpay_component as logger
from conclave.platform.i18n import I18nString
from conclave.app.components.funpay_component.dispatching import ComponentRouter
lazy from conclave.app.components.funpay_component import FunPayComponent
lazy from conclave.app.components.funpay_component.offers_raiser import OffersRaiser


router = ComponentRouter(name='app:funpay_component:offers_raiser')


@router.on_bot_started(
    lambda funpay_props: funpay_props.auto_raise.value,
    name='app:funpay_component:start_auto_raise',
    as_task=True,
)
async def start_auto_raise(funpay_component: FunPayComponent, offers_raiser: OffersRaiser) -> None:
    logger.info(I18nString('Starting auto raise for all profile offers.'))
    await offers_raiser.start(await funpay_component.profile(update=True))


@router.on_bot_stopped(name='app:funpay_component:stop_auto_raise')
async def stop_auto_raise(offers_raiser: OffersRaiser) -> None:
    await offers_raiser.stop()


@router.on_profile_updated(name='app:funpay_component:update_offers_raiser')
async def update_offers_raiser(profile: ProfilePage, offers_raiser: OffersRaiser) -> None:
    await offers_raiser.update(profile)
