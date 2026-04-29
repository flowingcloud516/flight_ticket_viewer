# airline_tickets_scraper

基于 Selenium 的携程机票信息抓取工具（模块化版本）。

## 功能覆盖

- 输入参数：起始地、目的地、日期、时间范围（可选）
- 单次抓取模块：负责 `城市A -> 城市B -> 日期` 的抓取
- Manager：负责根据便捷逻辑扩展查询对并批量抓取
- 便捷逻辑默认内置：
  - 上海 -> 无锡/常州/嘉兴
  - 成都 -> 重庆
- 便捷逻辑支持用户配置文件管理
- 结果导出 Excel，字段包含：
  - 起飞时间、降落时间
  - 起飞机场、降落机场
  - 最低票价
  - 航司
  - 机型
  - 是否共享航班

## 快速开始（virtualenv）

```powershell
cd e:\my_proj\airline_tickets_scraper
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

运行：

```powershell
python -m src.main --origin 上海 --destination 成都 --date 2026-05-01 --start-time 06:00 --end-time 23:00
```

## 目录结构

```text
src/
  main.py
  models.py
  config.py
  logic_store.py
  pair_manager.py
  ctrip_scraper.py
  exporter.py
```

## 说明

- 携程页面可能会动态更新，CSS 选择器在未来可能需要微调。
- 建议本地安装 Chrome 并保持浏览器版本与驱动兼容（Selenium 4.6+ 可自动管理驱动）。
