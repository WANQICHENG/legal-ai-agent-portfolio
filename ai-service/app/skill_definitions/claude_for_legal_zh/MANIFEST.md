# claude-for-legal-ZH Skill Definition Manifest

该目录是上游法律 Skill Markdown 的格式转换结果，不包含或执行上游运行时代码。

共转换 **157** 个 Skill Definition。

## ai-governance-legal（10）

- [`ai-governance-legal.ai-inventory`](ai-governance-legal__ai-inventory.md)：按系统逐一定义AI角色、风险等级和监管义务——判定每个系统是 AI服务提供者还是使用者，分配风险层级，并映射至中国AI法规 的义务要求。适用于建立AI系统清单、进行年度AI审计、或新法 规要求重新分类时。
- [`ai-governance-legal.aia-generation`](ai-governance-legal__aia-generation.md)：为AI系统或模型生成风险定级和合规概要评估——涵盖数据、公平性、 透明度、安全性和监管注册表。在用例分类为"附条件-高"后使用， 产品或工程团队提出"我们需要做AI影响评估"时使用，或定期重新 认证已部署系统时使用。采用快速/全面双轨制。
- [`ai-governance-legal.cold-start-interview`](ai-governance-legal__cold-start-interview.md)：首次运行访谈以建立AI治理实践配置：适用法规、 AI系统清单、红线、审批工作流和输出偏好。 在插件首次安装时自动运行。使用 --redo 可重新运行。
- [`ai-governance-legal.customize`](ai-governance-legal__customize.md)：在不重新运行完整冷启动访谈的情况下定制AI治理实践配置。 调整默认风险阈值、红线清单、审批流程或AI政策立场。 适用于"把我们的AI风险偏好调整为更保守"、 "添加一条新的红线"、"更新算法备案到期提醒"、 或任何细微调整场景。不覆盖已配置的所有内容——仅编辑指定字段。
- [`ai-governance-legal.matter-workspace`](ai-governance-legal__matter-workspace.md)：管理事务工作区——创建、列表、切换、关闭或解除活跃事务。 适用于多客户私人执业场景，将一个客户或委托的上下文与另一个 隔离开。也可以在实质技能需要知道它在哪个事务中工作时使用。
- [`ai-governance-legal.policy-monitor`](ai-governance-legal__policy-monitor.md)：保持AI使用政策与当前实践一致。两种模式：每周扫描已保存的AI 评估和分类结果以发现政策漂移；或对提议的新实践进行直接查询。 适用于用户询问"我们的AI政策是否覆盖了这一点"、"我们想 开始做X——政策需要更新吗"、"运行AI政策监测"、"政策扫描" 或需要发现AI政策与实际操作不符之处时。
- [`ai-governance-legal.policy-starter`](ai-governance-legal__policy-starter.md)：根据监管注册表和公司已有的实践位置，起草AI使用政策。 适用于团队从未有过AI使用政策、需要快速生成初稿供法律审阅、 或现有政策需要根据新法规全面重写时。
- [`ai-governance-legal.reg-gap-analysis`](ai-governance-legal__reg-gap-analysis.md)：将新的或修订的AI法规与当前AI政策和实践进行差异分析—— 输出差距清单和整改计划，含负责人和日期。适用于新法规 出台、用户询问"[某法规]是否影响我们"、" AI法规差距分析"或粘贴法规文本时。
- [`ai-governance-legal.use-case-triage`](ai-governance-legal__use-case-triage.md)：对提议的AI用例进行分类和风险排序：检索现有注册表、检查红线、 对残余风险进行分级。输出为经核准/附条件/不核准，并附书面理由。 适用于收到新的AI用例提案、产品团队询问"这个AI功能可以上线吗"、 或需要运行AI用例审批委员会流程时。
- [`ai-governance-legal.vendor-ai-review`](ai-governance-legal__vendor-ai-review.md)：审查AI供应商条款——重点核查训练数据来源合规性、责任分配、 模型变更通知、合规义务向下传导。适用于审查AI SaaS协议、 AI模型授权、AI API服务条款，或采购团队提出"这个AI供应商 合同有问题吗"时使用。

## commercial-legal（12）

- [`commercial-legal.amendment-history`](commercial-legal__amendment-history.md)：追溯合同从基础协议到所有修订的变更轨迹——可以是所有变更的时间线摘要， 也可以是特定条款的追踪。当用户说"这个合同历次改了什么""显示修订历史" "最新的[条款]在哪里""[条款]如何演变的"或上传多个版本的协议时使用。
- [`commercial-legal.cold-start-interview`](commercial-legal__cold-start-interview.md)：运行冷启动访谈以了解你的商事合同实务并写入团队业务领域配置。在首次使用插件时、 配置文件缺失或仍为模板占位符时、或当用户说"设置插件""配置商事合同" "引导我""我们开始吧"时使用。这是全新安装时应运行的唯一技能。
- [`commercial-legal.customize`](commercial-legal__customize.md)：商事合同业务领域配置的引导式定制——修改一项配置而无需重新运行完整的冷启动访谈。 调整风险姿态、上报联系人、审查指引立场、保密协议分类偏好、行文风格、 审查偏好或事项工作区路径。当用户说"改一下我的[某配置]""更新我的配置" "编辑我的审查指引""调整我的设置"或"定制"时使用。
- [`commercial-legal.escalation-flagger`](commercial-legal__escalation-flagger.md)：根据审查指引中的上报矩阵将合同问题路由至合适的审批人，并起草上报说明。 当用户说"谁需要批准这个""上报这个""这个需要法务负责人签字吗" "路由这个去审批"或当其他技能发现超出审查者权限的问题时使用。
- [`commercial-legal.matter-workspace`](commercial-legal__matter-workspace.md)：管理事项工作区——新建、列出、切换、关闭或脱离（业务领域级）。当多客户执业者 需要创建事项、切换当前事项、列出事项、归档事项或脱离至业务领域级上下文时使用， 或当其他技能需要知道当前在哪个事项中工作时使用。
- [`commercial-legal.nda-review`](commercial-legal__nda-review.md)：参考：对接收方保密协议进行快速三色分类（绿/黄/红），使团队成员仅将律师时间投入 真正需要审查的协议。面向销售和BD人员，在联系法务前自助筛查。当 /commercial-legal:review 检测到保密协议时自动加载。
- [`commercial-legal.renewal-tracker`](commercial-legal__renewal-tracker.md)：展示具有即将到来的取消截止日期的合同，在通知窗口关闭前发出预警， 基于维护的续约登记册运行。当用户询问"什么即将续约""哪些续约即将到期" "我们是否错过了取消窗口""将此添加到续约追踪器"时使用，或按计划运行。 接收来自 saas-msa-review 的交接数据。
- [`commercial-legal.review`](commercial-legal__review.md)：根据审查指引审查供应商协议、保密协议或SaaS订阅。从标题识别协议结构， 路由至正确的审查技能，并将输出整合为单一备忘录。当用户说"审查这个合同" "检查这个主协议""这个保密协议可以吗""看看这个SaaS协议"或附上接收方协议供审查时使用。
- [`commercial-legal.review-proposals`](commercial-legal__review-proposals.md)：审查并批准（或拒绝）来自审查指引监控代理的待处理更新建议，并将批准的变更 应用到业务领域配置中。当审查指引监控代理提出建议时使用，或当用户说 "审查审查指引建议""有哪些待处理的审查指引更新"或想逐一处理偏离驱动的审查指引变更时使用。
- [`commercial-legal.saas-msa-review`](commercial-legal__saas-msa-review.md)：参考：SaaS订阅协议审查，重点关注订阅交易中最关键的条款——自动续约机制、 价格调整、数据可迁移性、运行时间SLA以及再处理者权利。当 /commercial-legal:review 检测到SaaS或订阅协议时加载。
- [`commercial-legal.stakeholder-summary`](commercial-legal__stakeholder-summary.md)：将合同审查转化为业务利益方实际会阅读的摘要。不是法律备忘录——是对 "能签吗？需要知道什么？"的两分钟回答。当用户说"给业务部门总结一下" "写给[利益方]"解释给采购""非法务摘要"或审查完成后需要发送给法务以外的人时使用。
- [`commercial-legal.vendor-agreement-review`](commercial-legal__vendor-agreement-review.md)：参考：根据团队审查指引审查接收方供应商协议。标注偏离项、评估风险、生成具体 修订语言并路由至合适的审批人。当 /commercial-legal:review 检测到供应商主协议、 服务协议或类似协议时加载。

