"""
OPC UA Collector - 工业数据采集工具

一个用于从 OPC UA 服务器采集数据并存储到 MySQL 的 Python 库。

主要功能：
- 自动发现 OPC UA 节点
- 多线程高效数据采集
- 自动创建和管理数据库表
- 支持数据追加和历史记录
- 灵活的配置管理

基本使用：
    from opcua_collector import OPCUACollector

    collector = OPCUACollector(
        opc_url="opc.tcp://localhost:4841",
        db_host="localhost",
        db_name="scada_data"
    )
    collector.start()
"""

__version__ = "1.0.0"
__author__ = "Your Name"
__email__ = "your.email@example.com"

from .collector import OPCUACollector
from .config import CollectorConfig
from .exceptions import (
    OPCUAConnectionError,
    OPCUANodeError,
    DatabaseError,
    ConfigurationError
)

__all__ = [
    "OPCUACollector",
    "CollectorConfig",
    "OPCUAConnectionError",
    "OPCUANodeError",
    "DatabaseError",
    "ConfigurationError",
]
