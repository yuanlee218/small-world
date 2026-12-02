# 问卷 v2：Olivia 前端完成项 / Hugo 后端对接

## 已定的产品与前端规则

- 7 道题，可任选，至少回答 2 道，每条最多 200 个字符；每题单独私密开关。题目用稳定的 `question_key` 标识，调整措辞不改数据库结构。
- **学院 / School** 下拉，不按 MBA/MAM 项目分。选项根据 [Yale 官方学院列表](https://www.yale.edu/yale-board-trustees/governance-history/laws)核对，代码在 `accounts/questionnaire.py:SCHOOL_CHOICES`。后台保存稳定 code，例如 `management`、`law`，不是显示文案。默认单选；双学位同学选主要学院。
- 毕业年份单选。当前默认 2025–2030；可通过后端配置覆盖。比对学院和毕业年份，用于跨学院/年级加分。
- 已认识同学填 Yale 邮箱，每行一个，接受 `yale.edu` 和其子域名；大小写统一、去重、拒绝自己的邮箱，最多 50 人。表单不查账号是否存在，不向用户泄露注册名单。
- 新私密规则：允许用于标签生成和辅助打分，不能向其他学生展示，不能用于谜面或揭晓。每对必须有至少一个公开共同兴趣。全部私密的回答也能保存，但页面说明这种资料不能形成合格配对。
- 新含义在问卷旁明确说明，也提示 AI 会处理回答。原有私密回答不因部署/迁移自动改为可参与匹配；须在新说明下由用户主动保存后，由后端记录 v2 同意版本。
- 每周自愿报名、统一发布时间、没有用户资料浏览入口。保存问卷不等于报名。
- 本次不增加注册/密码管理；沿用团队提供的账号。配对展示名沿用账号姓名（有 `first_name` 时使用它，否则 username）；后端可提供单独安全展示名，暂不增加昵称字段。

## Olivia 已完成

- `accounts/questionnaire.py`：不绑定数据库模型的 Django Form；问题、学院和年份选项可配置。服务端校验至少 2 条、200 字符、必选下拉、Yale 邮箱格式及去重。
- `smallworld/templates/questionnaire.html` / `questionnaire.js`：The Index 风格问卷、每题隐私说明、实时字数/完成数量、错误汇总和保留输入。JavaScript 是增强功能，服务端校验始终有效。
- `accounts/questionnaire_views.py`：真实后端适配入口和开发预览，未配置后端时正式问卷回到原单题页面。预览不会保存，也不会改现有资料。
- 已启用后端时 Dashboard 显示多题完成数量和“编辑问卷”入口。原 Dashboard 的过期单题 POST 不会被写入新多题数据。
- `accounts/test_questionnaire.py`：表单校验、独立隐私、邮箱、可变题库、预览不落库、登录/生产边界、后端 load/save 对接及旧页面回退测试。

## Hugo 还需要完成

1. 新增/迁移多题答案存储、学院、毕业年份、已认识同学排除记录。**保留旧 500 字回答原文，不静默截到 200**；可映射到 `niche_topic`，让用户编辑并补足第二题。原私密状态和旧隐私约定继续保留，直到用户按新规则保存。
2. 在 `backend.load(user)` 返回本页要求的数据；所有 ID 从登录用户推导。
3. 在 `backend.save(user, payload)` 事务中保存全部题目、学院/年份和排除列表，并记录隐私政策版本。空文本表示清空该题；不要因 JSON 里有空项而忽略删除请求。未知题目键/非法字段须拒绝。显示题库之外的历史回答保留且不参与匹配，除非另有明确迁移规则。
4. 邮箱在服务端解析为学校账号对应的 user ID（处理邮箱别名，不能拿邮箱直接当主键）。未识别的地址可作为不公开的待解析排除记录保留；不得静默丢弃。已解析的任一方向排除都必须生效。空列表表示用户清空当前排除名单，整体替换须在同一事务完成。
5. 新评分只允许私密共同兴趣加分；配对资格、hint 和 reveal 必须依赖至少一个仍然公开的共同标签。公开转私密或答案修改时，失效相关标签缓存/旧谜面，重新验证未揭晓配对。新旧政策按用户实际同意版本执行。
6. 接受/跳过/见面确认仍由 Part 3 落库；给配对卡传真实状态和 action_url。不要把私密答案/标签或未揭晓标签 ID 发给前端。
7. 接好后配置 `SMALL_WORLD_QUESTIONNAIRE_BACKEND` 并声明正确隐私版本，才会正式启用新版；不要仅为了显示页面而伪造该声明。

## 最小适配接口（字段名已提议，Hugo 可映射自己的模型字段）

```python
class QuestionnaireBackend:
    privacy_policy = "private_matching_public_reveal_v2"

    def load(self, user):
        return {
            "school": "management",  # stable code, see SCHOOL_CHOICES
            "class_year": "2027",
            "known_classmates": ["classmate@yale.edu"],
            "answers": [
                {"question_key": "niche_topic", "text": "Vintage film cameras", "is_private": False},
                {"question_key": "collect", "text": "Japanese jazz records", "is_private": True},
            ],
        }

    def save(self, user, payload):
        # Hugo: atomic transaction + model validation + privacy version recording.
        # Must raise ValueError for expected validation failure; rollback all changes.
        # Return only once all writes commit. Do not use the test DemoBackend in production.
        ...
```

```python
# settings.py, only after real persistence and v2 matching rules work:
SMALL_WORLD_QUESTIONNAIRE_BACKEND = "accounts.your_module.QuestionnaireBackend"
# Optional: backend-supplied choices and questions.
# SMALL_WORLD_SCHOOL_CHOICES = [("management", "School of Management"), ...]
# SMALL_WORLD_CLASS_YEAR_CHOICES = [("2027", "2027"), ...]
# SMALL_WORLD_QUESTIONS = [("niche_topic", "Question text…", "Placeholder"), ...]
```

`save` receives all currently displayed questions (including blanks), `school`, `class_year`, `known_classmates` (normalized email array) and `privacy_policy: private_matching_public_reveal_v2`. It receives **no client-provided user ID**. `load` returns the same business fields, without needing a policy key. Displayed question keys must be unique and stable; configure at least two questions. New wording/count should not require a schema migration. The selected school/year and question bank must be identical in backend validation and the rendered form. Settings are Python-side trusted configuration, never browser-supplied.

Normal POST field names: `school`, `class_year`, `known_classmates`, `answer_<question_key>`, `private_<question_key>`, plus Django CSRF token. The adapter translates these to a model-independent payload. Existing backend code can keep its own storage names.

## V2 dataset delta for Part 1

Only use [templates](templates) after the multi-answer backend/policy is active. V1 remains valid for the first backend push and still excludes private answers entirely. Do not reinterpret previously exported v1 private data under v2.

- `students_v2.csv`: replaces `students.csv`, adds `school` and `class_year`.
- `interest_answers_v2.csv`: replaces `interest_answers.csv`, adds `question_key` and `privacy_policy_version`; multiple answer IDs per student allowed, unique `(student_id, question_key)`.
- `known_classmate_emails_v2.csv`: private exclusion input; Hugo resolves to the user-ID exclusion table before matching. It is not a public roster.
- Existing `answer_tags.csv` continues to link tags to an **answer ID**, not just a user. An answer's privacy is read from its source answer/version.
- `matches_output.shared_tag_id` must be supported by **public** answers on both sides. Private overlapping tags are scoring-only and must never be selected as the revealed tag or hint source.

## Local preview / integration verification

Log into a local dev account and open `/dev/questionnaire/` with `DJANGO_DEBUG=1`. POST validates but explicitly reports that nothing was saved. In production that preview is 404. `/questionnaire/` requires a configured real adapter; otherwise it keeps the legacy flow available.

Before calling this shipped: Hugo's adapter must round-trip edits/clears/private flags and exclusions in the real database, preserve legacy data, and enforce v2 matching rules. Then deploy to staging, test with two accounts and check all-private/no-eligible-match, private/public tag overlap, email exclusions, accepted/meeting states and unauthorized access.

验证记录（2026-12-01）：26 项 Django 测试中 25 项通过，1 项 PostgreSQL 专用并发测试在 SQLite 下跳过；静态资源收集成功。浏览器检查了只答一题的错误、填写两题成功、独立私密开关、学院/年份选择保持、390px 手机无横向溢出和桌面/手机的字段排版。适配器的 load/save 使用测试替身验证，**不是 Hugo 的真实数据库实现**。未做 staging 新问卷验收。
