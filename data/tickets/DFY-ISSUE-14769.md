---
ticket_id: DFY-ISSUE-14769
title: 'Error: failed to deploy dify with object storage(obs)'
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/14769
topic: deployment
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2025-03-03T08:21:26Z'
closed_at: '2025-03-07T09:56:17Z'
comments_total: 26
human_comments_total: 15
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2025-03-05T08:43:52Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# Error: failed to deploy dify with object storage(obs)

> 脱敏历史工单 · `DFY-ISSUE-14769` · 主题 `deployment` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-14769` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/14769> |
| topic | `deployment` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2025-03-03T08:21:26Z` |
| closed_at | `2025-03-07T09:56:17Z` |
| comments_total | 26 |
| human_comments_total | 15 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2025-03-05T08:43:52Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.0.0

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

Hello, I want to create  knowledge base with help of dify . and want the  knowledge base stored on object storage(OBS).
I follow this article: https://bbs.huaweicloud.com/blogs/447986
In the article above. The method to modified .env is as follows:

```
# The type of storage to use for storing user files.
# Supported values are `local` and `s3` and `azure-blob` and `google-storage` and `tencent-cos`,
# Default: `local`
STORAGE_TYPE=s3
# S3 Configuration
# Whether to use AWS managed IAM roles for authenticating with the S3 service.
# If set to false, the access key and secret key must be provided.
S3_USE_AWS_MANAGED_IAM=false
# The endpoint of the S3 service.
S3_ENDPOINT=XXX
# The region of the S3 service.
S3_REGION=XXX
# The name of the S3 bucket to use for storing files.
S3_BUCKET_NAME=XXX
# The access key to use for authenticating with the S3 service.
S3_ACCESS_KEY=XXX
# The secret key to use for authenticating with the S3 service.
S3_SECRET_KEY=XXX
#--------- .env content end --------------
And then I install minio on my ubuntu system, and can access from http://127.0.0.1:9090
And then I modify the .env as follows:

------------ .env content start --------------
# The type of storage to use for storing user files.
STORAGE_TYPE=s3

# Apache OpenDAL Configuration
# The configuration for OpenDAL consists of the following format: OPENDAL_<SCHEME_NAME>_<CONFIG_NAME>.
# You can find all the service configurations (CONFIG_NAME) in the repository at: https://github.com/apache/opendal/tree/main/core/src/services.
# Dify will scan configurations starting with OPENDAL_<SCHEME_NAME> and automatically apply them.
# The scheme name for the OpenDAL storage.
OPENDAL_SCHEME=fs
# Configurations for OpenDAL Local File System.
OPENDAL_FS_ROOT=storage

# S3 Configuration
#
S3_ENDPOINT=http://127.0.0.1:9090
S3_REGION=
S3_BUCKET_NAME=difydb
S3_ACCESS_KEY=XJCG7rKb4UFy1CZDBfV
S3_SECRET_KEY=foJKaecE3iOHQtN70cbLfZhn9xMSyPsEGg1V1qm
# Whether to use AWS managed IAM roles for authenticating with the S3 service.
# If set to false, the access key and secret key must be provided.
S3_USE_AWS_MANAGED_IAM=false
```

### ✔️ Expected Behavior

I want the comand : docker-compose up -d  can run sucessfully and can store knowledge base on the objective storage(OBS).

### ❌ Actual Behavior

