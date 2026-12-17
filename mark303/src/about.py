from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("mark303")
except PackageNotFoundError:
    __version__ = "1.1.5"
