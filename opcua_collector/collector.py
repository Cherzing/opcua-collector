"""
OPC UA 数据采集器

提供从 OPC UA 服务器采集数据并存储到 MySQL 的核心功能。
"""

import time
import json
import os
import re
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pytz
from opcua import Client, ua
import pymysql

from .config import CollectorConfig
from .exceptions import (
    OPCUAConnectionError,
    OPCUANodeError,
    DatabaseError,
    ConfigurationError,
    NodeCacheError,
    DataCollectionError,
    DataStorageError,
)

logger = logging.getLogger(__name__)


class OPCUACollector:
    """
    OPC UA 数据采集器

    用于从 OPC UA 服务器采集数据并存储到 MySQL 数据库。

    Features:
        - 自动发现 OPC UA 节点
        - 多线程高效数据采集
        - 自动创建和管理数据库表
        - 支持数据追加和历史记录
        - 节点缓存机制
        - 灵活的配置管理

    Usage:
        from opcua_collector import OPCUACollector

        # 使用默认配置
        collector = OPCUACollector(
            opc_url="opc.tcp://localhost:4841",
            db_host="localhost",
            db_name="scada_data"
        )

        # 或使用配置对象
        from opcua_collector import CollectorConfig
        config = CollectorConfig.from_env()
        collector = OPCUACollector(config=config)

        # 启动采集
        collector.start()
    """

    def __init__(
        self,
        opc_url: str = None,
        db_host: str = None,
        db_name: str = None,
        config: CollectorConfig = None,
        **kwargs
    ):
        """
        初始化采集器

        Args:
            opc_url: OPC UA 服务器地址
            db_host: 数据库主机
            db_name: 数据库名称
            config: 配置对象（优先级高于其他参数）
            **kwargs: 其他配置参数
        """
        if config:
            self.config = config
        else:
            # 从环境变量创建配置
            self.config = CollectorConfig.from_env()

            # 应用直接参数
            if opc_url:
                self.config.opc_url = opc_url
            if db_host:
                self.config.db_host = db_host
            if db_name:
                self.config.db_name = db_name

            # 应用其他参数
            for key, value in kwargs.items():
                if hasattr(self.config, key):
                    setattr(self.config, key, value)

        # 验证配置
        errors = self.config.validate()
        if errors:
            raise ConfigurationError("config", f"配置验证失败: {'; '.join(errors)}")

        # 初始化状态
        self._running = False
        self._node_cache: Optional[List[Dict[str, Any]]] = None
        self._last_collect_time: Optional[datetime] = None
        self._collect_count: int = 0
        self._error_count: int = 0

        # 设置时区
        self._timezone = pytz.timezone(self.config.timezone)

        # 设置日志
        self._setup_logging()

        logger.info(f"采集器初始化完成: {self.config}")

    def _setup_logging(self) -> None:
        """设置日志配置"""
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        log_level = getattr(logging, self.config.log_level.upper(), logging.INFO)

        # 配置根日志记录器
        logging.basicConfig(
            level=log_level,
            format=log_format,
            handlers=[
                logging.StreamHandler(),
                *([] if not self.config.log_file else [
                    logging.FileHandler(self.config.log_file, encoding="utf-8")
                ])
            ]
        )

    def _get_bj_time(self) -> datetime:
        """获取北京时间"""
        return datetime.now(self._timezone)

    def _format_time(self, dt: datetime) -> str:
        """格式化时间为 HH-MM 格式"""
        return dt.strftime("%H-%M")

    def _get_table_name(self) -> str:
        """获取当天的表名"""
        return f"device_parameters_{self._get_bj_time().strftime('%Y-%m-%d')}"

    def _ensure_table(self, cursor, table_name: str) -> None:
        """确保表存在，如果不存在则创建"""
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS `{table_name}` (
                `tagname` VARCHAR(255) PRIMARY KEY,
                `description` VARCHAR(500),
                `unit` VARCHAR(50),
                `data_type` VARCHAR(50),
                `value` TEXT
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

    def _get_all_variables(self, node, variables: List = None) -> List:
        """递归获取所有变量节点"""
        if variables is None:
            variables = []
        try:
            if node.get_node_class() == ua.NodeClass.Variable:
                variables.append(node)
            for child in node.get_children():
                self._get_all_variables(child, variables)
        except Exception as e:
            logger.debug(f"获取子节点失败: {e}")
        return variables

    def _build_node_cache(self, client: Client) -> List[Dict[str, Any]]:
        """
        构建节点缓存

        Args:
            client: OPC UA 客户端

        Returns:
            List[Dict[str, Any]]: 节点缓存列表
        """
        logger.info("开始构建节点缓存...")

        objects = client.get_objects_node()

        # 定位目标文件夹（可配置）
        target_folder = None
        for child in objects.get_children():
            browse_name = child.get_browse_name().Name
            if self.config.node_filter:
                if re.match(self.config.node_filter, browse_name):
                    target_folder = child
                    break
            else:
                # 默认查找 rytongTags 文件夹
                if browse_name == "rytongTags":
                    target_folder = child
                    break

        if not target_folder:
            raise OPCUANodeError(
                "root",
                "未找到目标节点文件夹。请检查 node_filter 配置或确认 OPC UA 服务器结构。"
            )

        variables = target_folder.get_children()
        cache = []

        for node in variables:
            try:
                tagname = node.get_browse_name().Name

                # 获取描述
                try:
                    description = node.get_description().Text
                    if not description and self.config.exclude_null:
                        continue
                except Exception:
                    if self.config.exclude_null:
                        continue
                    description = ""

                # 获取单位
                unit = "N/A"
                try:
                    props = node.get_properties()
                    for prop in props:
                        prop_name = prop.get_browse_name().Name
                        if "EngineeringUnits" in prop_name:
                            u_val = prop.get_value()
                            if u_val and hasattr(u_val, "DisplayName"):
                                unit = u_val.DisplayName.Text
                                break
                except Exception:
                    pass

                # 获取数据类型
                data_type = "N/A"
                try:
                    dt_node = client.get_node(node.get_data_type())
                    data_type = dt_node.get_browse_name().Name.upper()
                except Exception:
                    pass

                cache.append({
                    "tagname": tagname,
                    "description": description,
                    "unit": unit,
                    "data_type": data_type,
                    "node_id": node.nodeid.to_string()
                })

            except Exception as e:
                logger.debug(f"处理节点失败: {e}")
                continue

        # 保存缓存到文件
        if self.config.cache_enabled:
            cache_path = Path(self.config.cache_file)
            cache_path.parent.mkdir(parents=True, exist_ok=True)

            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)

            logger.info(f"节点缓存已保存到: {self.config.cache_file}")

        logger.info(f"节点缓存构建完成，共 {len(cache)} 个有效节点")
        return cache

    def _load_node_cache(self) -> Optional[List[Dict[str, Any]]]:
        """
        从文件加载节点缓存

        Returns:
            Optional[List[Dict[str, Any]]]: 节点缓存，如果缓存不存在或过期则返回 None
        """
        if not self.config.cache_enabled:
            return None

        cache_path = Path(self.config.cache_file)
        if not cache_path.exists():
            return None

        # 检查缓存是否过期
        if self.config.cache_ttl > 0:
            mtime = cache_path.stat().st_mtime
            age = time.time() - mtime
            if age > self.config.cache_ttl:
                logger.info(f"节点缓存已过期（{age:.0f}秒 > {self.config.cache_ttl}秒）")
                return None

        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                cache = json.load(f)
            logger.info(f"从缓存加载了 {len(cache)} 个节点")
            return cache
        except Exception as e:
            logger.warning(f"加载节点缓存失败: {e}")
            return None

    def _read_node_value(self, node) -> Any:
        """
        读取单个节点的值

        Args:
            node: OPC UA 节点对象

        Returns:
            Any: 节点值，如果读取失败返回 None
        """
        try:
            return node.get_value()
        except Exception as e:
            logger.debug(f"读取节点值失败: {e}")
            return None

    def _collect_data(self, client: Client, node_cache: List[Dict[str, Any]]) -> List[tuple]:
        """
        采集数据

        Args:
            client: OPC UA 客户端
            node_cache: 节点缓存

        Returns:
            List[tuple]: 采集的数据列表
        """
        logger.info(f"开始采集 {len(node_cache)} 个节点的数据...")

        # 准备节点对象
        nodes = [client.get_node(item["node_id"]) for item in node_cache]

        # 多线程读取节点值
        values = []
        with ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
            futures = {
                executor.submit(self._read_node_value, node): i
                for i, node in enumerate(nodes)
            }

            for future in as_completed(futures):
                idx = futures[future]
                try:
                    value = future.result()
                    values.append((idx, value))
                except Exception as e:
                    logger.warning(f"读取节点 {idx} 失败: {e}")
                    values.append((idx, None))

        # 按索引排序
        values.sort(key=lambda x: x[0])

        # 构建数据列表
        current_time = self._format_time(self._get_bj_time())
        data = []

        for item, (_, value) in zip(node_cache, values):
            value_str = "NULL" if value is None else str(value)
            new_entry = f"{current_time}:{value_str};"

            data.append((
                item["tagname"],
                item["description"],
                item.get("unit", "N/A"),
                item.get("data_type", "N/A"),
                new_entry
            ))

        logger.info(f"数据采集完成，共 {len(data)} 条记录")
        return data

    def _store_data(self, data: List[tuple]) -> None:
        """
        存储数据到数据库

        Args:
            data: 要存储的数据列表
        """
        if not data:
            logger.warning("没有数据需要存储")
            return

        table_name = self._get_table_name()
        logger.info(f"开始存储数据到表: {table_name}")

        try:
            # 连接数据库
            conn = pymysql.connect(
                host=self.config.db_host,
                port=self.config.db_port,
                user=self.config.db_user,
                password=self.config.db_password,
                database=self.config.db_name,
                charset=self.config.db_charset
            )
            cursor = conn.cursor()

            # 确保表存在
            self._ensure_table(cursor, table_name)

            # 批量插入数据
            cursor.executemany(f"""
                INSERT INTO `{table_name}` (tagname, description, unit, data_type, value)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE value = CONCAT(IFNULL(value, ''), VALUES(value))
            """, data)

            conn.commit()
            logger.info(f"数据存储成功，共 {len(data)} 条记录")

        except pymysql.Error as e:
            raise DatabaseError("insert", f"数据存储失败: {e}", e)
        finally:
            if "cursor" in locals():
                cursor.close()
            if "conn" in locals():
                conn.close()

    def collect_once(self) -> Dict[str, Any]:
        """
        执行一次数据采集

        Returns:
            Dict[str, Any]: 采集结果统计
        """
        start_time = time.time()
        result = {
            "success": False,
            "timestamp": self._get_bj_time().isoformat(),
            "node_count": 0,
            "record_count": 0,
            "duration": 0,
            "error": None
        }

        try:
            # 连接 OPC UA 服务器
            client = Client(self.config.opc_url)
            if self.config.opc_username:
                client.set_user(self.config.opc_username)
            if self.config.opc_password:
                client.set_password(self.config.opc_password)

            client.connect()

            try:
                # 加载或构建节点缓存
                if self._node_cache is None:
                    self._node_cache = self._load_node_cache()
                    if self._node_cache is None:
                        self._node_cache = self._build_node_cache(client)

                result["node_count"] = len(self._node_cache)

                # 采集数据
                data = self._collect_data(client, self._node_cache)
                result["record_count"] = len(data)

                # 存储数据
                self._store_data(data)

                result["success"] = True
                self._collect_count += 1
                self._last_collect_time = self._get_bj_time()

            finally:
                client.disconnect()

        except Exception as e:
            self._error_count += 1
            result["error"] = str(e)
            logger.error(f"数据采集失败: {e}")
            raise

        finally:
            result["duration"] = time.time() - start_time

        return result

    def start(self, blocking: bool = True) -> None:
        """
        启动数据采集

        Args:
            blocking: 是否阻塞运行。如果为 True，将持续采集直到调用 stop()。
                     如果为 False，只执行一次采集。
        """
        if self._running:
            logger.warning("采集器已在运行中")
            return

        self._running = True
        logger.info("启动数据采集...")

        if blocking:
            self._run_loop()
        else:
            self.collect_once()

    def _run_loop(self) -> None:
        """运行采集循环"""
        while self._running:
            try:
                result = self.collect_once()
                logger.info(
                    f"[{result['timestamp']}] 采集完成: "
                    f"{result['record_count']} 条记录, "
                    f"耗时 {result['duration']:.2f}秒"
                )
            except Exception as e:
                logger.error(f"采集失败: {e}")

            # 等待下一次采集
            if self._running:
                time.sleep(self.config.collect_interval)

    def stop(self) -> None:
        """停止数据采集"""
        if not self._running:
            logger.warning("采集器未在运行")
            return

        self._running = False
        logger.info("停止数据采集...")

    def get_status(self) -> Dict[str, Any]:
        """
        获取采集器状态

        Returns:
            Dict[str, Any]: 状态信息
        """
        return {
            "running": self._running,
            "last_collect_time": self._last_collect_time.isoformat() if self._last_collect_time else None,
            "collect_count": self._collect_count,
            "error_count": self._error_count,
            "node_count": len(self._node_cache) if self._node_cache else 0,
            "config": {
                "opc_url": self.config.opc_url,
                "db_host": self.config.db_host,
                "db_name": self.config.db_name,
                "collect_interval": self.config.collect_interval,
            }
        }

    def clear_cache(self) -> None:
        """清除节点缓存"""
        self._node_cache = None
        cache_path = Path(self.config.cache_file)
        if cache_path.exists():
            cache_path.unlink()
            logger.info(f"节点缓存已清除: {self.config.cache_file}")

    def refresh_cache(self, client: Client = None) -> List[Dict[str, Any]]:
        """
        刷新节点缓存

        Args:
            client: OPC UA 客户端。如果为 None，会创建新的连接。

        Returns:
            List[Dict[str, Any]]: 新的节点缓存
        """
        if client is None:
            client = Client(self.config.opc_url)
            if self.config.opc_username:
                client.set_user(self.config.opc_username)
            if self.config.opc_password:
                client.set_password(self.config.opc_password)

            client.connect()
            try:
                self._node_cache = self._build_node_cache(client)
            finally:
                client.disconnect()
        else:
            self._node_cache = self._build_node_cache(client)

        return self._node_cache

    def __enter__(self):
        """上下文管理器入口"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop()
        return False
