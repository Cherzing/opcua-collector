"""
配置管理模块

提供灵活的配置管理，支持环境变量、配置文件和直接参数传递。
"""

import os
import json
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path


@dataclass
class CollectorConfig:
    """
    采集器配置类

    支持三种配置方式：
    1. 直接参数传递
    2. 环境变量
    3. 配置文件

    优先级：直接参数 > 环境变量 > 配置文件 > 默认值
    """

    # OPC UA 配置
    opc_url: str = "opc.tcp://localhost:4841"
    opc_username: Optional[str] = None
    opc_password: Optional[str] = None
    opc_timeout: int = 10000  # 毫秒

    # 数据库配置
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "scada_data"
    db_charset: str = "utf8mb4"

    # 采集配置
    collect_interval: int = 60  # 秒
    max_workers: int = 100  # 最大线程数
    batch_size: int = 1000  # 批量插入大小

    # 缓存配置
    cache_enabled: bool = True
    cache_file: str = "node_cache.json"
    cache_ttl: int = 3600  # 缓存过期时间（秒）

    # 日志配置
    log_level: str = "INFO"
    log_file: Optional[str] = None

    # 节点过滤
    node_filter: Optional[str] = None  # 节点名称过滤正则
    exclude_null: bool = True  # 排除空值节点

    # 时区配置
    timezone: str = "Asia/Shanghai"

    @classmethod
    def from_env(cls) -> "CollectorConfig":
        """
        从环境变量创建配置

        环境变量命名规则：
        - OPCUA_URL -> opc_url
        - OPCUA_USERNAME -> opc_username
        - DB_HOST -> db_host
        - COLLECT_INTERVAL -> collect_interval
        等等

        Returns:
            CollectorConfig: 配置实例
        """
        config = cls()

        # OPC UA 配置
        if url := os.getenv("OPCUA_URL"):
            config.opc_url = url
        if username := os.getenv("OPCUA_USERNAME"):
            config.opc_username = username
        if password := os.getenv("OPCUA_PASSWORD"):
            config.opc_password = password
        if timeout := os.getenv("OPCUA_TIMEOUT"):
            config.opc_timeout = int(timeout)

        # 数据库配置
        if host := os.getenv("DB_HOST"):
            config.db_host = host
        if port := os.getenv("DB_PORT"):
            config.db_port = int(port)
        if user := os.getenv("DB_USER"):
            config.db_user = user
        if password := os.getenv("DB_PASSWORD"):
            config.db_password = password
        if name := os.getenv("DB_NAME"):
            config.db_name = name
        if charset := os.getenv("DB_CHARSET"):
            config.db_charset = charset

        # 采集配置
        if interval := os.getenv("COLLECT_INTERVAL"):
            config.collect_interval = int(interval)
        if workers := os.getenv("MAX_WORKERS"):
            config.max_workers = int(workers)
        if batch := os.getenv("BATCH_SIZE"):
            config.batch_size = int(batch)

        # 缓存配置
        if enabled := os.getenv("CACHE_ENABLED"):
            config.cache_enabled = enabled.lower() in ("true", "1", "yes")
        if file := os.getenv("CACHE_FILE"):
            config.cache_file = file
        if ttl := os.getenv("CACHE_TTL"):
            config.cache_ttl = int(ttl)

        # 日志配置
        if level := os.getenv("LOG_LEVEL"):
            config.log_level = level
        if file := os.getenv("LOG_FILE"):
            config.log_file = file

        # 节点过滤
        if filter_pattern := os.getenv("NODE_FILTER"):
            config.node_filter = filter_pattern
        if exclude := os.getenv("EXCLUDE_NULL"):
            config.exclude_null = exclude.lower() in ("true", "1", "yes")

        # 时区配置
        if tz := os.getenv("TIMEZONE"):
            config.timezone = tz

        return config

    @classmethod
    def from_file(cls, file_path: str) -> "CollectorConfig":
        """
        从 JSON 配置文件创建配置

        Args:
            file_path: 配置文件路径

        Returns:
            CollectorConfig: 配置实例

        Raises:
            FileNotFoundError: 配置文件不存在
            json.JSONDecodeError: 配置文件格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {file_path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        config = cls()
        for key, value in data.items():
            if hasattr(config, key):
                setattr(config, key, value)

        return config

    def to_dict(self) -> dict:
        """
        将配置转换为字典

        Returns:
            dict: 配置字典
        """
        result = {}
        for key, value in self.__dict__.items():
            if value is not None:
                result[key] = value
        return result

    def to_file(self, file_path: str) -> None:
        """
        将配置保存到 JSON 文件

        Args:
            file_path: 配置文件路径
        """
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    def validate(self) -> list[str]:
        """
        验证配置

        Returns:
            list[str]: 错误信息列表，空列表表示配置有效
        """
        errors = []

        # 验证 OPC UA 配置
        if not self.opc_url:
            errors.append("OPC UA URL 不能为空")
        elif not self.opc_url.startswith("opc.tcp://"):
            errors.append("OPC UA URL 必须以 opc.tcp:// 开头")

        # 验证数据库配置
        if not self.db_host:
            errors.append("数据库主机不能为空")
        if not self.db_name:
            errors.append("数据库名称不能为空")
        if self.db_port < 1 or self.db_port > 65535:
            errors.append("数据库端口必须在 1-65535 之间")

        # 验证采集配置
        if self.collect_interval < 1:
            errors.append("采集间隔必须大于 0")
        if self.max_workers < 1:
            errors.append("最大线程数必须大于 0")
        if self.batch_size < 1:
            errors.append("批量大小必须大于 0")

        # 验证缓存配置
        if self.cache_ttl < 0:
            errors.append("缓存 TTL 不能为负数")

        return errors

    def __str__(self) -> str:
        """返回配置的字符串表示（隐藏敏感信息）"""
        sensitive_fields = {"opc_password", "db_password"}
        parts = []
        for key, value in self.__dict__.items():
            if key in sensitive_fields:
                parts.append(f"{key}=***")
            else:
                parts.append(f"{key}={value}")
        return f"CollectorConfig({', '.join(parts)})"
