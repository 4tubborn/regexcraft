已经合并为 **RegexCraft 2.0**，正则匹配与语法高亮现在共用同一套 DFA、状态转移表和扫描引擎。

## 统一 API

```mcfunction
data modify storage rc:io input set value "int x = 42;"
data modify storage rc:io mode set value "highlight"
function rc:api
```

| `mode` | 功能 |
|---|---|
| `highlight` | 语法高亮（默认） |
| `match` | 自动匹配最长词素 |
| `identifier` | 标识符匹配 |
| `number` | 整数匹配 |
| `operator` | 运算符匹配 |
| `string` | 字符串匹配 |
| `line` | 单行注释匹配 |
| `block` | 块注释匹配 |
| `space` | 空格匹配 |
| `breaks` | 换行符、制表符匹配 |

## 架构变化

```mermaid
flowchart TD
    A["rc:api"] --> B["匹配模式"]
    A --> C["高亮模式"]
    B --> D["rc:core/token"]
    C --> D
    D --> E["rc:core/scan"]
    E --> F["rc.dfa 宏查表"]
    F --> E
    D --> G["词素及类型"]
    G --> H["匹配结果"]
    G --> I["颜色映射与文本组件"]
```

| 项目 | v1.1 | v2.0 |
|---|---|---|
| 初始化函数 | 两套 | 一套 |
| DFA 状态表 | 两套 | 一套 |
| 扫描引擎 | 两套 | 一套 |
| 高亮规则 | 手写状态机 | 正则自动编译 |
| 初始化入口 | `rc:hl/init` 等 | `rc:init` |

现在修改 Python 中的 `RULES`，就能同时改变正则匹配和语法高亮规则。

扫描时，当前状态、扫描位置、最长匹配长度和接受状态分别保存在 `#state`、`#pos`、`#best`、`#accept` 的 `rc` 分数中。默认转移通过同一状态宏查询 `rc.dfa` 中的 `#d<状态>`，只有显式转移缺失时才使用默认值；显式的零转移仍表示匹配终止。类型和颜色按接受状态生成二分分发函数，不再通过 `rc:work kind` 等字段中转。括号前瞻和关键字判断仅在标识符分支执行。`rc:work` 保留文本、文本组件和必要的宏参数（`arg.s`、`arg.c`、`arg.end`）；对外的 `rc:io kind`、`rc:io end` 在匹配入口输出，API 格式不变。

保留了旧版调用入口，`minecraft:load` 只需注册 `rc:init`。

已通过 **11000 组 Python 测试**，并在 Minecraft 1.21.11 原版 GameTest 服务端验证了统一 API、匹配失败、中文注释、字符串、颜色输出和原文完整性。二分法平均耗时短，但是对于重复输入性能不如if else嵌套。
