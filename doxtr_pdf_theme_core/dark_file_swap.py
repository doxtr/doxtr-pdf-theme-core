"""Dark file swap mechanism (delegated to ``doxtr_theme_core.dark_file_swap``)."""

from __future__ import annotations

import sys

import doxtr_theme_core.dark_file_swap as _core_dark_file_swap

sys.modules[__name__] = _core_dark_file_swap