## corporate-legal（13）

- [`corporate-legal.ai-tool-handoff`](corporate-legal__ai-tool-handoff.md)：检测 AI 辅助审查工具（如 Luminance、Kira 等）是否在使用中，将大批量条款提取 交接给工具，并按 `~/.claude/plugins/config/claude-for-legal-zh/corporate-legal/CLAUDE.md` 中的 信任层级对其输出进行 QA。当用户说"交给AI工具""批量审查""AI提取"或 diligence-issue-extraction 遇到大批量类别时使用。
- [`corporate-legal.board-minutes`](corporate-legal__board-minutes.md)：按你的内部格式起草董事会或专门委员会会议纪要。从你的日历中自动检测即将召开的 董事会和委员会会议，询问议程及任何演示文稿或预读材料，并生成一份根据你的种子 会议纪要学习的完整格式草案。同时处理替代会议的书面决议。触发："董事会纪要" "起草纪要""即将召开的董事会""委员会纪要""书面决议"或日历检测到即将召开的 董事会或委员会事件。
- [`corporate-legal.closing-checklist`](corporate-legal__closing-checklist.md)：什么在阻碍交割——维护交割检查表，包含状态、关键路径和距交割天数。自我更新： 从尽调发现和清单构建中接收新项目，追踪状态，呈现阻碍项。当用户说"交割检查表" "还差什么""检查表状态""加入检查表"或按计划状态拉取时使用。
- [`corporate-legal.cold-start-interview`](corporate-legal__cold-start-interview.md)：内部冷启动访谈（需求清单 + 先前备忘录），或用于逐项交易上下文的 --new-deal。模块化：识别哪些实务领域适用（并购、董事会与公司秘书、 公众公司、主体管理），然后对每个活跃模块询问有针对性的问题， 仅将相关章节写入插件配置。在全新安装时、CLAUDE.md 仍有 [PLACEHOLDER] 标记时、开始新交易时、或重新检查集成或刷新某一模块时使用。
- [`corporate-legal.customize`](corporate-legal__customize.md)：公司业务实务画像的引导式定制——修改一项配置而无需重新运行完整的冷启动访谈。 调整风险姿态、上报联系人、活跃模块（并购/董事会与公司秘书/公众公司/主体管理）、 重要性阈值、披露清单格式、决议先例或事项工作区路径。当用户说"改一下我的[某配置]" "更新我的配置""编辑我的实务画像""调整我的设置"或"定制"时使用。
- [`corporate-legal.deal-team-summary`](corporate-legal__deal-team-summary.md)：将尽调发现汇总为适合受众层级的交易团队简报——面向领导层的执行摘要、面向团队的 工作摘要。当用户说"给交易团队简报""尽调现状如何""汇总发现给[受众]" "交易更新"或按简报频率触发时使用。
- [`corporate-legal.diligence-issue-extraction`](corporate-legal__diligence-issue-extraction.md)：读取数据室文件并按内部类别和重要性阈值提取问题，以内部备忘录格式产出发现。 当用户说"审查数据室""从[文件夹]提取问题""尽调审查""数据室里有什么" 或指向数据室文件时使用。
- [`corporate-legal.entity-compliance`](corporate-legal__entity-compliance.md)：主体合规追踪器——初始化、报告即将到来的截止日、更新状态、运行健康审计、 导出为 CSV。维护从主体清单构建的 compliance-tracker.yaml，按主体和 注册地计算申报截止日，呈现未来30/60/90天内的待办事项。当用户说"主体合规" "申报截止日""年报到期""主体追踪器""什么申报到期""主体健康"或"存续状态"时使用。
- [`corporate-legal.integration-management`](corporate-legal__integration-management.md)：交割后并购整合追踪器——分阶段工作计划、同意追踪、规模化合同转让、 每周状态报告。从任何可获取的交易工件（股权收购协议、交易摘要、 交割检查表）初始化，并连接到来自并购冷启动的 deal-context.md 和 closing-checklist.yaml。当用户说"整合""交割后""同意未决" "合同转让""整合状态"或"交易还差什么"时使用。
- [`corporate-legal.material-contract-schedule`](corporate-legal__material-contract-schedule.md)：从尽调发现构建重大合同披露清单，适用股权收购协议的重大合同定义，并按 协议清单格式排版。当用户说"建合同清单""披露清单""清单 3.X" "重大合同列表"或起草披露清单时使用。
- [`corporate-legal.matter-workspace`](corporate-legal__matter-workspace.md)：管理事项工作区——创建、列出、切换、关闭或分离活跃事项，使多客户执业者将一个 客户的上下文与其他客户隔离。任何需要知道正在处理哪个事项的实质性技能均读取 本技能。当用户说"新事项""切换事项""列出事项""关闭事项"或希望仅以实务级工作时使用。
- [`corporate-legal.tabular-review`](corporate-legal__tabular-review.md)：表格审查——一行一文件，一列一数据点，每个单元格标注来源。为并购尽调而构建 （"审查这200份目标公司合同中的控制权变更、合同转让和重大不利变化条款"）， 但适用于任何需要产出电子表格的批量审查。当用户说"表格审查""审查网格""建一个网格" "从这些合同中提取这些字段""审查这些文件中的X、Y、Z""给我一个关于……的电子表格" "批量审查"或指向文件夹并要求比较时使用。
- [`corporate-legal.written-consent`](corporate-legal__written-consent.md)：以内部格式起草董事会或专门委员会的一致书面决议，从决议存储库中检索先例。 处理多决议决议、董事冲突标记、适用法律下的通知要求以及签署人追踪， 包含对重大单项行动的内置范围警示。当用户说"书面决议""一致决议" "董事会决议""替代会议的决议""书面审定"或描述一项需要董事会批准但无需召开会议的行动时使用。

## criminal-legal（7）

