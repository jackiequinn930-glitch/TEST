# cninfo 财务指标抓取

该脚本会从巨潮资讯网（cninfo）抓取指定上市公司最新的一季度报告、半年度报告、三季度报告、年度报告，并尝试从报告 PDF 中提取：

- 营业收入
- 营业利润
- 资产总值

> 注：PDF 报告格式不完全一致，正则抽取可能需要进一步调整。

## 使用方法

1. 安装依赖：

```bash
pip install -r requirements.txt
```

2. 运行脚本：

```bash
python scrape_cninfo.py
```

3. 结果输出为 `cninfo_financials.csv`。

## 自定义

- 公司列表：修改 `scrape_cninfo.py` 中的 `COMPANIES`。
- 报告类型：修改 `REPORT_TYPES`。
- 抽取规则：修改 `extract_financials_from_text` 中的标签/正则。
