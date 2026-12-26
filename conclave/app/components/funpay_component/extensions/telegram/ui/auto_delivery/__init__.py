from __future__ import annotations

from .ui import registry as registry
from .router import router as router
from .states import BindingGoodsSourceState as BindingGoodsSourceState
from .menu_ids import AutoDeliveryMenuIDs as AutoDeliveryMenuIDs
from .callbacks import (
    OpenBindGoodsMenuCallback as OpenBindGoodsMenuCallback,
    DeleteAutoDeliveryRuleCallback as DeleteAutoDeliveryRuleCallback,
    BindGoodsSourceToAutoDeliveryCallback as BindGoodsSourceToAutoDeliveryCallback,
)
