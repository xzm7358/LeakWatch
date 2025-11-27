"""LeakWatch Linux memory leak detection toolkit."""

from importlib import metadata


def __getattr__(name: str):
    if name == "__version__":
        try:
            return metadata.version("leakwatch")
        except metadata.PackageNotFoundError:  # pragma: no cover
            return "0.0.0"
    raise AttributeError(name)


__all__ = ["__version__"]
