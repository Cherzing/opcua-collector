# OPC UA Collector

[![PyPI version](https://badge.fury.io/py/opcua-collector.svg)](https://badge.fury.io/py/opcua-collector)
[![Python Versions](https://img.shields.io/pypi/pyversions/opcua-collector.svg)](https://pypi.org/project/opcua-collector/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**OPC UA 工业数据采集工具** - 从 OPC UA 服务器采集数据并存储到 MySQL

一个用于工业数据采集的 Python 库，支持从 OPC UA 服务器自动发现和采集节点数据，并存储到 MySQL 数据库。

---

## 特性

- 🔍 **自动节点发现** - 自动扫描 OPC UA 服务器的节点结构
- ⚡ **多线程采集** - 使用线程池高效采集大量节点数据
- 💾 **MySQL 存储** - 自动创建表结构，支持数据追加和历史记录
- 📦 **节点缓存** - 缓存节点信息，减少重复查询
- 🔧 **灵活配置** - 支持环境变量、配置文件和直接参数
- 📊 **状态监控** - 实时查看采集状态和统计信息
- 🛡️ **错误处理** - 完善的异常处理和日志记录

---

## 安装

### 使用 pip 安装

```bash
pip install opcua-collector
```

### 从源码安装

```bash
git clone https://github.com/YOUR_USERNAME/opcua-collector.git
cd opcua-collector
pip install -e .
```

---

## 快速开始

### 基本使用

```python
from opcua_collector import OPCUACollector

# 创建采集器
collector = OPCUACollector(
    opc_url="opc.tcp://localhost:4841",
    opc_username="admin",
    opc_password="admin",
    db_host="localhost",
    db_user="root",
    db_password="password",
    db_name="scada_data"
)

# 执行一次采集
result = collector.collect_once()
print(f"采集完成: {result['record_count']} 条记录")
```

### 持续采集

```python
from opcua_collector import OPCUACollector

collector = OPCUACollector(
    opc_url="opc.tcp://localhost:4841",
    db_host="localhost",
    db_name="scada_data",
    collect_interval=60  # 每 60 秒采集一次
)

# 启动持续采集（阻塞模式）
try:
    collector.start(blocking=True)
except KeyboardInterrupt:
    collector.stop()
```

### 使用上下文管理器

```python
from opcua_collector import OPCUACollector

with OPCUACollector(
    opc_url="opc.tcp://localhost:4841",
    db_host="localhost",
    db_name="scada_data"
) as collector:
    result = collector.collect_once()
    print(f"采集完成: {result['record_count']} 条记录")
```

### 使用配置对象

```python
from opcua_collector import OPCUACollector, CollectorConfig

# 从环境变量创建配置
config = CollectorConfig.from_env()

# 或从配置文件创建
config = CollectorConfig.from_file("config.json")

# 或直接创建
config = CollectorConfig(
    opc_url="opc.tcp://localhost:4841",
    db_host="localhost",
    db_name="scada_data",
    collect_interval=60
)

collector = OPCUACollector(config=config)
```

---

## 配置

### 环境变量

```bash
# OPC UA 配置
export OPCUA_URL="opc.tcp://localhost:4841"
export OPCUA_USERNAME="admin"
export OPCUA_PASSWORD="admin"
export OPCUA_TIMEOUT=10000

# 数据库配置
export DB_HOST="localhost"
export DB_PORT=3306
export DB_USER="root"
export DB_PASSWORD="password"
export DB_NAME="scada_data"

# 采集配置
export COLLECT_INTERVAL=60
export MAX_WORKERS=100
export BATCH_SIZE=1000

# 缓存配置
export CACHE_ENABLED=true
export CACHE_FILE="node_cache.json"
export CACHE_TTL=3600

# 日志配置
export LOG_LEVEL="INFO"
export LOG_FILE="collector.log"
```

### 配置文件

创建 `config.json`:

```json
{
    "opc_url": "opc.tcp://localhost:4841",
    "opc_username": "admin",
    "opc_password": "admin",
    "db_host": "localhost",
    "db_user": "root",
    "db_password": "password",
    "db_name": "scada_data",
    "collect_interval": 60,
    "max_workers": 100,
    "cache_enabled": true,
    "cache_file": "node_cache.json"
}
```

然后使用：

```python
config = CollectorConfig.from_file("config.json")
collector = OPCUACollector(config=config)
```

---

## 高级功能

### 节点过滤

```python
collector = OPCUACollector(
    opc_url="opc.tcp://localhost:4841",
    db_host="localhost",
    db_name="scada_data",
    node_filter="rytongTags.*"  # 正则表达式过滤节点
)
```

### 获取采集状态

```python
status = collector.get_status()
print(f"运行状态: {status['running']}")
print(f"采集次数: {status['collect_count']}")
print(f"错误次数: {status['error_count']}")
print(f"节点数量: {status['node_count']}")
```

### 刷新节点缓存

```python
# 清除缓存
collector.clear_cache()

# 刷新缓存
collector.refresh_cache()
```

---

## 数据库结构

采集器会自动创建以下表结构：

```sql
CREATE TABLE IF NOT EXISTS `device_parameters_YYYY-MM-DD` (
    `tagname` VARCHAR(255) PRIMARY KEY,
    `description` VARCHAR(500),
    `unit` VARCHAR(50),
    `data_type` VARCHAR(50),
    `value` TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

数据格式示例：

| tagname | description | unit | data_type | value |
|---------|-------------|------|-----------|-------|
| N5DCS.SADUAGP44_BS@CXM | #4角UAGP4层二次风挡板偏置_手动设定值 | N/A | Float | 12-00:0;12-01:0; |
| N5DCS.SADE24_MA@CXM | #4角E2层二次风挡板_手动指令值 | N/A | Float | 12-00:6.36;12-01:6.4; |

---

## 异常处理

采集器定义了以下异常：

- `OPCUAConnectionError` - OPC UA 连接错误
- `OPCUANodeError` - OPC UA 节点错误
- `DatabaseError` - 数据库错误
- `ConfigurationError` - 配置错误
- `NodeCacheError` - 节点缓存错误
- `DataCollectionError` - 数据采集错误
- `DataStorageError` - 数据存储错误

```python
from opcua_collector import OPCUACollector, OPCUAConnectionError, DatabaseError

try:
    collector = OPCUACollector(
        opc_url="opc.tcp://localhost:4841",
        db_host="localhost",
        db_name="scada_data"
    )
    collector.collect_once()
except OPCUAConnectionError as e:
    print(f"连接失败: {e}")
except DatabaseError as e:
    print(f"数据库错误: {e}")
except Exception as e:
    print(f"其他错误: {e}")
```

---

## 命令行工具

安装后，可以使用命令行工具：

```bash
# 执行一次采集
opcua-collector collect --config config.json

# 启动持续采集
opcua-collector start --config config.json --interval 60

# 查看采集状态
opcua-collector status --config config.json

# 清除缓存
opcua-collector clear-cache --config config.json
```

---

## 开发

### 安装开发依赖

```bash
pip install -e ".[dev]"
```

### 运行测试

```bash
pytest
```

### 代码格式化

```bash
black opcua_collector tests
flake8 opcua_collector tests
```

### 类型检查

```bash
mypy opcua_collector
```

---

## 贡献

欢迎贡献！请查看 [CONTRIBUTING.md](CONTRIBUTING.md) 了解详情。

1. Fork 本仓库
2. 创建你的分支 (`git checkout -b feature/amazing-feature`)
3. 提交你的更改 (`git commit -m 'Add amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 创建 Pull Request

---

## 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

---

## 致谢

- [opcua](https://github.com/FreeOpcUa/python-opcua) - Python OPC UA 库
- [PyMySQL](https://github.com/PyMySQL/PyMySQL) - MySQL 驱动
- [pytz](https://pythonhosted.org/pytz/) - 时区处理

---

## 相关项目

- [FreeOpcUa](https://github.com/FreeOpcUa) - OPC UA 开源实现
- [opcua-asyncio](https://github.com/FreeOpcUa/opcua-asyncio) - 异步 OPC UA 库

---

**如果这个项目对你有帮助，请给我们一个 ⭐ Star！**
