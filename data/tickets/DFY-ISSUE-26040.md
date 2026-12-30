---
ticket_id: DFY-ISSUE-26040
title: When deploying Dify locally on a server using Docker Compose and integrating
  it with our system (DingTalk), how can I know which question is asked by which user?
  That is, regarding user permissions, what specific steps should I take?
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/26040
topic: deployment
status: closed
state_reason: completed
labels:
- 🙋‍♂️ question
created_at: '2025-09-22T07:52:56Z'
closed_at: '2025-09-28T14:16:52Z'
comments_total: 29
human_comments_total: 16
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2025-09-28T08:03:03Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# When deploying Dify locally on a server using Docker Compose and integrating it with our system (DingTalk), how can I know which question is asked by which user? That is, regarding user permissions, what specific steps should I take?

> 脱敏历史工单 · `DFY-ISSUE-26040` · 主题 `deployment` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-26040` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/26040> |
| topic | `deployment` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🙋‍♂️ question` |
| created_at | `2025-09-22T07:52:56Z` |
| closed_at | `2025-09-28T14:16:52Z` |
| comments_total | 29 |
| human_comments_total | 16 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2025-09-28T08:03:03Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.12

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

When deploying Dify locally on a server using Docker Compose and integrating it with our system (DingTalk), how can I know which question is asked by which user? That is, regarding user permissions, what specific steps should I take?

### ✔️ Expected Behavior

When deploying Dify locally on a server using Docker Compose and integrating it with our system (DingTalk), how can I know which question is asked by which user? That is, regarding user permissions, what specific steps should I take?

### ❌ Actual Behavior

When deploying Dify locally on a server using Docker Compose and integrating it with our system (DingTalk), how can I know which question is asked by which user? That is, regarding user permissions, what specific steps should I take?

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2025-09-28T08:03:03Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> https://discord.com/channels/1082486657678311454/1226023265584021534/1409451872644890665
>
> Not long ago, I tried modifying the passport.py file and the corresponding frontend files to solve the issue of passing end_user. When accessing the chat interface, I changed all users' sessionid to the username for my single sign-on (SSO), which allows (users) to be identified. For details, see the link: the issue translated into English.  you can try it @用户

## 评论（展示 10 / 人工评论 16 / 全部 29，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-09-22T08:04:35Z`