- [`criminal-legal.bail-application`](criminal-legal__bail-application.md)：取保候审及羁押必要性审查申请辅助。从脱敏案情中提取法定事由与酌定事由， 辅助撰写逻辑清晰、情理法并重的申请文书框架。当用户要求"申请取保候审"、 "羁押必要性审查"、"变更强制措施"或梳理取保事由时使用。
- [`criminal-legal.case-analysis`](criminal-legal__case-analysis.md)：刑事案卷笔录与证据链梳理。协助律师从大量脱敏后的供述、证人证言、物证中 提取关键时间线，寻找供述矛盾点和证据闭环断裂处。当用户提供脱敏后的 讯问笔录、询问笔录摘要，要求"交叉对比时间线"、"找出供述矛盾"、 "梳理证据链"或评估孤证问题时使用。
- [`criminal-legal.cold-start-interview`](criminal-legal__cold-start-interview.md)：运行冷启动面谈以了解你的刑事业务实务并撰写实务画像。 用于首次安装、实务画像缺失或仍含占位符时，使用 --redo 重新设置、 或在连接或断开 MCP 后使用 --check-integrations 重新探测集成。 这是全新安装时唯一应运行的技能。
- [`criminal-legal.compliance-non-prosecution`](criminal-legal__compliance-non-prosecution.md)：涉案企业合规不起诉审查与整改大纲辅助。基于《涉案企业合规建设、评估和 审查办法（试行）》，评估企业合规整改草案，发现盲点，提示第三方监督 评估的实质性证据要求。当用户处理涉税、环保、数据安全等涉企犯罪案件， 要求"合规整改审查"、"合规不起诉评估"、"整改计划盲点"时使用。
- [`criminal-legal.customize`](criminal-legal__customize.md)：引导式微调刑事业务实务画像——不必重跑完整冷启动面谈即可修改单项设置。 调整执业角色、辩护立场校准、常见案件类型、汇报审批链、检索集成或 事项工作区路径。当用户说"改一下我的某项设置"、"更新画像"、 "自定义"时使用。
- [`criminal-legal.defense-strategy`](criminal-legal__defense-strategy.md)：辩护思路与类案法理分析。根据脱敏案情拆解犯罪构成要件，分析罪与非罪、 此罪与彼罪的界限，提取争议焦点，提出无罪或罪轻的辩护切入点。当用户 描述脱敏案情并询问"构不构成犯罪"、"定什么罪更轻"、"辩护思路"时使用。
- [`criminal-legal.matter-workspace`](criminal-legal__matter-workspace.md)：管理事项工作区——创建、列表、切换、关闭或解除（实务级）。 为多案件执业者保持一个委托的上下文与其他案件隔绝——刑事案件间的 事实隔离同时是保密义务要求。用于开启新案件、切换案件、列出案件、 关闭/归档案件或仅在实务级工作时。

## employment-legal（20）

- [`employment-legal.cold-start-interview`](employment-legal__cold-start-interview.md)：首次配置访谈——从你的劳动规章制度和解除备忘录中学习你的管辖范围 和上报规则。询问哪些省/直辖市有员工，阅读种子文件，并构建 管辖地感知的上报表。在首次安装、CLAUDE.md 中仍有 [PLACEHOLDER] 标记时使用，或使用 --redo 或 --check-integrations 重新运行时使用。
- [`employment-legal.customize`](employment-legal__customize.md)：引导式自定义你的劳动法实践画像——修改一项内容 而不重新运行整个首次配置访谈。调整管辖范围、 风险姿态、上报联系人、录用审查规则、解除审查规则、 规章制度立场、调查偏好或案件工作空间路径。当用户说 "修改我的[某物]"、"添加管辖地"、"更新我的画像"、 "编辑我的配置"或"自定义"时使用。
- [`employment-legal.expansion-kickoff`](employment-legal__expansion-kickoff.md)：启动在新省/直辖市或地域的用工扩张规划——收集基础信息，运行 劳务派遣 vs 业务外包 vs 直接用工的用工结构框架分析，起草跨职能问题清单， 浮现该地域的特定风险标记，并创建持续追踪文件。当有人说"我们要在[地域]招人"、 "扩张到[省/直辖市]"或"在[地域]的首次用工"时使用。
- [`employment-legal.expansion-update`](employment-legal__expansion-update.md)：更新进行中的跨地域用工扩张项目状态——重新计算现已解封的项目， 标记任何逾期的项目，浮现下一优先级。当自上次会话以来已有工作进展， 且扩张追踪文件需要反映当前状态时使用。
- [`employment-legal.handbook-updates`](employment-legal__handbook-updates.md)：将拟议的规章制度变更与现行版本进行diff对比，标记连锁影响 和省级补充条款影响。当用户说"更新规章制度"、"将此添加到规章制度"、 "规章制度变更"或有一项制度准备纳入时使用。
- [`employment-legal.hiring-review`](employment-legal__hiring-review.md)：审查录用通知书及竞业限制/保密条款——含管辖地检查。实质性规则（竞业限制可执行性、 工时制度分类、个人信息保护）在每次录用时研究提取，不预先存储。当用户提出 "审查这个录用通知"、"这里能用竞业限制吗"、"检查这份录用通知书"、 "在[某地]招聘"或附上录用通知书时使用。
- [`employment-legal.internal-investigation`](employment-legal__internal-investigation.md)：Reference: shared framework for managing internal investigations from intake through final memo — privileged investigation log, document processing with needle-finding, source coverage tracking, Q&A against the log, memo drafting, and audience summaries. Loaded by /investigation-open, /investigation-add, /investigation-query, /investigation-memo, and /investigation-summary; not invoked directly.
- [`employment-legal.international-expansion`](employment-legal__international-expansion.md)：Reference: implementation-planning framework for international hiring — EOR vs. entity decision framing, cross-functional triggers for tax/finance/HR, structured outside-counsel briefing requests, and a persistent gap tracker. Loaded by /expansion-kickoff and /expansion-update; not invoked directly.
- [`employment-legal.investigation-add`](employment-legal__investigation-add.md)：向进行中的调查添加数据——文件、访谈记录或观察意见。 按已记录的筛选标准批量处理，浮现重要事项，记录所有已审查内容 以供覆盖验证。当新的证据、访谈记录或文件材料进入进行中的调查时使用。
- [`employment-legal.investigation-memo`](employment-legal__investigation-memo.md)：从调查日志起草或更新调查备忘录。当调查进展到可以撰写第一版备忘录时， 或当新数据已添加且现有草案需要更新时使用。
- [`employment-legal.investigation-open`](employment-legal__investigation-open.md)：开启新的内部调查事项——运行立案登记，生成证据来源清单， 并创建持续调查日志。当收到投诉或指控，且律师需要建立一个 受保密保护的调查工作空间时使用。
- [`employment-legal.investigation-query`](employment-legal__investigation-query.md)：对进行中的调查日志进行查询——证人说了什么、哪些地方陈述互相矛盾、 存在哪些证据缺口、每个问题上最有证明力的证据是什么。 当律师需要查询调查记录而不重新阅读每个条目时使用。
- [`employment-legal.investigation-summary`](employment-legal__investigation-summary.md)：从调查备忘录起草面向特定受众的摘要——HR版本、管理层版本或外部律师版本。 当调查备忘录需要传达给不应看到完整保密工作成果的受众时使用。
- [`employment-legal.leave-tracker`](employment-legal__leave-tracker.md)：检查进行中的假期，获取截止日期预警和需要做出的决策。仅呈现 需要采取行动的假期并说明原因——不是状态面板。建议每周运行， 或每当律师需要知道哪些假期有即将到来的审批、证明或到期截止时使用。
- [`employment-legal.log-leave`](employment-legal__log-leave.md)：向假期登记册添加新假期条目，录入开始追踪截止日期所需的最低信息。 当员工开始休假且你希望追踪器从第一天起监控审批、证明和到期时间时使用。
- [`employment-legal.matter-workspace`](employment-legal__matter-workspace.md)：管理案件工作空间——新建、列表、切换、关闭或解除（实务级）。 创建、列举、切换、关闭和解除活跃案件，使一个客户委托的上下文 绝不泄露到另一个。当多客户执业者说"新案件"、"切换案件"、 "列出我的案件"、"关闭此案件"或需要管理哪个案件活跃时使用。
- [`employment-legal.policy-drafting`](employment-legal__policy-drafting.md)：起草劳动规章制度/员工手册——含省级补充条款，在管辖范围内法律有差异时 生成地方版本。当用户说"起草一份[主题]制度"、"我们需要关于[主题]的规定"、 "更新我们的[主题]制度"或指出制度空白时使用。
- [`employment-legal.termination-review`](employment-legal__termination-review.md)：劳动合同解除审查——高风险标记检测、经济补偿/赔偿金计算及最终工资支付时点 按管辖地（省/直辖市）逐项审查。管辖地特定规则（解除条件、补偿标准、通知义务） 在每次审查时研究提取，不预先存储。当用户提出"审查这个解除"、"能解除这个人吗"、 "解除审查"或描述解除场景时使用。
- [`employment-legal.wage-hour-qa`](employment-legal__wage-hour-qa.md)：管辖地感知的劳动用工问答——工时制度分类、加班工资、最低工资、 年休假、产假、病假/医疗期、最终工资支付——针对具体省/直辖市回答， 以研究提取的现行规则为依据而非记忆陈述。当用户提出任何劳动法问题， 或说"[某地]的规则是什么"、"这个岗位是否适用不定时工作制"、 "我们需要支付加班费吗"或"可以把这个岗位归类为"时使用。
- [`employment-legal.worker-classification`](employment-legal__worker-classification.md)：对拟议用工安排进行劳动关系认定——根据劳社部发〔2005〕12号三要素逐项分析， 区分劳动关系、劳务关系、承揽关系，并标识用工模式与事实之间的认定偏差。 仅适用于尚未开始的前瞻性分析。当用户提出"我们想用一个人做承包商"、 "这是劳务关系还是劳动关系"、"如何认定这个人的用工关系"或描述拟议用工安排时使用。

