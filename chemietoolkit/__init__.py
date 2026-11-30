__all__ = ["ChemIEToolkit"]


def __getattr__(name):
    if name == "ChemIEToolkit":
        from .interface import ChemIEToolkit

        return ChemIEToolkit
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
