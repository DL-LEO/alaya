---
name: Alaya
description: Single-file bundle of Alaya and its five subskills.
---

# Alaya（识海）

Alaya 是技能程序，不是用户数据仓库。技能可以更新；用户的角色、记忆、知识卡片和原文始终保存在独立知识库中，升级技能时不得覆盖。

新库使用 `alaya-roles-config/`（识海角色与配置）、`wiki-knowledge/`（知识卡片）、`raw-materials/`（原始资料）及 `personal-memory/`（个人记忆）。完整旧库沿用原有三目录，禁止新旧混用。检测到混用时先停写，禁止自动合并。

## 首次启用

1. 先询问知识库放在哪个本地硬盘，Windows 推荐 `D:`，但尊重用户选择。
2. 再询问具体目录；推荐 `D:\alaya-kb`。
3. 说明将创建四个平级目录：
   - `alaya-roles-config/`：识海角色与配置，包含角色自身记忆。
   - `wiki-knowledge/`：用户知识卡片与索引。
   - `raw-materials/`：论文原文等知识来源。
   - `personal-memory/`：独立个人记忆。默认不上传，首次使用前检查数据仓库忽略规则。
4. 执行 `python scripts/setup_wizard.py --kb-root <目录>`。自动化环境可加 `--non-interactive`。
5. 安装内置角色前先征得同意；示例资料默认不安装。已有配置不得静默覆盖，迁移必须先预览、再确认应用。
6. 询问是否启用“每次角色回答后保存本地简短语义记忆”；用户可关闭，也可随时说“这次不记”。关闭后仍保留必要的机械状态维护。
7. 初始化后可礼貌询问是否现在建立共享偏好档案；提供“现在、以后、不要再问”三种选择。不得根据语气猜测年龄、性别、教育等身份特征。

知识库根目录以 `--kb-root` 为最高优先级；否则读取用户主目录中的 `.alaya_path`。不能把技能安装目录当作知识库。

## 何时介入

采用 `contextual（上下文触发）`：

- 用户明确说“用 Alaya”“切换角色”“群组讨论”“查知识库”“导入/收录资料”“记住/忘掉”“检查/维护知识库”时介入。
- 用户问题明显依赖其本地知识库，先做轻量检索；没有证据时如实说明。
- 普通闲聊、通用知识问答和纯代码任务，不因为技能已安装就自动接管。

## 路由

| 意图 | 子技能 | 固定动作 |
|---|---|---|
| 选择、创建、复制、移除角色或群组讨论 | `alaya-persona` | 读取角色配置；回答后提交一次互动记录 |
| 检索用户知识 | `alaya-retrieval` | 先索引后卡片；引用来源，不伪造知识图谱能力 |
| 导入、收录、整理资料 | `alaya-import` | 先澄清模式；每次询问是否复制原文到 `raw-materials/` |
| 保存、查看或忘记识海角色记忆 | `alaya-memory` | 当前状态和变化历史分开；隐私字段显式确认 |
| 健康检查、索引、链接修复、熏习 | `alaya-maintenance` | 默认只读检查；写入动作显式执行 |

## 统一语言

`alaya-roles-config/config.json` 顶层 `language` 是所有角色的默认语言，`persona.language_mode` 默认为 `global（统一）`。用户说“所有角色都用中文/英文”时，只改这一处，不逐个改角色文件。只有用户明确要求角色各自使用不同语言，才切到 `individual（分别设置）`。

## 每次回答后的稳定提交

角色回答完成后立刻提交一次，而不是猜测会话是否结束。提交失败不能影响已经给出的答案，应明确告知“回答完成，但记忆未写入”。

单角色负载至少包含唯一 `turn_id` 和 `persona`；群组汇总负载至少包含唯一 `group_id` 和 `participants`。优先把 JSON 写入临时负载文件或标准输入，再执行：

```bash
python scripts/perfume.py --level answer --kb-root <目录> --payload-file <payload.json>
python scripts/perfume.py --level group --kb-root <目录> --payload-file <payload.json>
```

同一 `turn_id/group_id` 重试必须幂等，不得重复增强知识卡、重复增长亲和度或重复写记忆。`history`、`shared_state`、`shared_event` 只传本轮已得到用户许可且值得长期保留的内容；不要把整段对话倾倒进记忆。

## 3.4.0 检索与维护