## ip-legal（12）

- [`ip-legal.cease-desist`](ip-legal__cease-desist.md)：起草侵权警告函（发送模式）或对收到的警告函进行分诊（接收模式）。当依你的 执法姿态对侵权人主张权利并发送校准后的警告函，或对收到的警告函进行分诊生成 结构化选项备忘录附建议时使用。
- [`ip-legal.clearance`](ip-legal__clearance.md)：商标清除初步检索——排除性筛查+近似商标查询，产出标注清单而非清除法律意见。当新商标 被提出、被询问某商标是否可用或需要进行排除检索、或在完整专业检索前评估混淆可能性因素 时使用。本技能绝不作出商标无冲突的结论。
- [`ip-legal.cold-start-interview`](ip-legal__cold-start-interview.md)：运行冷启动面谈以了解你的知识产权实务并撰写实务画像。 用于首次安装、实务画像缺失或仍含占位符时，使用 --redo 重新设置、 或在连接或断开 MCP 后使用 --check-integrations 重新探测集成。 这是全新安装时唯一应运行的技能。
- [`ip-legal.customize`](ip-legal__customize.md)：Guided customization of your IP practice profile — change one thing without re-running the whole cold-start interview. Adjust risk posture, escalation contacts, portfolio scope, brand protection strategy, enforcement posture, clearance thresholds, OSS review rules, or matter workspace paths. Use when the user says "change my [thing]", "update my profile", "edit my config", or "customize".
- [`ip-legal.fto-triage`](ip-legal__fto-triage.md)：自由实施（FTO）初检——对可能构成障碍的专利进行结构化初步审查，非FTO法律意见。 当产品、工艺或功能被评估是否存在障碍专利、被询问是否有任何东西阻碍产品上市、 或需要在专利律师审查前对最可能的专利构建初步权利要求对照表时使用。 本技能绝不作出产品可自由实施的结论。
- [`ip-legal.infringement-triage`](ip-legal__infringement-triage.md)：知识产权侵权初步筛查——涵盖商标、著作权、专利和商业秘密的侵权因素清单， 标注各方有利/不利因素，不作侵权结论。用于评估他人是否侵犯你的知识产权、 你是否可能侵犯他人权利、出现山寨产品或抄袭者时，或判断事项是否值得追诉及如何追诉。
- [`ip-legal.invention-intake`](ip-legal__invention-intake.md)：发明披露初步筛查——新颖性、创造性、可授权主题、公开日和 可检测性及战略价值。用于收到发明披露、需要判断是否值得进行 现有技术检索和专利律师审查、进一步调查或驳回时。
- [`ip-legal.ip-clause-review`](ip-legal__ip-clause-review.md)：审查协议中的知识产权条款——权利归属、所有权、许可授予、 保证、赔偿。用于审查劳动/顾问/SOW/供应商/许可协议中的知识产权条款， 当被要求检查权利归属语言或许可范围时，或当知识产权条款的协议被粘贴或附加时。
- [`ip-legal.matter-workspace`](ip-legal__matter-workspace.md)：管理事项工作区——创建、列表、切换、关闭或解除（实务级）。 为多客户执业者保持一个客户或委托的上下文与其他客户隔绝。 用于用户想要开启新事项、切换事项、列出事项、关闭/归档事项或仅在实务级工作时。
- [`ip-legal.oss-review`](ip-legal__oss-review.md)：开源许可证合规检查——对依赖列表、单个库或对外发布代码。 用于审查清单/SBOM/代码仓库的copyleft义务和许可证兼容性， 当被问及某库是否可以发布、或准备将代码开源时。
- [`ip-legal.portfolio`](ip-legal__portfolio.md)：追踪知识产权组合——注册、续展、维持费和商标使用声明。 用于检查到期续展事项、添加或更新资产、记录维持费缴纳， 或审计登记簿中的空白、失效及商业使用问题。
- [`ip-legal.takedown`](ip-legal__takedown.md)：起草"通知-删除"通知（依信息网络传播权保护条例）、对收到的通知进行分诊或起草反通知。 当通过著作权通知主张权利并经历合理使用和伪证双重关口，当收到的通知需要分诊为合规/ 反通知/协商/忽略选项，或当起草反通知并经历联邦管辖同意关口时使用。

## law-student（13）

