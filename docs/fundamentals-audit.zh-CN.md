# 基本面只读审计接口

[English](fundamentals-audit.md)

使用 `quant_market_data_platform.fundamentals_audit` 检查保留资产，避免下游依赖
provider 拆分模块。安装锁定的 `research-features` extra 以使用 pandas 和 Parquet
读取器。接口不需要凭证，不请求供应商，不发布资产，也不修改 current 指针。

| 公开函数 | 契约 |
| --- | --- |
| `read_verified_raw_bundle(asset_dir)` | 通过既有不可变 raw-v2 完整性、封印、内容与采集时间检查后，返回 `(metadata, completeness, observation, frames)`。 |
| `select_fundamental_revisions(dataset, frame)` | 返回 `(selected_frame, superseded_update_count, superseded_announcement_count)`。沿用所有者的身份键、修订优先级和冲突检查，折叠相同重复行，保留最新版本中的缺失值，不修改输入。 |
| `read_statement_observation(entry, manifest, available_delay_days=1)` | 验证哈希、行数和带时区的采集时间。可见日期为披露日期与上海观测日期的较晚者，加至少一个自然日。 |
| `normalize_symbol(value)` | 使用所有者的 TuShare 证券代码规范。 |
| `asset_integrity_checks(asset_dir, integrity)` | 返回内容完整性检查，包括聚合哈希和回执路径安全性。 |
| `manifest_seal_checks(asset_dir)` | 返回清单与封印的逐项检查。 |
| `resolve_manifest_control_path(root, value)` | 解析可选相对路径或保留的绝对控制路径，空值返回 `None`。调用方须另行执行沙箱和目录边界检查。 |

修订选择要求调用方提供规范化的 `symbol` 列及数据集主身份列。财报要求
`end_date`、`report_type`，指标要求 `end_date`、`ann_date`。可选去重维度如财报的
`f_ann_date` 保留缺失值以供下游诊断。缺失的可选列不会被虚构或填充。必需身份列
缺失、空值或空白时，在排序前拒绝。延迟必须是正整数自然日，不接受布尔值和小数。
可选公司类型和采集时间列继续保留所有者
定义的身份含义。接口不进行策略筛选、补空、比率年化或单位认定，也不证明历史修订完整。
这些研究判断与证据仍由下游负责。

公开导出 `FieldValidationError` 和 `PitProvenanceError`，调用方无需导入内部模块即可
处理所有者验证失败。其他输入损坏或缺失错误直接向上传递。应检查所有检查项，不能把
存在回执视为通过。

单分片观测读取只验证该分片，不验证整个原始包。原始包准入先调用
`read_verified_raw_bundle`。长时间审计结束时，调用方仍须检查输入身份是否发生变化。

合成契约测试：`pytest tests/test_fundamentals_audit.py tests/test_statement_versions.py
 tests/test_tushare_a_share_fundamentals.py`。这些夹具不证明供应商覆盖或生产就绪。