however, When I run the comand : docker-compose up -d
the messages displayed are as follows:
```
Starting docker_db_1 ...
Starting docker_redis_1 ...
Starting docker_db_1              ... done
Starting docker_redis_1           ... done
Starting docker_web_1             ... done
Recreating docker_plugin_daemon_1 ...
Starting docker_sandbox_1         ... done

ERROR: for docker_plugin_daemon_1  'ContainerConfig'
Starting docker_ssrf_proxy_1      ... done
Recreating docker_worker_1        ...

Starting docker_weaviate_1        ... done

ERROR: for docker_worker_1  'ContainerConfig'

ERROR: for plugin_daemon  'ContainerConfig'

ERROR: for api  'ContainerConfig'

ERROR: for worker  'ContainerConfig'
Traceback (most recent call last):
  File "/usr/bin/docker-compose", line 33, in <module>
    sys.exit(load_entry_point('docker-compose==1.29.2', 'console_scripts', 'docker-compose')())
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/cli/main.py", line 81, in main
    command_func()
  File "/usr/lib/python3/dist-packages/compose/cli/main.py", line 203, in perform_command
    handler(command, command_options)
  File "/usr/lib/python3/dist-packages/compose/metrics/decorator.py", line 18, in wrapper
    result = fn(*args, **kwargs)
             ^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/cli/main.py", line 1184, in up
    to_attach = up(False)
                ^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/cli/main.py", line 1164, in up
    return self.project.up(
           ^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/project.py", line 697, in up
    results, errors = parallel.parallel_execute(
                      ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/parallel.py", line 108, in parallel_execute
    raise error_to_reraise
  File "/usr/lib/python3/dist-packages/compose/parallel.py", line 206, in producer
    result = func(obj)
             ^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/project.py", line 679, in do
    return service.execute_convergence_plan(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 579, in execute_convergence_plan
    return self._execute_convergence_recreate(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 499, in _execute_convergence_recreate
    containers, errors = parallel_execute(
                         ^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/parallel.py", line 108, in parallel_execute
    raise error_to_reraise
  File "/usr/lib/python3/dist-packages/compose/parallel.py", line 206, in producer
    result = func(obj)
             ^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 494, in recreate
    return self.recreate_container(
           ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 612, in recreate_container
    new_container = self.create_container(
                    ^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 330, in create_container
    container_options = self._get_container_create_options(
                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 921, in _get_container_create_options
    container_options, override_options = self._build_container_volume_options(
                                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 960, in _build_container_volume_options
    binds, affinity = merge_volume_bindings(
                      ^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 1548, in merge_volume_bindings
    old_volumes, old_mounts = get_container_data_volumes(
                              ^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3/dist-packages/compose/service.py", line 1579, in get_container_data_volumes
    container.image_config['ContainerConfig'].get('Volumes') or {}
    ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^
KeyError: 'ContainerConfig'
```

By the way, when I change the .env to the default one, that is to say ,the copy of .env.exampe
the comand docker-compose up -d  can run sucessfully.
Can anyone help me to solve this problem?
Thanks very much.

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2025-03-05T08:43:52Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Thanks very much for your reply.
> I have made the dify work well.
> Thanks again.
> Best wishes to you.

## 评论（展示 10 / 人工评论 15 / 全部 26，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2025-03-03T08:49:24Z`

Thanks very much for your reply.
I have download the latest version of Docker Compose.
And then run the comand :  docker-compose up -d  again.
At this time, this comand can run sucessfully.
But when I visit it with firefox to url:  http://localhost/datasets/create
There is no content display. Just the little window is show dynamically.
So can you tell me how to solve this problem?
Thanks very much.

### 评论 2

- 作者角色：`community`
- 时间：`2025-03-03T09:05:55Z`

Thanks very much for your reply.
I am using firefox with version 134.0.2  64bit.
And I install the google chrome with version 133.0.6943.141  64bit

[图片]

From the picture ,we can see the web url is still not quiet available.
Can you help me ? Thanks very much

### 评论 3

- 作者角色：`community`
- 时间：`2025-03-04T02:55:41Z`

Thanks very much for your reply and patience.
I have checked and modified the .env  in your opinion.
I have done the steps 1,2,and 3.
And Then I check the file  /data/dify/docker/nginx/conf.d/default.conf
The content is still as follows:

 location /console/api {
      proxy_pass http://api:5001;
      include proxy.conf;
    }

That is to say, the proxy_pass is not changed to the IP address.
Is there anything wrong?
Thanks

### 评论 4

- 作者角色：`community`
- 时间：`2025-03-04T08:43:41Z`

Hello, I have changed the version of dify to version 1.0.0 successfully.
I said it is successful because the content of web page can be diplayed correctly.

In order to use obs to store knowledge base of dify. I install the minio in the ubuntu system, which is also installed dify.
And I can visit minio with the url http://127.0.0.1:9090, and then I create a bucket and a key.

However, when I change the .env file in order to use the obs .The content I have changed is as follows:
######### content begin ###########

[图片]

######### content end ###########

And then I run the command :
docker-compose stop
docker-compose down
docker-compose up -d

The commands above can run successfully.
And then I visit the url webpage,and I can not get the whole content of the webpage
Just as shown below:

In one word. The dify can run sucessfully with the default content of .env .
And It is shown correctly.
When the .env file is changed to use minio, it can run sucessfully but can not be shown correctly.
Can you help me to solve this problem?
Thanks very much.

### 评论 5

- 作者角色：`community`
- 时间：`2025-03-04T08:43:51Z`

[图片]

### 评论 6

- 作者角色：`community`
- 时间：`2025-03-04T08:58:44Z`

