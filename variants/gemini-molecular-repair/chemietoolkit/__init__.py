"""ChemIE toolkit public API.

Keep the heavyweight Torch-backed interface lazy so utility and validation
modules can be imported without initializing the extraction models.  Existing
``from chemietoolkit import ChemIEToolkit`` callers retain the same API.
"""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .interface import ChemIEToolkit as ChemIEToolkit

__all__ = ["ChemIEToolkit"]


def __getattr__(name: str) -> Any:
    if name == "ChemIEToolkit":
        from .interface import ChemIEToolkit

        return ChemIEToolkit
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

