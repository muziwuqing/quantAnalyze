import redis
import json
import pickle
from typing import Any, Optional, Union, List
from datetime import datetime, timedelta
from config.settings import settings
from loguru import logger


class CacheManager:
    """缓存管理器"""
    
    def __init__(self):
        self.redis_client = None
        self._connect_redis()
    
    def _connect_redis(self):
        """连接Redis"""
        try:
            self.redis_client = redis.from_url(
                settings.redis_url,
                decode_responses=False,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True
            )
            # 测试连接
            self.redis_client.ping()
            logger.info("Redis连接成功")
        except Exception as e:
            logger.warning(f"Redis连接失败，将使用内存缓存: {e}")
            self.redis_client = None
            self._memory_cache = {}
    
    def set(
        self, 
        key: str, 
        value: Any, 
        ttl: Optional[int] = None
    ) -> bool:
        """设置缓存"""
        try:
            if self.redis_client:
                # 使用Redis缓存
                serialized_value = pickle.dumps(value)
                if ttl:
                    return self.redis_client.setex(key, ttl, serialized_value)
                else:
                    return self.redis_client.set(key, serialized_value)
            else:
                # 使用内存缓存
                expire_time = datetime.now() + timedelta(seconds=ttl or settings.cache_ttl)
                self._memory_cache[key] = {
                    'value': value,
                    'expire': expire_time
                }
                return True
        except Exception as e:
            logger.error(f"设置缓存失败 {key}: {e}")
            return False
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        try:
            if self.redis_client:
                # 从Redis获取
                value = self.redis_client.get(key)
                if value:
                    return pickle.loads(value)
                return None
            else:
                # 从内存缓存获取
                if key in self._memory_cache:
                    cache_item = self._memory_cache[key]
                    if datetime.now() < cache_item['expire']:
                        return cache_item['value']
                    else:
                        # 过期，删除
                        del self._memory_cache[key]
                return None
        except Exception as e:
            logger.error(f"获取缓存失败 {key}: {e}")
            return None
    
    def delete(self, key: str) -> bool:
        """删除缓存"""
        try:
            if self.redis_client:
                return bool(self.redis_client.delete(key))
            else:
                if key in self._memory_cache:
                    del self._memory_cache[key]
                return True
        except Exception as e:
            logger.error(f"删除缓存失败 {key}: {e}")
            return False
    
    def exists(self, key: str) -> bool:
        """检查缓存是否存在"""
        try:
            if self.redis_client:
                return bool(self.redis_client.exists(key))
            else:
                return key in self._memory_cache and \
                       datetime.now() < self._memory_cache[key]['expire']
        except Exception as e:
            logger.error(f"检查缓存存在性失败 {key}: {e}")
            return False
    
    def clear_pattern(self, pattern: str) -> int:
        """按模式清理缓存"""
        try:
            if self.redis_client:
                keys = self.redis_client.keys(pattern)
                if keys:
                    return self.redis_client.delete(*keys)
                return 0
            else:
                # 内存缓存模式匹配
                import fnmatch
                keys_to_delete = [
                    key for key in self._memory_cache.keys()
                    if fnmatch.fnmatch(key, pattern)
                ]
                for key in keys_to_delete:
                    del self._memory_cache[key]
                return len(keys_to_delete)
        except Exception as e:
            logger.error(f"清理缓存失败 {pattern}: {e}")
            return 0
    
    def get_ttl(self, key: str) -> int:
        """获取缓存剩余时间"""
        try:
            if self.redis_client:
                return self.redis_client.ttl(key)
            else:
                if key in self._memory_cache:
                    remaining = self._memory_cache[key]['expire'] - datetime.now()
                    return max(0, int(remaining.total_seconds()))
                return -1
        except Exception as e:
            logger.error(f"获取缓存TTL失败 {key}: {e}")
            return -1
    
    def health_check(self) -> dict:
        """健康检查"""
        status = {
            "redis_connected": False,
            "memory_cache_size": 0,
            "cache_type": "memory"
        }
        
        if self.redis_client:
            try:
                self.redis_client.ping()
                status["redis_connected"] = True
                status["cache_type"] = "redis"
                # 获取Redis信息
                info = self.redis_client.info()
                status["redis_memory"] = info.get("used_memory_human", "unknown")
            except:
                status["redis_connected"] = False
        
        if not self.redis_client or not status["redis_connected"]:
            status["memory_cache_size"] = len(self._memory_cache)
        
        return status


# 全局缓存管理器实例
cache_manager = CacheManager()


def cache_key(*args, **kwargs) -> str:
    """生成缓存键"""
    key_parts = [str(arg) for arg in args]
    key_parts.extend([f"{k}:{v}" for k, v in sorted(kwargs.items())])
    return ":".join(key_parts)


def cached(ttl: Optional[int] = None, key_prefix: str = ""):
    """缓存装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            # 生成缓存键
            cache_key_str = f"{key_prefix}:{func.__name__}:{cache_key(*args, **kwargs)}"
            
            # 尝试从缓存获取
            cached_result = cache_manager.get(cache_key_str)
            if cached_result is not None:
                return cached_result
            
            # 执行函数
            result = func(*args, **kwargs)
            
            # 存入缓存
            if result is not None:
                cache_manager.set(cache_key_str, result, ttl)
            
            return result
        return wrapper
    return decorator