知识熏习、时间衰减和休眠分别由 boost（增强）、decay（衰减）、sleep（休眠）控制，新库和缺少开关的旧库都默认关闭。旧卡全部激活，禁止按历史强度、闲置天数或引用次数降权或排除。检索以问题匹配和来源质量为先。角色互动记录与知识卡分开处理。
- 查询状态或全库核验用 `python scripts/knowledge.py --kb-root <目录>`。用户要启用或关闭某一项时追加 `--set sleep on` 等选项。只在用户明确要求时使用 `--activate-all` 关闭三项并清除累计休眠提醒，保留强度历史。
- 仅启用衰减后，提交或导入时运行每日到期检查。重新开启从当天起算。个人记忆不进入强度计算。
- 支持多级类别，用完整的相对路径。禁止扫描原文目录、目录联接或私密层。仅当任务涉及本人偏好或决策时，调用同级的 `$personal_memory`（个人记忆）技能，以公开台账的实时查询为准。联合检索示例为 `python scripts/knowledge.py --kb-root <库目录> --query <关键词> --personal-scope <项目范围>`。只查全局用 global（全局）。普通知识查询不访问个人记忆。联合结果单独列出，不计入知识卡数量。不要将个人记忆复制进知识索引、角色档案或原文目录。

## 导入触发表

以下区块由 `build_skill_full.py` 做一致性校验，主技能与导入子技能必须完全相同。

<!-- ALAYA_IMPORT_TRIGGERS -->
- “把这些资料导进知识库” -> 批量导入：保留源文件边界，适合多个文件
- “把这篇文章收录一下” -> 单篇收录：生成一张完整知识卡
- “帮我整理成知识卡” -> 语义整理：由当前智能体理解内容后生成卡片
<!-- ALAYA_IMPORT_TRIGGERS -->

若意图含糊，只问一句：“你想按原文件批量导入、把单篇文章完整收录，还是让我理解后整理成知识卡？”无论哪一种，每次任务都必须另问：“这次是否把原文复制到 `raw-materials/`？”不得沿用上次答案。

## 能力边界

- Alaya 提供三层检索网络：`wiki-knowledge/index.md` 总索引、类别索引、知识卡交叉链接；不要宣称拥有完整知识图谱推理引擎。
- 脚本导入适合可机械提取的 Markdown、文本、代码和结构清楚的资料；语义整理依赖当前宿主智能体。PDF 只有安装可选 `PyMuPDF（PDF解析库）` 后才能脚本提取，否则让用户选择安装依赖、由宿主读取或稍后处理。
- 任何写入前先验证完整负载和目标路径；写入采用临时文件替换。路径不得逃出知识库。
- `SKILL_FULL.md` 只是可选的单文件兼容包；正常安装以本文件、子技能和脚本组成的多文件包为准。

## 快速自检

```bash
python scripts/verify_installation.py
python scripts/health_check.py --kb-root <目录>
python scripts/fix_links.py --kb-root <目录>
```

`health_check.py` 和不带 `--apply` 的 `fix_links.py` 均为只读。只有唯一、可确定的大小写路径错误才允许 `fix_links.py --apply` 自动修复；歧义链接只报告。

---

# Bundled subskill: alaya-retrieval

# Alaya 检索

## 能力定义

Alaya 是三层检索网络，不是完整知识图谱引擎：

1. `wiki-knowledge/index.md`：全部有效类别和类别描述。
2. `wiki-knowledge/<多级类别路径>/<多级类别路径>_category.md`：该类别的知识卡清单；旧 `_category.md` 只在安全迁移时读取并备份。
3. 严格知识卡：带合法 YAML（元数据）头的 Markdown，可通过 `related` 等链接形成交叉网络。

回答时应说“根据索引、知识卡和交叉链接检索”，不要声称执行了不存在的图算法或实体关系推理。

## 个人记忆协作

仅当任务涉及本人偏好或决策时，调用同级的 `$personal_memory`（个人记忆）技能，以公开台账的实时查询为准。联合检索示例为 `python scripts/knowledge.py --kb-root <库目录> --query <关键词> --personal-scope <项目范围>`。只查全局用 global（全局）。普通知识查询不访问个人记忆。联合结果单独列出，不计入知识卡数量。不要将个人记忆复制进知识索引、角色档案或原文目录。

## 检索流程