- [`law-student.bar-prep-questions`](law-student__bar-prep-questions.md)：法考备考题目——客观题或主观题，针对你的薄弱科目和考试类型。追踪错题并回归 薄弱模式。当用户说"法考练习""客观题""主观题""测试我"时使用。
- [`law-student.case-brief`](law-student__case-brief.md)：按你偏好的格式撰写案例摘要。在训练模式下，要求学生在写摘要前先陈述裁判要旨。 当用户说"摘要[案例]""[案例]的裁判要旨是什么""案例摘要"或粘贴案例文本时使用。
- [`law-student.cold-call-prep`](law-student__cold-call-prep.md)：课堂提问准备——预测老师可能提问的问题并以苏格拉底式追问训练，标注你的薄弱 环节以便课前重温。当用户说"准备明天的课""课堂提问[案例]""[老师]可能在 [案例]上问什么"或指向指定阅读材料时使用。
- [`law-student.cold-start-interview`](law-student__cold-start-interview.md)：关于你的访谈和材料收录——课程、法考报考地、学习风格（追问训练型 vs 讲解引导型）、 过往大纲、有反馈的批改论文、历年考题、法考真题集、教学大纲、已撰写论文。 在新安装、用户说"设置"或"开始"时使用，或使用 --check-integrations 重新探测连接器。
- [`law-student.customize`](law-student__customize.md)：引导式自定义你的法学学习画像——无需重新运行完整的新手导入访谈即可修改单项设置。 调整当前课程、学习风格、大纲偏好、法考备考科目、种子材料或学习节奏。 当用户说"修改我的[某项]""添加课程""更新我的画像""新学期""自定义"时使用。
- [`law-student.exam-forecast`](law-student__exam-forecast.md)：分析同一授课教师的历年考题以揭示模式——科目权重、反复出现的考点陷阱、 偏好的案例假设类型、政策vs法条分析的比例——并预测今年考试可能的重点。 当用户说"考试考什么""分析历年考题""预测考试"或分享历年考题时使用。
- [`law-student.flashcards`](law-student__flashcards.md)：生成或训练法条概念记忆卡片——莱特纳式记忆桶，按科目的 Markdown 存储， 带自我评估的训练模式。当用户说"训练记忆卡片""根据[材料]制作记忆卡片" "考我卡片"或想记忆法条时使用。
- [`law-student.irac-practice`](law-student__irac-practice.md)：给 IRAC 论文评分——结构、考点识别、规则准确性、分析深度和组织。绝不代写 论文或展示范文；追踪跨练习的模式。当用户说"批改我的 IRAC""检查我的论文" 或"我写了这个，给我反馈"时使用。
- [`law-student.legal-writing`](law-student__legal-writing.md)：对法律写作草稿（备忘录、代理词、论文、法考主观题答案）的结构性反馈—— 组织结构、分析深度、清晰度、引注格式。绝不代写重写。当用户说"给我的备忘录 提反馈""读一下我的草稿""批评我的代理词"时使用。
- [`law-student.outline-builder`](law-student__outline-builder.md)：按你的格式从课堂笔记和教材构建或扩展课程知识大纲。搭建框架——不替你 写大纲。当用户说"大纲[科目]""添加到我的大纲""从[材料]构建大纲" 或指向课堂材料时使用。
- [`law-student.session`](law-student__session.md)：在一个科目上运行一场集中的 N 题练习——客观题、主观题或记忆卡片。 追踪表现并更新学习计划。当用户说"给我出10道[科目]题""做一场[科目]练习" "做5张[科目]卡片"或想练习固定数量的题目并让计划随之调整时使用。
- [`law-student.socratic-drill`](law-student__socratic-drill.md)：苏格拉底式追问训练——我问，你答，我追问。在你真正掌握之前绝不给你答案。 当用户说"训练我""提问我""苏格拉底式""测试我的[科目]"或想进行主动学习时使用。
- [`law-student.study-plan`](law-student__study-plan.md)：构建或更新长期法考备考（或期末备考）学习计划——分阶段、按薄弱科目的权重分配、 每日练习安排，根据 study-plan.yaml 中的练习历史自适应调整。 当用户说"制定学习计划""规划我的法考备考""安排我的复习""我该怎么复习[X]"时使用。

## legal-builder-hub（10）

- [`legal-builder-hub.auto-updater`](legal-builder-hub__auto-updater.md)：检查已安装社区技能的更新。展示差异并要求明确批准后才应用。 当用户说"检查更新""更新我的技能""已安装技能有什么更新"或从 registry-sync agent 调用时使用。
- [`legal-builder-hub.cold-start-interview`](legal-builder-hub__cold-start-interview.md)：实践画像访谈，推荐并安装社区法律技能的入门包。这是整个生态系统的冷启动—— 询问你是什么类型的律师并推荐首先安装什么。在新安装、用户说"帮我开始"或 "我应该安装什么"时使用，或在添加或移除 MCP 连接器后重新运行集成可用性检查。
- [`legal-builder-hub.customize`](legal-builder-hub__customize.md)：引导式定制你的法律构建中心画像——无需重新运行整个冷启动访谈即可更改一项内容。 调整实践画像、已安装入门包、监视的注册表、更新偏好或质量评估严格度。 当用户说"更改我的[某内容]""添加注册表""更新我的画像""编辑我的配置" 或"定制"时使用。
- [`legal-builder-hub.disable`](legal-builder-hub__disable.md)：禁用一个通过中心安装的社区技能而不移除其文件。当用户想临时停用一个 社区技能（"禁用[技能]"）、保持配置但停止其 hooks 触发或重新启用 之前已禁用的技能时使用。
- [`legal-builder-hub.registry-browser`](legal-builder-hub__registry-browser.md)：搜索已监视注册表中的社区法律技能，显示匹配项及其描述，并提供在安装前 查看完整 SKILL.md 的选项。当用户说"浏览""搜索技能""找某个方面的技能" "有什么可用的"或想添加新注册表到监视列表时使用。
- [`legal-builder-hub.related-skills-surfacer`](legal-builder-hub__related-skills-surfacer.md)：基于其他插件中的近期活动推荐社区技能。检查社区是否已构建了与某任务 相关的内容，并以非侵入方式提及一次。当用户说"这个有没有社区技能" "还有什么可用的"或询问技能推荐时使用；也作为其他插件工作流的被动环节运行。
- [`legal-builder-hub.skill-installer`](legal-builder-hub__skill-installer.md)：从已监视注册表安装社区技能。先读白名单，获取，展示原始 SKILL.md （而非仅摘要），运行结构性信任检查，运行 skills-qa，仅在用户明确 批准后才写入文件。当用户说"安装[技能]"、在浏览中选择安装、或提供 直接技能 URL 时使用。
- [`legal-builder-hub.skill-manager`](legal-builder-hub__skill-manager.md)：参考：针对通过法律构建中心安装的社区技能的详细卸载、禁用和重新启用工作流。 默认安全——拒绝触碰第一方插件技能，删除文件前确认，记录每次操作。 由 /legal-builder-hub:uninstall 和 /legal-builder-hub:disable 技能加载。
- [`legal-builder-hub.skills-qa`](legal-builder-hub__skills-qa.md)：对照法律技能设计框架评估一个技能——十三个设计参数（包括信任面、新鲜度、 模式验证和冲突检测）、三种法律失败模式、以及三档裁决（就绪 / 某些关切 / 重大关切）。在决定是否信任一个社区技能以安装前、向团队部署第一方技能前、 或当用户问"我该信任这个吗？"或"这个技能设计得好吗？"时使用。 作为 /legal-builder-hub:skill-installer 的一部分自动运行。
- [`legal-builder-hub.uninstall`](legal-builder-hub__uninstall.md)：卸载通过本中心安装的社区技能。删除文件前确认，拒绝触碰第一方插件技能， 并记录每次操作。当用户想完全移除某个社区技能（"卸载[技能]"、 "移除这个技能"）而非仅禁用它时使用。

## legal-clinic（16）

