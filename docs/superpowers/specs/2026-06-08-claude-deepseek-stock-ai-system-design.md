# Claude Code 与 DeepSeek V4 Pro 主导的辅助选股系统设计

## 目标

新建一个本地可运行的辅助选股系统，由 Codex 调度本机 `claude-deepseek`，让 Claude Code + DeepSeek V4 Pro 主导每日候选筛选、持仓复核和报告生成；Codex 负责检查 Claude 输出是否满足数据、风控和报告一致性要求，必要时拦截或降级结论。

系统面向 1 万元本金的短中期辅助决策，不自动下单，不承诺收益，不替代用户最终判断。

## 已确认选择

- 系统形态：新建干净系统，复用旧 A 股系统的经验和本机 `claude-deepseek` 调用方式。
- 分析路线：Claude Code + DeepSeek V4 Pro 主导分析，Codex 不只调度，还负责质检和验收。
- 市场范围：A 股、A 股 ETF、港股 ETF。
- 当前持仓状态：无持仓。
- 运行方式：支持手动命令和定时任务。
- 报告格式：Markdown + Excel。
- 买卖提示：输出 `买入`、`卖出`、`持有`、`空仓等待` 等辅助决策标签。
- 持仓维护：用 `holdings.csv`。
- 数据源策略：Tushare 优先，本地 A 股 skill、腾讯、东财备用。

## 非目标

- 不做自动交易、自动下单或券商账户接入。
- 不保证收益率，不输出确定性盈利承诺。
- 第一版不覆盖美股。
- 第一版不做完整量化回测平台。
- 港股 ETF 第一版以基础行情和候选观察为主，接口不足时不强行生成买入标签。
- 不把任何密钥写进代码、配置、Prompt、报告或日志；Tushare 只通过 `TUSHARE_TOKEN` 环境变量读取。

## 整体架构

控制链路：

`用户 -> Codex -> 本机 claude-deepseek -> Claude Code + DeepSeek V4 Pro -> 数据与草稿报告 -> Codex 质检 -> Markdown/Excel 正式报告`

系统分为四层：

1. 数据层
   - Tushare 作为主源，用于 A 股、A 股 ETF 的主要行情和基础数据。
   - 本地 `a-stock-data` skill、腾讯、东财作为备用源。
   - 港股 ETF 先做基础行情和候选观察；当数据字段不足时，报告必须说明缺口。

2. Claude/DeepSeek 分析层
   - Codex 调用 `claude-deepseek`。
   - Claude Code 负责执行本地脚本、读取持仓、组织数据和产出结构化结果。
   - DeepSeek V4 Pro 负责候选解释、风险归因、反方审查和报告草稿。

3. Codex 质检层
   - Codex 检查 Claude 生成的结果是否违反系统规则。
   - 质检失败时，Codex 要求重跑、标记“需复核”，或强制把结论降级为 `空仓等待`。

4. 报告层
   - Markdown 用于日常阅读。
   - Excel 用于保留候选池、持仓复核、风控检查、模型原始结论和 Codex 质检结果。

## 每日运行流程

1. 用户手动运行命令，或由定时任务在 A 股收盘后运行。
2. 系统读取 `holdings.csv`。
3. 系统读取配置，包括本金 10000、市场范围、仓位限制、数据源策略和报告路径。
4. Codex 调用 `claude-deepseek`，要求 Claude Code + DeepSeek 生成：
   - 候选池
   - 持仓复核
   - 买卖标签
   - 风险理由
   - Markdown 草稿
   - Excel 草稿数据
5. Codex 对草稿进行质检。
6. 质检通过时写出正式报告。
7. 质检不通过时写出“需复核报告”，并列出失败原因。

当前无持仓时，系统仍读取 `holdings.csv`，但只生成候选筛选和空仓策略；不得输出 `持有` 或 `卖出` 标签。

## 买卖标签规则

标签是辅助决策标签，不是交易指令。

### 买入

只允许在以下条件全部满足时出现：

- 行情数据新鲜。
- 标的在确认的市场范围内。
- 推荐金额不超过系统配置的本金和仓位上限。
- A 股和 A 股 ETF 满足 100 股交易单位约束。
- 候选有明确的趋势、资金、题材、估值或 ETF 逻辑。
- 报告包含买入区间、最大金额、最大股数、止损线、失效条件。

### 持有

只允许对 `holdings.csv` 中已有持仓出现，必须包含：

- 继续持有理由。
- 当前价格与成本价关系。
- 止损或减仓触发条件。
- 下一次复核条件。

### 卖出

只允许对 `holdings.csv` 中已有持仓出现，必须包含至少一个触发原因：