1. 明确问题中的主题、限定条件和时间范围。
2. 读取总索引，选择语义最相关的类别；不能只做文件名匹配。
3. 读取候选类别索引，形成不少于 `min_pool` 的候选池；知识不足时按实际数量处理，不填充假结果。
4. 优先问题相关性和来源质量。默认所有新旧卡同等参与，不用历史强度排序。索引缺漏或查旧卡时用 `python scripts/knowledge.py --kb-root <目录> --query <关键词>` 全库查找，完整类别路径加卡名可精确定位。
5. 默认取 `top_k` 张卡，但复杂问题可读取更多互相补充的卡。
6. 跟随明确的相关链接补充上下文；链接有歧义时列出候选，不能随意选一个。
7. 回答中区分知识库事实、智能体推断和信息缺口，并给出可追溯卡片或原文路径。

## 知识卡识别

只有同时满足以下条件才作为卡片：

- 位于 `wiki-knowledge/<有效类别>/` 下；
- 不是 `index.md`、`_index.md`、任何以 `_category.md` 结尾的类别页、`README.md` 或隐藏文件；
- 文件开头含两条独立的 `---` 分隔线；
- 元数据至少具有可识别标题，字段解析无歧义。

显示标题可以重复；卡片身份以类别相对路径为准。按显示名检索得到多个候选时必须保留多值，不能后读覆盖先读。

## 角色筛选

角色兴趣只是加权项，不是硬过滤：

- 高相关但不在角色兴趣中的卡仍应保留。
- 角色兴趣相符可提高排序，但不能压过问题本身。
- 仅当用户显式开启休眠时，同等相关的卡片才用休眠状态打破平局，任何匹配卡都可检索。

仅启用增强时，卡片强度才在实际引用且成功提交回答后增加。同一 `turn_id` 重试不重复增加。

## 来源与冲突

- `source_file` 指向知识库 `raw-materials/` 内副本；`source_path` 指向未复制的原始位置。不得把二者混用。
- 找不到原文时仍可使用卡片，但要说明来源不可用。
- 多张卡冲突时列出冲突、各自来源和可能原因，不把其中一张静默当作真相。
- 知识库没有足够材料时直接说明，并询问是否导入资料；不要用通用模型知识冒充本地知识库内容。

## 索引异常

若总索引和磁盘类别不一致，或类别索引缺失/陈旧：

1. 本次可直接扫描磁盘完成有限检索，并说明索引异常。
2. 建议运行 `python scripts/build_index.py --full --check-only --kb-root <目录>`。
3. 未经用户授权，不把检索动作扩大为修复动作。

---

# Bundled subskill: alaya-memory

# Alaya 记忆

本技能只管理识海角色记忆和原有共享档案。跨助手的个人记忆交给 `$personal_memory`（个人记忆）管理，禁止双写。

## 记忆分层

```text
alaya-roles-config/memory/
├─ <persona>_memory.json       角色私有记忆：该角色自己的互动事实
├─ ambient.json                机械环境信号：近期标签、情绪和活跃角色
├─ shared/
│  ├─ profile.json             经用户确认的稳定偏好与固定特征
│  ├─ state.json               跨角色当前有效状态，有容量上限
│  ├─ history.json             重要变化历史，有时间和数量上限
│  └─ INDEX.md                 派生的人类可读摘要
├─ bi_state.json               BI 当前观察结论
└─ bi_notes.json               BI 有界变化事件
```

`ambient.json` 是角色共享的轻量环境，不是 BI（观察员角色）的长篇笔记。BI 负责观察交互模式；共享记忆负责给多个角色复用已经确认的信息。

## 固定保存时机

不要等待“会话快结束”这种难以稳定识别的时机：

- 每次角色回答完成后，固定提交一次。
- 每次群组讨论完成汇总后，固定提交一次。
- 用户明确说“记住”“保存这个”“以后都这样”时，把已确认内容加入本轮提交。
- 没有得到许可的敏感信息、不稳定猜测和整段原对话不保存。

持久开关是 `memory.semantic_memory_enabled`。关闭时或本轮负载含 `no_semantic_memory: true` 时，只执行知识引用、亲和度和即时环境等机械维护，不写角色私有语义记忆及共享语义记忆。

提交入口：

```bash
python scripts/perfume.py --level answer --kb-root <目录> --payload-file <payload.json>
python scripts/perfume.py --level group --kb-root <目录> --payload-file <payload.json>
```