- [`legal-clinic.build-guide`](legal-clinic__build-guide.md)：帮助诊所指导老师撰写实践领域指南，配置面向学生技能的行为——接待问题、 教学姿态（assist / guide / teach）、审查门控、跨插件检查、本地规则。 当指导律师需要撰写或修订按实践领域的指南、调整诊所技能在其诊所类型 下的行为或将其教学理念设定为插件配置时使用。
- [`legal-clinic.client-comms-log`](legal-clinic__client-comms-log.md)：记录当事人沟通——电话、邮件、短信、信函、面谈、语音留言。 按案件仅追加记录，含日期条目、方向、媒介、摘要、行动事项。 与 /client-letter 和 /status client 协同使用。 当需要记录通话或当事人邮件、查阅沟通日志或询问"我们上次告诉[当事人]什么"时使用。
- [`legal-clinic.client-intake`](legal-clinic__client-intake.md)：结构化接待——实践领域模板、跨领域考点识别、利益冲突标记、分流分类。 生成学生分析、指导老师审查的格式化案件摘要。不决定是否受理案件。 当开始新当事人接待、进行接待访谈或记录新当事人情况时使用。
- [`legal-clinic.client-letter`](legal-clinic__client-letter.md)：基于模板的常规当事人信函——预约确认、文件索取、"已提交"简报。 使用通俗语言，包含必要元素，附指导路由。不含实质性建议。 当学生需要发送常规信函、预约确认、文件索取信或向当事人发送简短状态说明时使用。
- [`legal-clinic.cold-start-interview`](legal-clinic__cold-start-interview.md)：指导老师的一次性诊所设置——实践领域、管辖地、指导风格（正式审查队列 / 可配置标记 / 较轻触），以及手册/规则上传。写入 CLAUDE.md 使所有其他技能 和每个运行 /ramp 的学生都从相同的诊所背景读取。在新安装、CLAUDE.md 有 占位符、使用 --redo 重新设置或使用 --check-integrations 重新检查集成时使用。
- [`legal-clinic.customize`](legal-clinic__customize.md)：引导式定制你的法律诊所画像——无需重新运行整个冷启动访谈即可更改一项内容。 调整诊所画像、管辖地、指导风格、实践领域模板、学期配置或产出保障。 当用户说"更改我的[某内容]""新学期""添加实践领域""更新我的配置" 或"定制"时使用。
- [`legal-clinic.deadlines`](legal-clinic__deadlines.md)：追踪案件截止日期——添加、跨案汇总报告、更新、完成、关闭。 按可配置阈值预警（默认14/7/3/1天）；逾期项目保持标记直至解决。 诊所工作量的运营记录。当学生或指导老师需要添加截止日期、查询本周 到期事项、获取截止日期报告或更新案件截止日期时使用。
- [`legal-clinic.draft`](legal-clinic__draft.md)：常见诊所文件的初稿——实践领域模板（劳动争议仲裁申请书、离婚起诉状、 人身保护令申请书、律师函等），管辖地感知的格式，明确为需要学生分析 和指导律师审查的起手点。当学生需要起诉状、信函、申请书、陈述书或 其他诊所文件的初稿时使用。
- [`legal-clinic.form-generation`](legal-clinic__form-generation.md)：参考：已弃用——请使用 `/draft` 代替。本技能已在 v2 重构中并入 draft 技能，后者处理实践领域文件生成（含表格填充）。保留为重定向以支持迁移。
- [`legal-clinic.memo`](legal-clinic__memo.md)：IRAC 框架化的案件分析备忘录，标注检索缺口——提供框架结构而非分析结论。 规则部分是"待检索"，应用部分是"学生分析"提示，结论部分留空。 当学生需要搭建案件分析备忘录框架、撰写分析或在案件中构建 IRAC 备忘录时使用。
- [`legal-clinic.plain-language-letters`](legal-clinic__plain-language-letters.md)：参考：已弃用——常规信函请使用 `/client-letter`，实质性更新请使用 `/status client`。在 v2 重构中拆分为两个更聚焦的技能。保留为重定向以支持迁移。
- [`legal-clinic.ramp`](legal-clinic__ramp.md)：学生学期导入——诊所程序、工具导览、真实案件之前的实践练习。 读取指导老师在设置时上传的手册并以互动方式教学。 当新诊所学生说"帮我导入""我是诊所新人""开始"，或每学期开始时使用； 传入 --card 获取一页参考卡。
- [`legal-clinic.research-start`](legal-clinic__research-start.md)：法律问题的检索路线图——需查阅的法条、需调查的案例法领域、行政监管框架、 北大法宝/法信/元典检索关键词。提供线索和框架，非权威引注；学生核实并 发展所有内容。当学生询问从哪里开始检索、需要某个问题的检索路线图、 或需要识别已有检索中的缺口时使用。
- [`legal-clinic.semester-handoff`](legal-clinic__semester-handoff.md)：学期末案件交接备忘录——/ramp 的镜像。生成按案件的移交备忘录和群体摘要， 使离届群体将工作干净地移交给新群体。读取截止日期、当事人沟通和案件历史。 当指导老师或离届学生需要结束学期、构建移交备忘录或协助毕业/退出学生离任时使用。
- [`legal-clinic.status`](legal-clinic__status.md)：按受众的案件状态摘要——面向当事人（通俗语言）、面向内部（供指导老师）、 或面向法院（按本地规则的正式文书标题格式）。同样的事实，不同的表述框架和深度。 当学生需要更新当事人、向指导老师汇报或准备法院状态报告时使用。
- [`legal-clinic.supervisor-review-queue`](legal-clinic__supervisor-review-queue.md)：指导老师审查队列——学生输出在此等待指导老师批准后才能发给当事人或法院。 仅在冷启动设置时选择"正式审查队列"指导风格时活跃；否则休眠。 当指导老师想查看等待审查的内容、批准、编辑后批准或退回某项时使用。

## litigation-legal（19）

