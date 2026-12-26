from __future__ import annotations

from .ui import (
    UpdateMenuContext as UpdateMenuContext,
    registry as registry,
)
from .router import router as router
from .menu_ids import UpdatesUIMenuIDs as UpdatesUIMenuIDs
from .callbacks import (
    ApplyUpdateCallback as ApplyUpdateCallback,
    InstallUpdateCallback as InstallUpdateCallback,
    CheckForUpdatesCallback as CheckForUpdatesCallback,
)