单角色用唯一 `turn_id`，群组用唯一 `group_id`。重试同一标识不得重复写入。`history` 写对应角色私有记忆；`shared_state` 写当前跨角色状态；`shared_event` 写一次真正有意义的变化。先验证整个 JSON，再开始任何写入。

## 当前状态与历史

- 当前状态只保留仍然有效、会影响后续服务的事实，按主题覆盖更新并设置容量上限。
- 变化历史记录“什么从什么变成什么、何时、依据是什么”，达到数量、时长或文件体积上限后裁剪。
- 已失效的当前状态应删除或替换，而不是一直追加。
- `INDEX.md` 是派生摘要，可重建；JSON 才是数据源。

## 用户偏好档案

初始化后可询问一次：“为了以后更贴合你的习惯，是否现在记录称呼、语言、回答风格、兴趣和你愿意明确提供的基本信息？”给出“现在、以后、不要再问”。选择“以后”延迟 30 天，选择“不要再问”不再主动打扰，除非用户重置。

允许自动提取候选的内容仅限低风险偏好，例如用户明确反复表达的语言、长度、格式或兴趣；写入前仍应让用户确认。年龄、性别、教育、职业等身份字段只能来自用户明确陈述，不能推断。健康、宗教、政治、财务、精确地址等敏感项必须用户明确要求且单独确认。密钥、令牌、银行卡号等秘密永不保存。

```bash
python scripts/memory_manager.py --kb-root <目录> show
python scripts/memory_manager.py --kb-root <目录> set --payload-file <profile.json>
python scripts/memory_manager.py --kb-root <目录> forget <字段>
python scripts/memory_manager.py --kb-root <目录> invitation later
```

新值与已确认值冲突时先询问，只有用户确认替换后才在负载中使用 `replace_confirmed: true`。忘记字段时同时移除该字段的变化历史。

## BI 观察

BI 观察至少覆盖六方面：需求与目标、决策习惯、表达偏好、知识兴趣、角色协作模式、风险与未解决问题。

```bash
python scripts/bi_observer.py --kb-root <目录>
python scripts/bi_observer.py --kb-root <目录> --write
```

默认只读预览；`--write` 才更新。当前状态采用稳定标识和覆盖更新，不重复累计同一句；历史只在状态真正变化时追加，并按每域、总数、时间和文件大小裁剪。旧版列表需要迁移时显式使用 `--migrate`，先备份再转换。

---

# Bundled subskill: alaya-persona

# Alaya 角色

## 角色数据位置

角色配置保存在知识库的 `alaya-roles-config/manas/`，角色档案和私有历史保存在 `alaya-roles-config/memory/`。技能内置角色只是安装时可选的种子；一旦复制进用户知识库，后续以用户版本为准，技能升级不能覆盖。

列出角色：

```bash
python scripts/persona_manager.py --kb-root <目录> list
```

角色名会转换为安全键，只允许落在 `manas/` 内；任何路径穿越形式必须拒绝。

## 统一语言

默认采用 `persona.language_mode=global（统一）`，所有角色读取 `alaya-roles-config/config.json` 顶层 `language`。用户要求所有角色切换语言时只改全局字段，不改每个角色。只有明确要求角色分别使用不同语言时，才改为 `individual（分别设置）` 并读取角色自己的语言。

## 使用角色

1. 读取角色 JSON 和角色档案。
2. 按角色的思维方式和表达风格回答，但不得突破安全、事实和用户指令边界。
3. 只检索与问题和角色兴趣相关的知识卡。
4. 回答完成后，用唯一 `turn_id` 调用 `perfume.py --level answer` 固定提交一次。
5. 提交失败不撤回答；清楚告知记忆写入失败。

不要把“角色化”变成夸张表演。角色应影响视角、提问方式和解释重点，而不是伪造身份或事实。

## 群组讨论

群组讨论按四步进行：

1. 确认参与角色和问题。
2. 每个角色独立给出短观点，避免后一个只附和前一个。
3. 指出一致、分歧和各自依据。
4. 给出主持人汇总；汇总完成后用唯一 `group_id` 调用 `perfume.py --level group`。

群组提交中每个 `participant` 可有自己的 `history`；共享结论放 `shared_state`，真正的决策变化放 `shared_event`。同一 `group_id` 重试不得重复增加亲和度或历史。

## 复制与移除

