from .io import read, read_chunked, read_chunked_eda, read_eda
from .large import LargeDataset
from .accessor import NowEDAAccessor as NowEDAAccessor
from ._dataframe_methods import register_dataframe_methods as _register_dataframe_methods

from ._version import __version__

_register_dataframe_methods()

__all__ = ["read_eda", "read_chunked_eda", "LargeDataset", "__version__", "read", "read_chunked"]