when I run the comand : docker-compose up
I find there is messages about error, just as  follows:
########## messages  bellow  ########
sandbox-1        | [GIN] 2025/03/04 - 08:56:04 | 404 |         451ns |              :: | GET      "/squid-internal-dynamic/netdb"
worker-1         | 2025-03-04 08:56:05.989 INFO [MainThread] [utils.py:149] - Note: NumExpr detected 32 cores but "NUMEXPR_MAX_THREADS" not set, so enforcing safe limit of 16.
worker-1         | 2025-03-04 08:56:05.989 INFO [MainThread] [utils.py:162] - NumExpr defaulting to 16 threads.
api-1            | 2025-03-04 08:56:06.049 INFO [MainThread] [utils.py:149] - Note: NumExpr detected 32 cores but "NUMEXPR_MAX_THREADS" not set, so enforcing safe limit of 16.
api-1            | 2025-03-04 08:56:06.050 INFO [MainThread] [utils.py:162] - NumExpr defaulting to 16 threads.
worker-1         | 2025-03-04 08:56:29.193 INFO [MainThread] [aws_s3_storage.py:27] - Using ak and sk for S3
api-1            | 2025-03-04 08:56:29.238 INFO [MainThread] [aws_s3_storage.py:27] - Using ak and sk for S3
worker-1         | Traceback (most recent call last):
worker-1         |   File "/app/api/.venv/bin/flask", line 8, in <module>
worker-1         |     sys.exit(main())
worker-1         |              ^^^^^^
worker-1         |   File "/app/api/.venv/lib/python3.12/site-packages/flask/cli.py", line 1129, in main
worker-1         |     cli.main()
worker-1         |   File "/app/api/.venv/lib/python3.12/site-packages/click/core.py", line 1082, in main
worker-1         |     rv = self.invoke(ctx)
worker-1         |          ^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/.venv/lib/python3.12/site-packages/click/core.py", line 1691, in invoke
worker-1         |     cmd_name, cmd, args = self.resolve_command(ctx, args)
worker-1         |                           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/.venv/lib/python3.12/site-packages/click/core.py", line 1738, in resolve_command
worker-1         |     cmd = self.get_command(ctx, cmd_name)
worker-1         |           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/.venv/lib/python3.12/site-packages/flask/cli.py", line 631, in get_command
worker-1         |     app = info.load_app()
worker-1         |           ^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/.venv/lib/python3.12/site-packages/flask/cli.py", line 349, in load_app
worker-1         |     app = locate_app(import_name, name)
worker-1         |           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
worker-1         |   File "/app/api/.venv/lib/python3.12/site-packages/flask/cli.py", line 245, in locate_app
worker-1         |     __import__(module_name)
worker-1         |   File "/app/api/app.py", line 37, in <module>
worker-1         |     app = create_app()
worker-1         |           ^^^^^^^^^^^^
worker-1         |   File "/app/api/app_factory.py", line 32, in create_app
worker-1         |     initialize_extensions(app)
worker-1
...[已截断]

### 评论 7

- 作者角色：`community`
- 时间：`2025-03-04T09:22:51Z`

Thanks for your reply so quickly again.
I change the value of S3_ENDPOINT to remote url  https://.....
and I find it work well and the web page can be displayed correctly.
But There is a new problem as follows:
I want to set the value of  Model Privider such as ollama.
And I click the install button of ollama .But it failed to install.
Is there any method to download at first and install from local dir?
How and where to download the plugins such as ollama ?
Thanks very much.

### 评论 8

- 作者角色：`community`
- 时间：`2025-03-04T11:33:01Z`

Thanks very much for your help.
I find that it works now.
I upload some pdf files to create a new kenowledge base. And I can see the pdf files are stored in the obs.
However, the vector content whic are parsed from the pdf files is stored in local dir not in the obs?
How to store the vector content into the obs?
Thanks again.

### 评论 9

- 作者角色：`community`
- 时间：`2025-03-04T12:22:28Z`

I do not use StorageType.HUAWEI_OBS or StorageType.BAIDU_OBS at all.
I use another obs named iharbor. It is Compatible with S3 protocal.
And the related content  in .env file is as follows:

    STORAGE_TYPE=s3
    S3_ENDPOINT=http://127.0.0.1:9090
    S3_BUCKET_NAME=<your-bucket-name>
    S3_ACCESS_KEY=<your-access-key>
    S3_SECRET_KEY=<your-secret-key>
    S3_USE_AWS_MANAGED_IAM=false

In this example, can we store vector content into object storage(obs)? And how to modify the .env file?
Thanks a lot.

### 评论 10

- 作者角色：`community`
- 时间：`2025-03-05T08:43:52Z`

Thanks very much for your reply.
I have made the dify work well.
Thanks again.
Best wishes to you.
