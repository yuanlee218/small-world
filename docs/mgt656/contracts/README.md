# Part 1 / Part 2 / Part 3 对接包

> 历史接口提案与样例集合，不是部署应用的运行时 API 说明。最终产品行为和验收以
> [技术报告](../technical.md)及 [Sprint 4 报告](../sprints/sprint-4.md)
> 为准。

此目录保留团队早期 v1/v2 设计、数据样例和职责拆分，供理解方案演进。
示例路径和 payload 是设计资料，不是对外 API 地址。

## Part 1 先拿什么

1. [空白表头 templates](dataset/templates)：可以直接按表头准备 CSV。
2. [虚构样例 examples](dataset/examples)：包含“两种不同表述 → 同一具体标签 → 一组配对”。
3. 你的主要输出是 **`matches_output.csv`**。它包含配对双方、共同标签、破冰提示、所属周和发布时间。

| 表 | 用途 | 谁负责 |
| --- | --- | --- |
| students | 用户 ID 和显示名；导入时映射现有账号 | Part 1 / 集成同学提供 roster |
| interest_answers | 用户兴趣回答、是否私密、修改时间 | 现有问卷导出；Part 1 使用 |
| canonical_tags | 统一后的具体兴趣标签 | Part 1 |
| answer_tags | 原始措辞 → 统一标签 | Part 1 |
| weekly_opt_ins | 本周报名名单 | 报名后端导出；Part 1 使用 |
| known_classmate_exclusions | 不希望配到的已认识同学 | 负责该输入的后端提供；Part 1 使用 |
| revealed_match_history | 过去已揭晓的配对，排除重复 | Part 3 / 集成提供；Part 1 使用 |
| matches_output | 本周配对结果，**给后端，不直接给浏览器** | Part 1 |
| match_participants | 接受、跳过、确认时间，**不要靠 AI 生成** | Part 3 |

私密回答不发送给 AI，也不生成标签。两个人都报名、共享具体标签、双方均未排除对方、没有过去已揭晓的配对，才是合格候选。一个人一周最多一组配对。不要填密码、API Key 或真实联系方式。

## 三个按钮怎么对接

统一入口（拟定）：`POST /api/v1/matches/{match_id}/actions/`，通过 Django 登录 session 判断是谁操作。

| 按钮 | action | 操作后的本人视角 |
| --- | --- | --- |
| 接受 / 愿意见面 | accept | 对方没接受：intent_waiting；双方接受：mutual |
| 跳过 | skip | 双方 skipped，本周不再补配 |
| 已经见过面，确认 | confirm_meeting | 只有本人确认：meeting_waiting；双方确认：revealed |

接受是“愿意见面”，不是“已经见过”。同一对用户看见的状态可能不同：A 确认后，A 等待，B 仍需点确认。**双方确认前，响应里完全没有共同兴趣字段，也不能发标签 ID 让前端反查。**

v1 默认接受/跳过后不反悔；未决定的一方仍可跳过，双方接受后只有见面确认。需要改规则时先和 Part 3 统一。

- [完整字段解释、HTTP 约定、状态表和验收案例](matching-v1.md)
- [双方视角的 JSON 返回样例](match-response-examples.json)
- [CSV 格式与导入说明](dataset/README.md)

Part 3 实现后，把真实状态和 `action_url` 接到现有 `make_match_card` / `match_card.html`。这些文件是协作约定，不能替代数据库约束、接口实现或 staging 双账号验收。