```bash
python scripts/persona_manager.py --kb-root <目录> clone <原角色> <新角色>
python scripts/persona_manager.py --kb-root <目录> delete <角色> --yes
python scripts/persona_manager.py --kb-root <目录> restore <回收项>
```

- 复制前校验源存在、目标不存在；角色配置、档案和私有历史作为一个提交处理。
- 移除默认角色时必须先给 `--new-default <替代角色>`。
- 删除是可恢复移动：角色配置、档案和私有历史进入知识库内回收区；共享记忆只报告引用，不擅自删除跨角色数据。
- 永久清理必须显式执行 `purge`，并用 `--confirm <角色键>` 二次确认。不能把临时文件、锁或整个知识库目录作为删除目标。

## 亲和度

亲和度只反映角色在真实互动中的共同出现，回答或群组提交时由唯一事件标识幂等更新；启用衰减后，每日熏习按实际经过天数衰减。同一事件重放、失败重试和同日重复维护不得重复计数。

---

# Bundled subskill: alaya-import

# Alaya 导入

## 先识别用户要哪一种

<!-- ALAYA_IMPORT_TRIGGERS -->
- “把这些资料导进知识库” -> 批量导入：保留源文件边界，适合多个文件
- “把这篇文章收录一下” -> 单篇收录：生成一张完整知识卡
- “帮我整理成知识卡” -> 语义整理：由当前智能体理解内容后生成卡片
<!-- ALAYA_IMPORT_TRIGGERS -->

用户说得不清楚时，只问一句：“你想按原文件批量导入、把单篇文章完整收录，还是让我理解后整理成知识卡？”

接着每次都问：“这次是否把原文复制到 `raw-materials/`？”这是任务级选择，不能读配置替用户决定，也不能默认沿用上次答案。

若类别不明确，再用一句短问题确认类别。不得根据文件名静默猜一个新类别并发布。

## 三种方式

### 1. 批量导入

适合多个本地文件。先做零写入预览：

```bash
python scripts/batch_import.py <文件或目录> --category <类别> --copy-raw yes --dry-run --kb-root <目录>
```

用户确认后去掉 `--dry-run`。可加 `--parallel`，但并行只用于读取和提取；最终写卡片、原文和索引必须串行提交。

### 2. 单篇收录

先读取信息，确认标题、类别和原文策略：

```bash
python scripts/import_paper.py <文件> --mode info --kb-root <目录>
python scripts/import_paper.py <文件> --mode full --category <类别> --copy-raw no --kb-root <目录>
```

URL（网址）由宿主智能体先获取内容，再转为本地资料或语义知识卡；脚本不伪装联网下载能力。

### 3. 语义整理

当前智能体先理解内容，形成符合知识卡格式的 Markdown，再执行：

```bash
python scripts/post_process.py <知识卡.md> --category <类别> --copy-raw no --kb-root <目录> --dry-run
```

确认后去掉 `--dry-run`。脚本负责元数据、去重、路径安全和索引；内容理解由宿主智能体负责。

## 文件支持

- 核心支持：`.md`、`.txt`、`.rst`、`.py`、`.js`、`.ts`、`.json`、`.yaml`、`.yml` 等文本文件。
- PDF（便携文档格式）需要可选 `PyMuPDF（PDF解析库）`。缺少依赖时停止该文件，不得生成空卡或假装成功；向用户提供安装依赖、由宿主读取或稍后处理三个选择。
- 二进制或不支持格式列为阻塞项，其他可处理文件也不得在预览阶段写入。

## 去重和原文

- 卡片身份是“类别路径 + 文件名”，不能只按显示标题判断。
- 内容哈希相同视为重复，不再新增副本；同名但内容不同生成稳定后缀，不能覆盖旧卡。
- `--copy-raw yes` 时，卡片写 `source_file`，并复制到 `raw-materials/`；目标同名冲突时按哈希判断重复或生成后缀。
- `--copy-raw no` 时，卡片写原始 `source_path`，不得制造不存在的 `raw` 链接。
- 原文复制后校验哈希；卡片和索引只在完整计划验证通过后提交。

## 导入完成后的固定反馈