- [`litigation-legal.brief-section-drafter`](litigation-legal__brief-section-drafter.md)：按内部风格起草法律文书章节，与案件理论保持一致——每个事实有出处， 每个案例经核实，每个论点绑定理论。当用户说"起草[章节]"、 "写事实部分"、"关于[问题]的代理意见"或需要法律文书章节初稿时使用。
- [`litigation-legal.chronology`](litigation-legal__chronology.md)：从声明的文件来源和上传材料构建或更新大事记——提取带日期的事件、 去重，并按案件理论标记重要性。当用户要求从证据材料或案件文件 构建大事记或时间线，说"从材料中提取时间线"或"什么发生了什么时间"， 或需要工作大事记、事实陈述或证人特定时间线时使用。
- [`litigation-legal.claim-chart`](litigation-legal__claim-chart.md)：构建或审查要件分析表——专利权利要求对照表（侵权、无效或审查）或 民事构成要件分析表（任何诉讼请求或抗辩），每个单元格附精确引用， 缺口检测为优先输出。当用户要求要件分析表、权利要求对照表、 证据对照表、侵权或无效主张、逐要件映射，或问"我们证明[主张]还缺什么"时使用。
- [`litigation-legal.cold-start-interview`](litigation-legal__cold-start-interview.md)：诉讼插件首次配置——按角色分流（法务、律所律师、独立执业）、 按立场分流（原告、被告、两者皆有），捕获风险校准、执业背景和文书风格， 写入实践画像 CLAUDE.md。在全新安装时、用户想设置或重做实践画像时、 或重新检查可用集成时使用。
- [`litigation-legal.customize`](litigation-legal__customize.md)：引导式自定义你的诉讼实践画像——修改一项而不重新运行整个首次配置访谈。 调整执业角色、立场（原告/被告/混合）、风险校准、执业背景、 文书风格、上报表联系人、严重性词汇或案件工作空间路径。 当用户说"修改我的[某项目]"、"更新我的画像"、"编辑我的配置"或"自定义"时使用。
- [`litigation-legal.demand-draft`](litigation-legal__demand-draft.md)：从已完成的委托登记起草律师函——通过保密/自认风险/和解谈判姿态检查清单门禁， 输出 .docx，附发送后检查清单，并提供创建案件的选项。当用户说 "起草律师函"、"写[类型]函"或已完成委托登记准备转为可发送草案时使用。
- [`litigation-legal.demand-intake`](litigation-legal__demand-intake.md)：律师函起草前的委托背景收集——当事人、事实、依据、筹码、 最佳替代方案和保密过滤——写入结构化的委托登记文件供 律师函起草技能读取。当用户想准备律师函、在起草前进行委托登记， 或获取付款催告、违约/催告整改、停止侵权等律师函的背景时使用。
- [`litigation-legal.demand-received`](litigation-legal__demand-received.md)：来函分流处理——提取关键字段、交叉检索案件组合、评估实质理由、 提出响应方案并附建议，必要时转交案件登记或律师函起草。 当用户说"收到一封律师函"、"审查这个来函"或附上来函要求评估时使用。
- [`litigation-legal.deposition-prep`](litigation-legal__deposition-prep.md)：为证人构建庭前准备提纲——从案件材料中提取其相关文件， 围绕案件理论组织要点，并浮现质证材料。当用户说 "为[证人]做庭前准备"、"构建庭审提纲"或"准备[姓名]的庭前会议/庭审"时使用。
- [`litigation-legal.legal-hold`](litigation-legal__legal-hold.md)：发出、更新、解除或报告证据保全通知——将保全通知起草为 .docx， 更新案件日志中的保全字段，并排期下次更新。当用户说 "发出证据保全通知"、"更新保全通知"、"解除保全"或要求全案组合证据保全状态报告时使用。
- [`litigation-legal.matter-briefing`](litigation-legal__matter-briefing.md)：单个案件深度简报——当前姿态、变化之处、下个节点、 待解决问题和风险重评估检查，适用于向法务负责人汇报或外部律师通话前准备。 当用户说"简报[案件]"、"这个案件什么情况"或需要了解特定案件时使用。
- [`litigation-legal.matter-close`](litigation-legal__matter-close.md)：结案——捕获结果、最终敞口和反思教训，从活跃案件组合中归档但不删除记录。 当用户需要结案、说"[案件]结束了"或需要记录和解、撤诉、判决、 撤回或合并结果时使用。
- [`litigation-legal.matter-intake`](litigation-legal__matter-intake.md)：登记新案件——统一问题涵盖标识信息、利益冲突检索、来源、 风险分流、重要性、外聘律师、内部负责人、证据保全和关键日期； 写入 matter.md 和 history.md 并在 _log.yaml 中追加结构化行。 当用户说"新案件"、"登记这个案件"或需要将新案件纳入案件组合时使用。
- [`litigation-legal.matter-update`](litigation-legal__matter-update.md)：向案件历史文件追加带日期的事件记录并刷新日志行—— 捕获新进展、状态变化、风险重评估、期限变更和和解授权变更。 当用户需要记录案件更新、标注进展或对案件组合记录状态变更时使用。
- [`litigation-legal.matter-workspace`](litigation-legal__matter-workspace.md)：为多客户执业场景管理案件工作空间——创建、列表、切换、关闭或脱离活跃案件。 当用户需要创建新案件工作空间、切换活跃案件、列出案件、归档案件或 仅在实务级工作而不关联特定案件时使用。
- [`litigation-legal.oc-status`](litigation-legal__oc-status.md)：为活跃案件组合中的各外聘律师生成每周状态请求邮件草稿—— 每案一份 markdown。当用户要求向外聘律师发状态请求、 每周外聘律师检查或需要从案件组合日志中起草各案状态邮件时使用。
- [`litigation-legal.portfolio-status`](litigation-legal__portfolio-status.md)：从 _log.yaml 汇总案件组合——风险分布、即将到期的节点、 陈旧案件、重要性汇总、阶段分布和异常标注。 当用户问"案件总体情况如何"、"有多少个未结案件"或需要案件组合汇总时使用。
- [`litigation-legal.privilege-log-review`](litigation-legal__privilege-log-review.md)：证据三性审查——对证据清单进行首轮审查，做出明显的 合法性/关联性判断并标记需要律师审查的疑难项目。 当用户说"审查证据清单"、"证据三性审查"、 "检查这些证据的可采性"或有证据清单需要在质证前审核时使用。
- [`litigation-legal.subpoena-triage`](litigation-legal__subpoena-triage.md)：处理送达公司的法院调查令、行政机关协查通知或证人出庭通知—— 分类、分析范围/负担/保密、交叉检索案件组合， 生成异议框架、合规方案和期限日历。当用户说"收到了调查令"、 "被送达协查通知"或附上调查令/协查通知要求评估时使用。

## privacy-legal（9）

- [`privacy-legal.cold-start-interview`](privacy-legal__cold-start-interview.md)：运行冷启动访谈——学习你的隐私实践并从你的处理规则、DPA模板和一份参考PIA写入 CLAUDE.md。在首次运行、CLAUDE.md缺失或有占位符、或用户说"设置隐私插件" "引导我""配置隐私""，或想重新运行访谈或重新检查集成时使用。
- [`privacy-legal.customize`](privacy-legal__customize.md)：Guided customization of your privacy practice profile — change one thing without re-running the whole cold-start interview. Adjust risk posture, escalation contacts, DPA playbook, privacy policy commitments, PIA house style, DSAR process, or matter workspace paths. Use when the user says "change my [thing]", "update my profile", "edit my playbook", or "customize".
- [`privacy-legal.dpa-review`](privacy-legal__dpa-review.md)：依据你的数据处理协议（DPA）操作手册审查一份DPA——自动检测你是受托处理者 还是处理者，并应用操作手册正确的半部分。当用户说"审查这份DPA""检查这份 数据处理附录""客户发来了他们的DPA""这份DPA可以吗"，或附上一份DPA时使用。
- [`privacy-legal.dsar-response`](privacy-legal__dsar-response.md)：处理个人信息主体权利请求（查阅、复制、删除、可携带、更正等）并起草回复——验证身份、 按系统逐一定位数据、评估豁免、起草确认函和实质回复函。当收到个人信息主体权利请求， 用户粘贴查阅/删除/可携带/更正请求，或说"来了个DSAR""查阅请求""删除权""有人想要 他们的数据"时使用。
- [`privacy-legal.matter-workspace`](privacy-legal__matter-workspace.md)：管理事项工作区——新建、列出、切换、关闭或脱离（实践级）。使一个客户或委托的上下文 与其他所有客户或委托分开，适用于多客户执业者。当用户想打开新事项、切换事项、列出事项、 关闭/归档事项或仅在实践级工作时使用。
- [`privacy-legal.pia-generation`](privacy-legal__pia-generation.md)：生成符合内部格式的个人信息保护影响评估（PIA），适用于新功能、产品或处理活动， 使用从种子PIA学习到的结构。当用户说"写一份PIA""个人信息保护影响评估""我们需要 为这个做PIA吗""对这个功能做隐私审查"，或描述一项新的个人信息处理活动时使用。
- [`privacy-legal.policy-monitor`](privacy-legal__policy-monitor.md)：保持个人信息处理规则与实践一致。两种模式：周度扫描已保存的PIA、DPA审查和分诊结果以 发现处理规则漂移；或针对拟议的新实践进行直接查询。当用户问"我们的处理规则覆盖这个吗" "我们想开始做X——处理规则需要更新吗""运行处理规则监控""处理规则扫描"，或想找到处理 规则不再匹配团队实际操作的地方时使用。
- [`privacy-legal.reg-gap-analysis`](privacy-legal__reg-gap-analysis.md)：将新出台或变更的法规与现行个人信息处理规则及实践进行差异对比——输出差距清单和 附负责人和日期的整改计划。当新法规出台，用户问"[某法规]影响我们吗""[某法规] 差距分析""对照[法规]进行合规检查"，或粘贴法规文本时使用。
- [`privacy-legal.use-case-triage`](privacy-legal__use-case-triage.md)：快速判断某项处理活动是否需要个人信息保护影响评估、是否触发个保法第55条法定评估义务， 或可直接推进——同时排查个人信息处理规则冲突并路由至正确的下一步。当用户询问"这个需 要做PIA吗""对这个功能做隐私分诊""对X做隐私检查""从隐私角度看这个行不行"，或描述一 项新的个人信息处理活动、产品功能或供应商关系时使用。