- 跌破止损线。
- 趋势破坏。
- 题材或资金逻辑失效。
- 数据风险或公告风险上升。
- 仓位或组合风险超过上限。

### 空仓等待

以下情况必须输出或降级为 `空仓等待`：

- 无合格机会。
- 行情日期过期。
- 关键数据源失败。
- 港股 ETF 数据字段不足以支持买入判断。
- 市场风险过高。
- Claude/DeepSeek 输出缺少必要风控字段。

## Codex 质检规则

Codex 必须检查以下内容：

- `claude-deepseek` 是否存在于 PATH。
- 报告是否包含数据日期和数据来源。
- 数据日期是否等于系统确认的最新交易日。
- 数据过期时是否仍给出 `买入` 标签。
- 当前无持仓时是否出现 `持有` 或 `卖出` 标签。
- 每个 `买入` 标签是否有买入区间、金额上限、股数和止损线。
- 推荐金额是否超过 10000 元本金或单票仓位限制。
- A 股和 A 股 ETF 是否满足 100 股整数约束。
- Markdown 的核心结论是否与 Excel 一致。
- 是否出现收益承诺、确定性预测或忽略风险的表述。
- 是否把接口失败误判为标的本身风险。

质检结论分为：

- `pass`：正式报告可用。
- `needs_review`：报告生成，但必须人工复核。
- `blocked`：关键信息缺失，不输出交易标签，只输出失败原因。

## 文件结构

第一版系统放在当前工作区下：

```text
stock_ai_system/
  config.yaml
  data/
    holdings.csv
  prompts/
    claude_deepseek_daily.md
  reports/
    YYYY-MM-DD/
      summary.md
      report.xlsx
  scripts/
    run_daily.sh
  tests/
```

### `config.yaml`

保存非敏感配置：

- 本金：10000。
- 市场范围：A 股、A 股 ETF、港股 ETF。
- 最大持仓数。
- 单票仓位上限。
- ETF 仓位上限。
- 默认止损范围。
- 数据源优先级。
- 报告输出目录。

### `holdings.csv`

初始为空，但保留表头：

- `symbol`
- `name`
- `market`
- `quantity`
- `cost_price`
- `buy_date`
- `notes`

### `claude_deepseek_daily.md`

标准任务书，要求 Claude Code + DeepSeek 输出结构化结果，并显式列出：

- 数据源
- 数据日期
- 候选池
- 持仓复核
- 买卖标签
- 风险理由
- 反方观点
- Markdown 报告草稿
- Excel 表格字段

### 报告目录

每天生成：

- `summary.md`：中文日报。
- `report.xlsx`：至少包含 `summary`、`candidates`、`holdings_review`、`quality_checks`、`model_raw` 五个工作表。

## 错误处理

- `claude-deepseek` 不存在：停止运行，提示用户先修复 PATH。
- `TUSHARE_TOKEN` 不存在：允许尝试备用源，但报告必须标记数据源降级。
- 主数据源失败：换备用源，并记录失败原因。
- 所有数据源失败：输出 `blocked` 报告，不给买入标签。
- 行情过期：候选可保留为观察，但结论必须是 `空仓等待` 或 `needs_review`。
- Excel 写入失败：保留 Markdown 和中间 JSON，并提示失败原因。
- Claude 输出格式错误：要求重跑一次；仍失败则输出 `needs_review`。

## 验收标准

实现完成后必须验证：

- 一个命令可以生成当天 `summary.md` 和 `report.xlsx`。
- 无持仓时不会出现 `持有` 或 `卖出`。
- 数据过期时不会出现 `买入`。
- 每个 `买入` 标签都包含买入区间、金额上限、股数、止损线和失效条件。
- 推荐金额不会超过 10000 元本金。
- A 股和 A 股 ETF 推荐股数满足 100 股整数约束。
- Markdown 和 Excel 的核心结论一致。
- `claude-deepseek` 不在 PATH 时有清晰错误。
- 不把 Tushare token 写进任何文件。
- 基础测试覆盖质检规则、无持仓规则、过期数据降级、报告一致性。

## 用户使用方式

第一版目标命令：

```bash
cd stock_ai_system
./scripts/run_daily.sh
```

运行后查看：

```text
stock_ai_system/reports/YYYY-MM-DD/summary.md
stock_ai_system/reports/YYYY-MM-DD/report.xlsx
```

有持仓后，用户只需要维护：

```text
stock_ai_system/data/holdings.csv
```

## 设计原则

- 模型负责分析，规则负责兜底。
- 数据日期优先于任何模型判断。
- 报告必须能解释为什么给出某个标签。
- 数据不足时宁可降级观察，也不强行给买入。
- 本金和仓位限制在质检层硬约束。
- 用户始终保留最终交易决定权。
