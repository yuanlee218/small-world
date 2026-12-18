# Part 1 交接：标签生成 + 匹配后端（Hugo）

> 历史协作交接快照。最终实现、部署与验收以
> [技术报告](../technical.md)和 [Sprint 4 报告](../sprints/sprint-4.md)
> 为准；以下任务分工不代表当前 backlog。

分支 `hugo/tags-matching`，建在 Olivia 的 `shawy/questionnaire-v2-ui`（#15）之上。
**合并顺序：#14 → #15 → 本分支。**

## 这次做了什么

- 多题问卷的真实存储：`accounts/questionnaire_backend.py` 实现了 `load` / `save`，新问卷默认启用。
- 标签生成：保存问卷后调用 OpenRouter，把回答变成标签，同义说法合并到同一个标签。
- 匹配：按共同标签的稀有度打分，全池一次配完。规则和权重集中在 `matching/engine.py` 的 `Weights`。
- 谜面和建议活动：只把标签（和从标签算出的禁用词）发给模型，代码检查不泄露答案；泄露的那一行让模型重写一次，谜面仍不合格时用通用句子。
- 管理员手动触发：`/staff/drops/`，只有 staff 账号能进。分两步：先预览（只计算、不发布，列出每对的谜面、配不上的人和原因、还有多少回答没打标签），确认后再发布；发布前可以重算，发布后不能改。发布按钮只对页面上显示的那一版预览有效：预览在这期间被重算过（比如另一个标签页或另一位管理员），就什么都不发布，并提示重新查看。
- 假数据：`seed` 会建 200 个虚构学生和 4 个命名演示账号，不调用模型。
- 第 8 道题：在 `teach` 后面加了 `learn`（Something I've always wanted to learn…），用于「能教 ↔ 想学」互补加分。

## 已定的规则

| 规则 | 说明 |
| --- | --- |
| 配对资格 | 两人必须至少有一个**公开**的共同具体标签 |
| 私密回答 | v2 下可参与打标签和加分（按半分），永不作为谜面或揭晓内容；旧政策下的私密回答完全不参与 |
| 敏感内容 | 健康、性取向、移民身份、个人财务不打标签。宗教和政治只在是「在做的事或关注的话题」时才打标签（教会义工、助选），纯身份或信仰表态（I'm a devout Catholic）不打；理由是这些是用户自己写出来的公开内容，私密回答仍按上一行处理。主要靠提示词第 7 条让模型自己判断；代码用明确短语名单兜底，并拦截少数独立健康标签（如 depression、ADHD、cancer），但不拦截 Depression glass、behavioral finance 这类正常兴趣。试过让模型给每个标签单独标注敏感类别，实测它会按整句语境误标（把「骑长途车控制糖尿病」里的长途骑行标成健康类），所以没有采用 |
| 稀有度 | 基数是全体有标签的用户，不是当周报名的人 |
| 多个共同标签 | 最高分的全计，其余最多两个各计一半 |
| 宽泛标签 | 模型把「music」「travel」这类整个领域的标签标为宽泛（`Tag.is_broad`）。迁移会回填已知的旧宽泛标签；之后模型确认旧标签为宽泛时也会升级标记。宽泛标签分数 ×0.3，且只有两人没有任何具体共同标签时才作为配对理由 |
| 互补 | 一方「能教」、另一方「想学」同一标签，该标签分数 ×1.25 |
| 不同学院 / 同学院不同年级 | 总分 ×1.10 / ×1.05 |
| 共同熟人 | 两人的已认识名单重合越多，总分越低，最多 −15% |
| 话题重复 | 优先换一个没用过的共同标签；换不了则 ×0.80 |
| 上次落单 | 总分 ×1.15 |
| 已认识的同学 | 任一方填了对方邮箱就不配 |
| 每人每周 | 最多一个配对；同一周重复运行不改变结果 |

## 给 Yuan（Part 3）

1. 配对表是 `matching.models.Match`。请在它上面加每人的决定和确认记录（例如 `MatchParticipant`），不要改 `Match` 已有字段。对外用 `public_id`，不要暴露数据库 id。
2. 现在 `matching/cards.py:match_card_for` 只给出 `waiting` / `matched` / `no_match`，按钮是禁用的。你接手后在这里换成真实状态并传入 `action_url`。
3. 展示谜面或揭晓前请调用 `match.shared_interest_available()`；为假时说明有人把回答改成了私密或改了内容，不能再展示。揭晓文字用 `match.reveal_text()`。
4. **重配规则待你的数据**：约定是「已揭晓或任一方跳过的永不再配；都接受但没见成的可以再配」。跳过和确认记录在你那边，所以现在暂时是「配过就不再配」。你的表建好后告诉 Hugo，改 `matching/services.py:blocked_pairs` 一处即可。
5. 「见面后评价」归你。做完后把字段告诉 Hugo，用来补行为数据回流（放鸽子降权等）。
6. 周三晚 8 点自动运行是否要做、谁来配置，待定。命令已经有了：`python manage.py run_drop`。

