# 研究数据准入

[English page](research-data-admission.md)

历史股票池或稀疏原始资产进入研究前，应先获取明确范围的 owner 凭证。结构校验和已存分区首尾范围仍是独立检查，两者都不能证明历史时点可用性。

## 历史股票池

```bash
marketdata tushare assess-universe-admission \
  --by-date-file /data/universe.csv --instruments-file /data/instruments.parquet \
  --start-date 20240101 --end-date 20241231 \
  --out /data/assessment/universe.json --details-out /data/assessment/universe-rows.csv
```

命令只读本地输入，流式扫描完整 CSV，默认最多五百万行，并统计请求范围内的记录（含起止日）。它校验实际日期和证券代码，复用 owner 已有的历史代码有效期，绑定输入原始字节和映射身份。有效期内的已知旧码保留。过期旧码和退市后记录记为冲突。未知证券、缺少上市日期和上市前记录保持未决。北交所代码映射不能证明经济证券上市日期或市场成员资格。

JSON schema 为 `marketdata.universe-admission.v1`：

- `scope.start_date/end_date` 输出 ISO `YYYY-MM-DD`，输入也接受 `YYYYMMDD`。
- `bindings` 包含 `universe_sha256`、`instruments_sha256`、`mapping_sha256`、`owner_revision` 和 `source_dirty`。
- `admission_status` 为 `verified`、`conflict` 或 `unresolved`，仅描述本次区间检查。
- `historical_pit_status=unknown`，`formal_eligible=false`：当前证券主表不能认证历史 PIT。
- `counts`、`by_date` 和有界 `examples` 保存分类，`reasons` 说明负面资格。可选 CSV 明细包含范围内每行。

现有 `validate-a-share-universe` API 和 CLI 保留结构校验行为。构建候选时显式传入 `build-a-share-universe --instruments-file ...`，会在流动性排名前剔除明确的快照冲突。未决记录仍保留，构建结果的 `snapshot_admission` 保存其数量和 `formal_eligible=false`。这不会发布已认证的历史股票池，也不会把当日没有成交当成退市。不传此选项则保留原构建行为。

## 按交易日分区的稀疏资产

```bash
marketdata contract assess-research-admission \
  --current-contract /data/metadata/current_assets/a_share_current.json \
  --asset moneyflow --calendar-file /data/core_calendar.parquet \
  --start-date 20240101 --end-date 20241231 \
  --out /data/assessment/moneyflow.json
```

显式提供 owner 核心日历，CSV 或 Parquet 必须包含 `cal_date` 和 `is_open`（`0` 或 `1`）。可选 `exchange` 列只选择 `SSE`。日历须覆盖范围内每个自然日，包括休市日。重复、无效、缺失日期及没有开市日的范围会被拒绝。日历输入上限为 16 MiB、100,000 行。读取前先检查 Parquet schema 和行数，仅加载日历及生命周期必需列，不读取无关列。评估核对交易日分区布局、非空 Parquet 内容及范围内每个 `trade_date` 值。可用 `--max-files/--max-rows` 声明更大预算。CLI 默认两万个文件和五百万行范围内数据。日历和证券表还有固定安全上限，整个过程不请求供应商。

Schema 为 `marketdata.asset-research-admission.v1`。`bindings` 包含捕获的 current contract、原始 manifest、物理清单、日历的 SHA-256 及 owner 源码身份。`extent_status`（`verified/unknown/invalid`）单独报告已有首尾范围证据。`stored_coverage_status` 及同义字段 `coverage_status`（`passed/unknown/failed`）描述应有交易日覆盖。计数和有界示例报告缺失、无效及已接受空响应日期。

缺少应有日期时保持 `unknown`，分区内容无效则为 `failed`。这些资产尚无受支持且绑定哈希的 owner 空响应契约，因此 `accepted_empty_dates` 始终为零。Manifest 中的 `empty_dates`、任意日期列表和增量请求日期都不能证明该日应为空。评估不改写原始请求溯源或 current 描述符。

仅在 `eligibility_scope=partition_date_coverage` 明示的日期覆盖维度上，应有日期齐全、已存范围验证通过且 owner 不可变版本已知时，`formal_eligible` 才可能为 `true`。它不认证逐证券行完整性、历史 PIT 或任意下游 DataFrame。`historical_pit_status` 仍为 `unknown`。消费者须匹配范围和当前输入绑定，并另外检查所需的其他维度。

## 身份、输出和退出状态

两条命令均打印 JSON，仅 `formal_eligible=true` 时返回零。未决或冲突返回一。无效输入以非零状态失败，不能签发正面凭证。`--out/--details-out` 仅创建新文件，拒绝覆盖包括来源在内的任何现有文件，必要时创建父目录。`--max-examples` 可取 0–100，默认 10。

评估后重查输入和发布元数据，观察到变化即中止。物理清单以路径、大小、修改时间计算哈希并扫描两次。该检查未对文件内容逐一计算加密哈希，也没有文件系统事务保护，仍可能遗漏 ABA 变化。源码检出有未提交内容时，输出 `owner_revision=null, source_dirty=true`，下游正式消费者应拒绝。已安装 VCS 元数据或版本化 release 安装可提供不可变版本。凭证只描述已评估的输入，不能锁住后续读取。消费者使用前须再次核验。
