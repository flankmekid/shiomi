import importlib
import pkgutil
from pathlib import Path

from .base import Module

__all__ = ["Module"]


def _discover_modules() -> list[type[Module]]:
    modules: list[type[Module]] = []
    package_path = Path(__file__).parent
    for _, module_name, _ in pkgutil.iter_modules([str(package_path)]):
        if module_name == "base":
            continue
        mod = importlib.import_module(f".{module_name}", package="shiomi.modules")
        for attr_name in dir(mod):
            attr = getattr(mod, attr_name)
            if isinstance(attr, type) and issubclass(attr, Module) and attr is not Module:
                modules.append(attr)
    return modules


DISCOVERED_MODULES: list[type[Module]] = _discover_modules()