## 给 Olivia（Part 2）

1. `learn` 这道题是后端在 `settings.SMALL_WORLD_QUESTIONS` 里加的，放在 `teach` 后面，页面不用改。措辞和顺序你可以随时调，只要 key 不变。
2. 配过就永不再配，比你约定里「只排除已揭晓」更严格，见上面第 4 条。
3. **宽主题配对**：按你的约定，第一版只按具体标签配。标签上已经存了一层宽主题，匹配里有一个默认关闭的开关 `SMALL_WORLD_THEME_MATCHING`。想请你定：是否放开、多宽算宽、标准是什么。背景是朋友试用时人少，具体标签很难撞上。
4. 配对卡上现在把建议活动接在谜面后面显示（"… Idea: …"）。如果想单独排版，卡片需要多一个字段。
5. 邮箱别名（netid@ 和 first.last@）目前无法识别成同一个人，只按账号邮箱精确匹配；认不出的邮箱会保留，每次配对前重试。

## 给 Doris（Part 4）

1. **Render 环境变量**（staging 和 production 都要加）：
   - `OPENROUTER_API_KEY`：没有它，新回答不会被打标签，新标签只有通用谜面。
   - `ORGANIZER_PASSWORD`：有它 seed 才会创建管理员账号 `organizer`。提交作业时把这个账号写进 grader notes。
   - `DEMO_PASSWORD`（可选）：八个命名演示账号共用的登录密码：`demo-alex`、`demo-sam`、`demo-jamie`、`demo-robin`、`demo-tess`、`demo-nora`、`demo-ines`、`demo-nina`。seed 会按唯一的显示名将已注册的 Ines Brooks / Nina Novak 改为对应用户名，保留其邮箱、档案和问卷回答。
2. `requirements.txt` 新增了 `networkx`；`start.sh` 给 gunicorn 加了 `--timeout 120`，因为手动配对时要等模型返回。
3. 双账号验收路径：管理员登录 → `/staff/drops/` → 预览本周配对 → 点发布。用 `demo-alex` 和 `demo-sam` 验证双方接受、分别确认见面后才揭示兴趣；用 `demo-tess` 和 `demo-nora` 验证任一方跳过后双方看到配对已结束。两组配对均由 seed 稳定提供；`demo-robin` 的回答全部私密，会显示「本周无配对」。
   如果本周结果已发布且 Tess/Nora 已被分开配对，可在 Render Shell 上对本周已发布结果执行一次受确认保护的修复：`python manage.py force_demo_pair --drop-date YYYY-MM-DD --confirm`。这会移除 Tess/Nora 当前的配对并将两人配成一对；他们原来的配对对象会变成未配对。先在 `/staff/drops/` 确认该 drop 日期。
4. 假数据目录已扩展到 63 个兴趣，包含更多长尾主题和更自然的回答变体，位置在 `matching/demo_catalog.py`。标签、谜面和活动均预先写好，seed 不调用模型。固定样例中 200 人、557 条回答有 164 种不同文本；75% 报名时仍几乎人人能配上，所以它只能用于演示和测试，不能预测真实试点覆盖率。目录变更不会覆盖 staging 上已存在的 `sw-demo-*` 资料；不要为刷新数据删除 staging 数据。
5. `docs/mgt656/technical.md` 已补充假数据说明、Render 环境变量要求和 PostgreSQL staging 检查清单。
6. 后续验证记录：GitHub Actions 使用 PostgreSQL 16 跑完 156 项 Django 测试，覆盖并发注册和即时匹配；staging/production 验收记录见 Sprint 4 报告。

## 命令

```sh
python manage.py seed                 # 账号 + 假数据，可重复运行
python manage.py run_drop             # 运行即将到来的那一期配对
python manage.py tag_answers          # 给还没打标签的回答补标签
python manage.py eval_tagging         # 用真实模型跑标签评测集
python manage.py export_matches 2026-12-02   # 按约定的 matches_output.csv 表头导出（后端私有数据）
```
