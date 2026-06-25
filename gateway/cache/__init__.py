"""缓存层：避免重复消耗资源；命中时下游模型也无需再付费。"""

from gateway.cache.base import BaseCache, NullCache
from gateway.cache.sqlite_cache import SQLiteCache
from gateway.cache.keys import make_cache_key

__all__ = ["BaseCache", "NullCache", "SQLiteCache", "make_cache_key"]
