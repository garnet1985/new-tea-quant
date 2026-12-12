"""Project Context facade — public entry for project path / config / meta / cache / discovery."""

from .core.namespaces import (
    PathNamespace,
    MetaNamespace,
    CacheNamespace,
    ConfigNamespace,
    DiscoveryNamespace,
    TypesNamespace,
)


class ProjectContext:
    """ProjectContext module facade."""

    # namespace instances (static attributes)
    path = PathNamespace()
    meta = MetaNamespace()
    cache = CacheNamespace()
    config = ConfigNamespace()
    discovery = DiscoveryNamespace()
    types = TypesNamespace

    _debug = False

    @classmethod
    def is_debug(cls) -> bool:
        return cls._debug

    @classmethod
    def debug_on(cls) -> None:
        cls._debug = True

    @classmethod
    def debug_off(cls) -> None:
        cls._debug = False


__all__ = ['ProjectContext']