## product-legal（7）

- [`product-legal.cold-start-interview`](product-legal__cold-start-interview.md)：冷启动访谈——连接您的上线追踪器、读取过往审查记录、学习您的风险校准。 在全新安装、产品法务入职或插件配置含有占位符时使用。运行 --redo 重新访谈， 或 --check-integrations 仅重新检测连接器。
- [`product-legal.customize`](product-legal__customize.md)：对产品法务实务画像进行引导式定制——修改单项设置，无需重新运行完整冷启动访谈。 调整风险校准、上报联系人、上线审查框架、营销宣传立场或事项工作空间路径。当用户说 "修改我的[某项设置]""更新我的画像""编辑我的框架""重调我的校准"或"定制"时使用。
- [`product-legal.feature-risk-assessment`](product-legal__feature-risk-assessment.md)：对单个功能或产品领域进行更深入的风险评估，当上线审查发现某个议题需要 超出单行条目的深度分析时使用。结构化分析：可能出什么问题、可能性多大、 后果多严重、如何缓解。当用户说"深入分析这个风险""[功能]风险评估" "可能出什么问题"或上线审查标记了全新议题时使用。
- [`product-legal.is-this-a-problem`](product-legal__is-this-a-problem.md)：对快速的飞书/钉钉问题给出"这有问题吗？"答复——对照您的校准进行模式匹配。 当用户说"这有问题吗""快速问一下""我们能做X吗""这个需要法务审查吗""帮我看看" 或粘贴一个需要即时判断（没问题/需要审查/暂停）的产品经理问题时使用。
- [`product-legal.launch-review`](product-legal__launch-review.md)：对照您的框架和风险校准进行全面产品上线审查。当用户说"审查这个上线" "[功能]法务审查""我们能上线吗""[产品]有什么法律问题"或引用了需要 逐类审查备忘录的产品需求文档或上线追踪工单时使用。
- [`product-legal.marketing-claims-review`](product-legal__marketing-claims-review.md)：审查营销文案中的宣传主张，识别哪些需要证实、改写或删除。 当用户说"审查这份营销文案""检查这些宣传""我们能这么说吗" "这是夸大还是有问题"或粘贴了营销内容（落地页、邮件、广告、标语）时使用。
- [`product-legal.matter-workspace`](product-legal__matter-workspace.md)：管理事项工作空间——新建、列表、切换、关闭或脱钩（实务级）。 当您为多个客户或事项工作、需要创建、列出、切换、关闭或脱钩活跃事项 以防一个委托事项的上下文泄漏到另一个时使用。

## regulatory-legal（9）

- [`regulatory-legal.cold-start-interview`](regulatory-legal__cold-start-interview.md)：冷启动访谈——建立你的监管监测清单、索引政策库并了解你的重要度阈值，使监测器输出信号而非噪音。适用于全新安装、重新配置时（--redo），或重新检查哪些连接器实际响应时（--check-integrations）。
- [`regulatory-legal.comments`](regulatory-legal__comments.md)：审阅公开的征求意见期，记录决策，跟踪截止日期。适用于征求意见稿征求意见窗口开启时，你需要呈现截止日期、决定是否提交意见或记录已提交/不提交/放弃的决策时（--decide CMT-ID）。
- [`regulatory-legal.customize`](regulatory-legal__customize.md)：指导式定制监管实践配置——在不重新运行完整冷启动访谈的情况下对单项进行调整。 调整监管机构监测清单、政策库索引、重要度阈值、差距响应流程、 动态源配置或事务工作区路径。适用于用户说"改我的[某配置]"、"增加一个监管机构"、 "更新我的监测清单"、"编辑阈值"或"定制"时。
- [`regulatory-legal.gap-surfacer`](regulatory-legal__gap-surfacer.md)：参考资料：支持 /regulatory-legal:gaps 和 /regulatory-legal:comments 的共享差距和意见征集跟踪框架。跟踪未关闭的政策差距及其整改状态， 从 policy-diff 中获取差距，呈现开放和即将到期的事项，路由给负责人， 并通过企业通讯工具通知差距负责人，每次发送前需确认。 由 gaps 和 comments 技能在实质工作前加载。
- [`regulatory-legal.gaps`](regulatory-legal__gaps.md)：开放差距跟踪器——已标记但尚未关闭的事项。适用于用户询问"有哪些开放的差距"、"差距跟踪器"、"整改状态"，或想关闭（--close GAP-ID）或风险接受（--accept GAP-ID）一个已跟踪的差距时。
- [`regulatory-legal.matter-workspace`](regulatory-legal__matter-workspace.md)：管理事务工作区——创建、列表、切换、关闭或解除活跃事务（实践层面）。适用于多客户/多事务工作场景，需要将一项委托的上下文与另一项隔离开，或实质技能需要知道它在哪个事务中工作时。
- [`regulatory-legal.policy-diff`](regulatory-legal__policy-diff.md)：将特定法规变化与已索引的政策库进行差异分析。适用于法规发生变化，你需要知道它触及了哪些政策以及差距是什么；用户说"把这个法规与我们的政策做差异分析"、"这影响了哪些政策"、"差距分析"；或 reg-feed-watcher 传递了一项重要事项时。
- [`regulatory-legal.policy-redraft`](regulatory-legal__policy-redraft.md)：产出关闭一个差距的政策修订建议稿（带标记版）。由 /regulatory-legal:gaps 或 /regulatory-legal:policy-diff 找到的差距触发。供内部审阅的初稿——不直接应用到已批准的政策文件中。适用于用户说"重写政策"、"起草政策修复"、"标记政策"或 gap-surfacer 传递差距供起草时。
- [`regulatory-legal.reg-feed-watcher`](regulatory-legal__reg-feed-watcher.md)：检查法规动态源，报告自上次检查以来的新事项，按重要度阈值过滤。适用于用户说"检查法规动态"、"有什么新规定"、"法规更新"、从定时任务触发执行，或手动粘贴法规动态进行分类和差异分析时。
