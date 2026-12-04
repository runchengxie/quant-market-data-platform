# 指数序列的离线声明核验

[English](index-series-semantics.en-US.md)

`assess_index_series_semantics` 只核对显式声明和文件身份，不认证方法真实性、历史可得性或总回报算术。第一阶段始终返回 `sc021_eligible=false`，不增加 CLI、供应商调用或发布动作。

调用方式见英文页：显式传入 `current_contract`、`asset_key`、`declaration_file`、`evidence_roots`，可用 `required_kind` 要求某种序列。资产须已发布，为不超过64 MiB的单文件。复用 `PublishedAssetContract` 元数据身份，将实际资产 SHA 绑定到声明。manifest 有 SHA 时也须一致。现有日期覆盖准入不变且不在此调用。覆盖、成分、可得时间、修订状态分别保持 `unknown`，文件存在不使它们通过。

声明版本为 `marketdata.index-series-declaration.v1`，含精确 `asset_sha256` 及非空 `series_id`、`index_code`、`currency`、`unit`、`series_kind`。类型为 `price`、`gross_total_return`、`net_total_return`、`constituent_weights`。完整声明还需 `methodology_version` 和 methodology/calendar 证据。总回报另需 `dividend_basis`、`tax_basis`、`reinvestment`。缺语义项为 `unresolved`，不填默认值。要求类型不符或已知权重冒称总回报为 `conflict`。资产键或manifest dataset为 `index_weight`／`index_weight_daily` 时识别为权重。新dataset的自声明仍未被独立认证。

`evidence` 支持 `methodology`、`calendar`，可选 `membership`、`availability`、`revision`。每项只能含 `path` 和小写 `sha256`。相对路径以声明目录解析，绝对路径也须经真实路径解析后位于显式证据根内。声明自身须在根内且不超过1 MiB，每份证据不超过4 MiB。缺文件、错哈希、路径或符号链接越界均拒绝。未知声明字段（包括自行声称覆盖/PIT通过）拒绝。返回前复核输入哈希及元数据。调用方仍需处理并发文件变动并独立认证真实性。

回执版本为 `marketdata.index-series-semantics.v1`。`semantic_status` 为 `declared`／`unresolved`／`conflict`，其中 `declared` 仍需独立认证。`evidence_status=hash_verified_not_authenticated` 仅表示所引用字节的哈希吻合。绑定包括资产、声明、契约、manifest及owner源码身份。库只返回内存回执，不写文件。回执可能含私有路径，应保留在调用方私有数据目录，不提交公开仓库。供应商/方法许可、真实数据准入及研究基准批准仍需分别满足，权重或价格指数不能替代总回报。