[@用户](https://go.dosu.dev/dosubot).
Specifically, how should it be operated? Is there a detailed step-by-step description

### 评论 2

- 作者角色：`community`
- 时间：`2025-09-23T01:24:56Z`

The above is the Dify source code that needs to be modified during the DingTalk integration. The source file is /account_service.py. Please help me explain in detail which field is the ID that DingTalk can send.
  @用户
    def link_account_integrate(provider: str, open_id: str, account: Account):
        """Link account integrate"""
        try:
            # Query whether there is an existing binding record for the same provider
            account_integrate: AccountIntegrate | None = (
                db.session.query(AccountIntegrate).filter_by(account_id=account.id, provider=provider).first()
            )

            if account_integrate:
                # If it exists, update the record
                account_integrate.open_id = open_id
                account_integrate.encrypted_token = ""  # todo
                account_integrate.updated_at = naive_utc_now()
            else:
                # If it does not exist, create a new record
                account_integrate = AccountIntegrate(
                    account_id=account.id, provider=provider, open_id=open_id, encrypted_token=""
                )
                db.session.add(account_integrate)

            db.session.commit()
            logger.info("Account %s linked %s account %s.", account.id, provider, open_id)
        except Exception as e:
            logger.exception("Failed to link %s account %s to Account %s", provider, open_id, account.id)
            raise LinkAccountIntegrateError("Failed to link account.") from e

[@用户](https://go.dosu.dev/dosubot).

### 评论 3

- 作者角色：`community`
- 时间：`2025-09-23T02:14:21Z`

Here’s the English translation of your sentence:

**"Each conversation in the conversations table has a `from_end_user_id` field, which links to `end_users.id`. Could you explain in detail what this field means? Is it the user identifier, like DingTalk?"**[@用户](https://go.dosu.dev/dosubot).

### 评论 4

- 作者角色：`community`
- 时间：`2025-09-23T02:19:25Z`

Is my understanding correct? For example, each conversation in the conversations table has a from_end_user_id field, which links to end_users.id. I just want to know who initiated the conversation. I tested it and found an issue: the from_end_user_id seems to be a user identifier. If the same DingTalk user asks questions at different times and creates new conversations, the from_end_user_id remains the same. Can this from_end_user_id be directly mapped to the DingTalk user ID? Which line of code in api/services/account_service.py can achieve this mapping? Specifically, which field corresponds to the from_end_user_id field in the final conversations table? Is it one of the fields in the following code? Please point out the exact field name.

def link_account_integrate(provider: str, open_id: str, account: Account):
        """Link account integrate"""
        try:
            # Query whether there is an existing binding record for the same provider
            account_integrate: AccountIntegrate | None = (
                db.session.query(AccountIntegrate).filter_by(account_id=account.id, provider=provider).first()
            )

            if account_integrate:
                # If it exists, update the record
                account_integrate.open_id = open_id
                account_integrate.encrypted_token = ""  # todo
                account_integrate.updated_at = naive_utc_now()
            else:
                # If it does not exist, create a new record
                account_integrate = AccountIntegrate(
                    account_id=account.id, provider=provider, open_id=open_id, encrypted_token=""
                )
                db.session.add(account_integrate)

            db.session.commit()
            logger.info("Account %s linked %s account %s.", account.id, provider, open_id)
        except Exception as e:
            logger.exception("Failed to link %s account %s to Account %s", provider, open_id, account.id)
            raise LinkAccountIntegrateError("Failed to link account.") from e

### 评论 5

- 作者角色：`community`
- 时间：`2025-09-23T02:20:35Z`

Is my understanding correct? For example, each conversation in the conversations table has a from_end_user_id field, which links to end_users.id. I just want to know who initiated the conversation. I tested it and found an issue: the from_end_user_id seems to be a user identifier. If the same DingTalk user asks questions at different times and creates new conversations, the from_end_user_id remains the same. Can this from_end_user_id be directly mapped to the DingTalk user ID? Which line of code in api/services/account_service.py can achieve this mapping? Specifically, which field corresponds to the from_end_user_id field in the final conversations table? Is it one of the fields in the following code? Please point out the exact field name.

def link_account_integrate(provider: str, open_id: str, account: Account):
"""Link account integrate"""
try:
# Query whether there is an existing binding record for the same provider
account_integrate: AccountIntegrate | None = (
db.session.query(AccountIntegrate).filter_by(account_id=account.id, provider=provider).first()
)

        if account_integrate:
            # If it exists, update the record
            account_integrate.open_id = open_id
            account_integrate.encrypted_token = ""  # todo
            account_integrate.updated_at = naive_utc_now()
        else:
            # If it does not exist, create a new record
            account_integrate = AccountIntegrate(
                account_id=account.id, provider=provider, open_id=open_id, encrypted_token=""
            )
            db.session.add(account_integrate)

        db.session.commit()
        logger.info("Account %s linked %s account %s.", account.id, provider, open_id)
    except Exception as e:
        logger.exception("Failed to link %s account %s to Account %s", provider, open_id, account.id)
        raise LinkAccountIntegrateError("Failed to link account.") from e[@用户](https://go.dosu.dev/dosubot).

### 评论 6

- 作者角色：`community`
- 时间：`2025-09-23T02:25:48Z`

Here’s the English translation of your sentence:

**"Dify will handle the mapping internally by creating/updating `end_users`. Which part of the code should I modify to achieve this? Please provide detailed steps and the corresponding Dify source files, preferably down to the exact lines."**[@用户](https://go.dosu.dev/dosubot).

### 评论 7

- 作者角色：`community`
- 时间：`2025-09-23T02:38:38Z`

**"Could you provide a specific example to explain this, including the complete code operation?"**[@用户](https://go.dosu.dev/dosubot).

### 评论 8

- 作者角色：`community`
- 时间：`2025-09-23T02:58:13Z`

def create_or_update_end_user_for_user_id(app_model: App, user_id: str | None = None) -> EndUser:
    """
    Create or update session terminal based on user ID.
    """
    if not user_id:
        user_id = DefaultEndUserSessionID.DEFAULT_SESSION_ID.value

    with Session(db.engine, expire_on_commit=False) as session:
        end_user = (
            session.query(EndUser)
            .where(
                EndUser.tenant_id == app_model.tenant_id,
                EndUser.app_id == app_model.id,
                EndUser.session_id == user_id,
                EndUser.type == "service_api",
            )
            .first()
        )

        if end_user is None:
            end_user = EndUser(
                tenant_id=app_model.tenant_id,
                app_id=app_model.id,
                type="service_api",
                is_anonymous=user_id == DefaultEndUserSessionID.DEFAULT_SESSION_ID.value,
                session_id=user_id,
            )
            session.add(end_user)
            session.commit()

    return end_user

**"What do the `app_model: App, user_id: str | None = None` parameters in the above code mean?"**[@用户](https://go.dosu.dev/dosubot).

### 评论 9

- 作者角色：`community`
- 时间：`2025-09-23T03:04:14Z`

def create_or_update_end_user_for_user_id(app_model: App, user_id: str | None = None) -> EndUser:
    """
    Create or update session terminal based on user ID.
    """
    if not user_id:
        user_id = DefaultEndUserSessionID.DEFAULT_SESSION_ID.value

    with Session(db.engine, expire_on_commit=False) as session:
        end_user = (
            session.query(EndUser)
            .where(
                EndUser.tenant_id == app_model.tenant_id,
                EndUser.app_id == app_model.id,
                EndUser.session_id == user_id,
                EndUser.type == "service_api",
            )
            .first()
        )

        if end_user is None:
            end_user = EndUser(
                tenant_id=app_model.tenant_id,
                app_id=app_model.id,
                type="service_api",
                is_anonymous=user_id == DefaultEndUserSessionID.DEFAULT_SESSION_ID.value,
                session_id=user_id,
            )
            session.add(end_user)
            session.commit()

    return end_user
Which table and which field in the database does the user_id parameter in the above code correspond to?[@用户](https://go.dosu.dev/dosubot).

### 评论 10

- 作者角色：`community`
- 时间：`2025-09-28T08:03:03Z`

https://discord.com/channels/1082486657678311454/1226023265584021534/1409451872644890665

Not long ago, I tried modifying the passport.py file and the corresponding frontend files to solve the issue of passing end_user. When accessing the chat interface, I changed all users' sessionid to the username for my single sign-on (SSO), which allows (users) to be identified. For details, see the link: the issue translated into English.  you can try it @用户
