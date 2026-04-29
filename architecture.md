# 项目架构说明（airline_tickets_scraper）

本文档概括本项目的模块划分、职责边界和数据流，便于后续维护与扩展。

## 总体目标

在 **携程机票频道**（`flights.ctrip.com`）上，用 **Selenium** 模拟用户完成查询，抓取航班列表字段，支持 **地理扩散（便捷逻辑）** 批量搜索，最终导出 **Excel** 供筛选排序。

设计原则：**单次航线抓取** 与 **多城市组合调度** 分离；业务规则可配置；页面交互与解析集中在一处，便于随 DOM 变化迭代。

---

## 目录与职责一览

| 路径 | 职责 |
|------|------|
| `src/main.py` | CLI 入口：参数解析、便捷逻辑子命令、调用组合管理器与爬虫、异常时写日志、导出 |
| `src/models.py` | 数据结构：`SearchRequest`、`SearchPair`、`FlightRecord`（含 `to_dict` 等） |
| `src/config.py` | 路径常量、默认便捷逻辑字典 |
| `src/logic_store.py` | 便捷逻辑持久化（JSON 读写、增删规则） |
| `src/pair_manager.py` | 根据用户输入与便捷逻辑，生成待抓取的 **城市对** 列表 |
| `src/ctrip_scraper.py` | **核心**：浏览器生命周期、表单填写、日期月历、搜索、列表滚动、DOM 解析、运行日志 |
| `src/exporter.py` | 将 `FlightRecord` 转为带 **中文表头** 的 Excel |
| `data/convenience_logic.json` | 用户可编辑的便捷逻辑存储（由 `logic_store` 管理） |
| `output/` | 默认 Excel 输出目录 |
| `prompt/key_html_item.md` | 人工维护的页面 HTML 片段参考（开发时对照选择器，非运行时依赖） |

运行时在 **当前工作目录** 下还会生成 `ctrip_scraper_YYYYMMDD_HHMMSS.log`（由 `CtripFlightScraper` 创建），用于排查步骤与异常栈。

---

## 分层思路

### 1. 入口层：`main.py`

- **抓取模式**：`--origin` / `--destination` / `--date` 必填；可选 `--start-time`、`--end-time` 在解析结果时过滤。
- **地理扩散开关**：`--disable-convenience` 为真时只做 **一对城市**；默认开启时由 `SearchPairManager` 展开。
- **便捷逻辑管理**：`--show-rules`、`--add-rule-city` + `--add-rule-nearby`、`--remove-rule-city` + `--remove-rule-nearby` 只操作 JSON，不启动浏览器。
- **错误处理**：抓取或导出异常时调用 `scraper.log_exception()`，把完整 traceback 写入同一套运行日志，并在控制台打印。

### 2. 领域模型：`models.py`

- **`SearchRequest`**：一次用户意图（出发、到达、日期、可选时间窗）。
- **`SearchPair`**：实际要执行的 **城市 A → 城市 B**（已由 Manager 展开）。
- **`FlightRecord`**：单条航班结果，字段与导出列一致（含航班号、共享航班等）；`to_dict()` 将布尔共享转为「是/否」供 Excel 使用。

### 3. 配置与持久化：`config.py` + `logic_store.py`

- **`config.py`**：统一 `PROJECT_ROOT`、`DATA_DIR`、`LOGIC_FILE`、`OUTPUT_DIR`，以及内置默认扩散规则（如上海周边、成都–重庆）。
- **`ConvenienceLogicStore`**：若 JSON 不存在则用默认规则初始化；提供加载、保存、按城市增删附近城市。

### 4. 组合调度：`pair_manager.py`

- **`SearchPairManager.build_pairs(request, enable_convenience=True)`**  
  - 开启便捷逻辑：对起点、终点分别 **扩展** 为城市列表（主城市 + 配置的附近城市），再 **笛卡尔积** 去重得到 `SearchPair` 列表。  
  - 关闭：`[(origin, destination)]` 一条。

### 5. 页面抓取：`ctrip_scraper.py`（最重模块）

职责可拆为：

| 子职责 | 思路 |
|--------|------|
| 浏览器 | Chrome + 可选无头；`WebDriverWait` 控制超时 |
| 行程类型 | 尽量切到 **单程**，避免返程日期干扰 |
| 城市 | 输入框 `owDCity` / `owACity` 等；优先点击联想项，失败再回车 |
| 日期 | **只读输入框**：点击打开 **双月历** `date-multi`，按可见月份与目标日比较，**prev/next** 翻月，点击 `data-testid="date-day-YYYY-MM-DD"`；不用直接改 input 值 |
| 搜索 | 先 ESC 减轻日期浮层遮挡；必要时滚动 + 普通点击 / JS 点击；搜索后固定等待再拉列表 |
| 列表加载 | 等待航班卡片出现后 **滚动**，随机间隔，直到数量稳定，避免只抓到首屏约 10 条 |
| 解析 | 以 `flight-item` 为卡片根；时间/机场/价格/航司；**航班号与机型** 统一从 `span.plane-No` 解析（正则 + 文本节点/子 span）；**共享** 仅判断 `span.plane-share[data-tip='true']` 是否存在 |
| 过滤 | 若用户指定了起飞时间窗，在内存中过滤 |
| 去重 | 用 (航班号、时间、机场、航司等) 组合键去重 |
| 日志 | `_log` 同时写控制台与文件；`log_exception` 写 traceback |

### 6. 导出：`exporter.py`

- 将 `FlightRecord.to_dict()` 的英文键映射为 **固定顺序的中文列名**（如「出发城市」「航班号」「是否共享航班」），写入 `output/` 下 xlsx。

---

## 数据流（简要）

```
CLI 参数
  → SearchRequest
  → ConvenienceLogicStore.load_logic()
  → SearchPairManager.build_pairs() → [SearchPair, ...]
  → 对每个 SearchPair：
        CtripFlightScraper.scrape_one_pair(request, pair)
          → List[FlightRecord]
  → ExcelExporter.export() → output/*.xlsx
```

---

## 依赖与运行环境

- **Python 依赖**：见 `requirements.txt`（Selenium、pandas、openpyxl、python-dateutil 等）。
- **环境**：建议在 **virtualenv** 中安装依赖；本机需 **Chrome** 及与 Selenium 匹配的驱动（常见为 Selenium 自动管理）。

---

## 扩展与维护建议

- **页面改版**：优先改 `ctrip_scraper.py` 中的选择器与交互顺序；对照 `prompt/key_html_item.md` 更新片段。
- **新增扩散规则**：改 `data/convenience_logic.json` 或通过 CLI 增删；或调整 `config.DEFAULT_CONVENIENCE_LOGIC` 作为首次默认。
- **新增导出列**：先改 `FlightRecord` 与 `exporter._EXCEL_COLUMNS`，再在爬虫中赋值。

---

## 已知限制（非架构缺陷，属产品/环境层面）

- 携程前端可能随时变更，选择器需不定期维护。
- 反爬与限流可能导致偶发超时或需人工验证；日志文件用于定位步骤。
