"""Font registration utilities (delegated to ``doxtr_theme_core.fonts``)."""

from __future__ import annotations

import sys

import doxtr_theme_core.fonts as _core_fonts

sys.modules[__name__] = _core_fonts
