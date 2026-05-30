"""
异常定义模块

定义 OPC UA Collector 的所有自定义异常。
"""


class OPCUAConnectionError(Exception):
    """
    OPC UA 连接错误

    当无法连接到 OPC UA 服务器时抛出。

    Attributes:
        url: OPC UA 服务器地址
        message: 错误信息
        original_error: 原始异常
    """

    def __init__(self, url: str, message: str = "", original_error: Exception = None):
        self.url = url
        self.message = message or f"无法连接到 OPC UA 服务器: {url}"
        self.original_error = original_error
        super().__init__(self.message)


class OPCUANodeError(Exception):
    """
    OPC UA 节点错误

    当访问或读取 OPC UA 节点失败时抛出。

    Attributes:
        node_id: 节点 ID
        message: 错误信息
        original_error: 原始异常
    """

    def __init__(self, node_id: str, message: str = "", original_error: Exception = None):
        self.node_id = node_id
        self.message = message or f"OPC UA 节点访问失败: {node_id}"
        self.original_error = original_error
        super().__init__(self.message)


class DatabaseError(Exception):
    """
    数据库错误

    当数据库操作失败时抛出。

    Attributes:
        operation: 操作类型
        message: 错误信息
        original_error: 原始异常
    """

    def __init__(self, operation: str, message: str = "", original_error: Exception = None):
        self.operation = operation
        self.message = message or f"数据库操作失败: {operation}"
        self.original_error = original_error
        super().__init__(self.message)


class ConfigurationError(Exception):
    """
    配置错误

    当配置无效或缺失时抛出。

    Attributes:
        field: 配置字段名
        message: 错误信息
    """

    def __init__(self, field: str, message: str = ""):
        self.field = field
        self.message = message or f"配置错误: {field}"
        super().__init__(self.message)


class NodeCacheError(Exception):
    """
    节点缓存错误

    当节点缓存操作失败时抛出。

    Attributes:
        cache_file: 缓存文件路径
        message: 错误信息
        original_error: 原始异常
    """

    def __init__(self, cache_file: str, message: str = "", original_error: Exception = None):
        self.cache_file = cache_file
        self.message = message or f"节点缓存操作失败: {cache_file}"
        self.original_error = original_error
        super().__init__(self.message)


class DataCollectionError(Exception):
    """
    数据采集错误

    当数据采集过程失败时抛出。

    Attributes:
        node_count: 尝试采集的节点数量
        message: 错误信息
        original_error: 原始异常
    """

    def __init__(self, node_count: int, message: str = "", original_error: Exception = None):
        self.node_count = node_count
        self.message = message or f"数据采集失败，尝试采集 {node_count} 个节点"
        self.original_error = original_error
        super().__init__(self.message)


class DataStorageError(Exception):
    """
    数据存储错误

    当数据存储到数据库失败时抛出。

    Attributes:
        table_name: 目标表名
        record_count: 尝试存储的记录数量
        message: 错误信息
        original_error: 原始异常
    """

    def __init__(
        self,
        table_name: str,
        record_count: int,
        message: str = "",
        original_error: Exception = None
    ):
        self.table_name = table_name
        self.record_count = record_count
        self.message = message or f"数据存储失败: {table_name}，{record_count} 条记录"
        self.original_error = original_error
        super().__init__(self.message)
