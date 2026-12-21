from __future__ import annotations

from pyconfigtree import BoolParameter
from hubplatform.i18n import I18nString
from hubplatform.app.dispatching import Router

from dothub.loggers import funpay_component as logger
lazy from dothub.app.components.funpay_component import FunPayComponent
lazy from dothub.app.components.funpay_component.component import FunPayComponentState
lazy from dothub.app.components.funpay_component.offers_raiser import OffersRaiser


router = Router(name='app:funpay_component:on_param_change')


@router.on_parameter_value_changed(
    lambda parameter, funpay_properties: parameter is funpay_properties.auto_raise,
    name='app:funpay_component:toggle_auto_raise',
)
async def on_auto_raise_toggled(
    parameter: BoolParameter,
    funpay_component: FunPayComponent,
    offers_raiser: OffersRaiser,
) -> None:
    if not parameter.value:
        await offers_raiser.stop()
        return

    if funpay_component.state is not FunPayComponentState.RUNNING:
        logger.info(I18nString('Auto raise has been enabled, it will start with the component.'))
        return
    await offers_raiser.start(await funpay_component.profile(update=True))