1. 报告新增、重复、冲突改名、失败和索引状态。
2. 类别索引与总索引同步发布；总索引必须包含磁盘上全部有效类别，而不是只剩本次类别。
3. 每次提醒用户二选一：“现在让智能体更新类别描述，还是等待累计到阈值后再更新？”
4. 自动提醒阈值为类别内容发生变化后最多 3 天；达到自适应数量阈值也可提前提醒。普通类别不限制一次最多处理三个。
5. 只在开启时间衰减后运行到期检查：`python scripts/perfume.py --level 3 --kb-root <目录>`。

## 质量检查

```bash
python scripts/import_quality_review.py --category <类别> --kb-root <目录>
```

只统计严格知识卡，不把 `_category.md`、`README.md` 或总索引算入分母。空类别报告“无知识卡”，不得除零或虚构通过率。此命令默认只读；只有显式给 `--report-file` 才写报告。

---

# Bundled subskill: alaya-maintenance

# Alaya 维护

## 默认原则

- 先检查、后写入。健康检查和链接检查默认只读。
- 类别以 `wiki-knowledge/` 下当前有效目录为准，数量可以动态增加；发布后校验“总索引类别集合 = 磁盘有效类别集合”。`16` 只是旧知识库兼容基线，不是硬编码上限。
- 类别减少可能是误删或扫描错误，默认阻止发布；用户确认确实删除后才加 `--confirm-removals`。
- `_generated` 标记只控制自动生成区域，用户手写说明不得被覆盖。

## 健康检查

```bash
python scripts/health_check.py --kb-root <目录>
python scripts/health_check.py --kb-root <目录> --json
```

检查配置兼容、角色、记忆、严格知识卡、动态类别集合、当前发布标记、原文引用和链接。旧字段别名只报告兼容状态，不自动改用户配置。

## 索引

```bash
python scripts/build_index.py --full --check-only --kb-root <目录>
python scripts/build_index.py --full --kb-root <目录>
python scripts/build_index.py --category <类别> --kb-root <目录>
```

单类别模式只重扫该类别，但重新发布的总索引仍必须是完整集合。同一天多次更新不能仅靠日期判断是否已发布，应比较当前内容清单与发布清单。

类别描述分两条线：

- 当前清单：每次索引立刻更新，机械生成，不调用大模型。
- 描述基线：智能体真正重写类别描述后，用 `--mark-description-updated <类别>` 标记。

内容变化后，在每次导入反馈中让用户选择立即更新描述或继续累计；最迟 3 天提醒。数量阈值按类别规模自适应，避免小类别太迟、大类别太频繁。

## 链接

```bash
python scripts/fix_links.py --kb-root <目录>
python scripts/fix_links.py --kb-root <目录> --apply
```

扫描所有 Markdown。识别相对路径、根路径、锚点和别名。默认只报告；`--apply` 只修复唯一可确定的大小写错误。同名目标产生歧义时不自动选择。

## 熏习

三项默认关闭。运行 `python scripts/knowledge.py --kb-root <目录>` 查看开关、总数、实际激活数与历史低强度数。用 `--set boost on` 开启增强，`--set decay on` 开启衰减，`--set sleep on` 开启休眠。关闭时将 on 改为 off。全量激活用 `--activate-all`，不会重写卡片。以下两个命令仅在启用衰减时结算。

```bash
python scripts/perfume.py --level 3 --kb-root <目录>
python scripts/perfume.py --level 2 --kb-root <目录>
```

`level 3（到期检查）` 可稳定搭便车在每次回答提交、导入完成和群组汇总之后；同一维护周期自动去重。`level 2（立即维护）` 用于用户明确要求。

启用衰减后，默认参数让普通知识卡从强度 `0.5` 约 90 天衰减到休眠阈值 `0.1`。算法只保留一个主周期参数，衰减率和半衰期由它推导。卡片只有显式设置非旧默认值的专用半衰期时才覆盖全局策略。首次升级只写当天基线，不补扣历史。

## 安装与单文件包

```bash
python scripts/verify_installation.py
python scripts/build_skill_full.py --check-only
python scripts/build_skill_full.py
```

正常安装验证多文件核心。`SKILL_FULL.md` 是可选兼容产物，仅 `verify_installation.py --single-file` 要求它存在。构建器只读取显式标记区块，不用宽泛正则猜内容。

## 返回码

- `0`：检查通过或动作完成。
- `1`：发现需要人工处理的健康/质量问题。
- `2`：参数、配置、路径或执行错误。

不要把大量警告等同于损坏。检查项应给出精确文件和原因；同一根因尽量合并报告。
