---
ticket_id: DFY-ISSUE-5769
title: I can't reach localhost/install after deploying the docker
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/5769
topic: deployment
status: closed
state_reason: completed
labels:
- 🐞 bug
created_at: '2024-06-30T06:40:33Z'
closed_at: '2024-06-30T12:18:54Z'
comments_total: 42
human_comments_total: 41
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2024-06-30T12:28:18Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# I can't reach localhost/install after deploying the docker

> 脱敏历史工单 · `DFY-ISSUE-5769` · 主题 `deployment` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-5769` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/5769> |
| topic | `deployment` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug` |
| created_at | `2024-06-30T06:40:33Z` |
| closed_at | `2024-06-30T12:18:54Z` |
| comments_total | 42 |
| human_comments_total | 41 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2024-06-30T12:28:18Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

0.6.12

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

After "docker compose up -d", I saw:
[+] Running 10/10
✔ Network docker_ssrf_proxy_network Created
✔ Network docker_default Created
✔ Container docker-redis-1 Started
✔ Container docker-db-1 Started
✔ Container docker-sandbox-1 Started
✔ Container docker-ssrf_proxy-1 Started
✔ Container docker-web-1 Started
✔ Container docker-worker-1 Started
✔ Container docker-api-1 Started
✔ Container docker-nginx-1 Started

### ✔️ Expected Behavior

I should open http://localhost/install, right?

### ❌ Actual Behavior

But when I wanted to access http://localhost/install, I failed

[图片]

error.log [附件]

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2024-06-30T12:28:18Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> Thanks!
> It's OK now!

## 评论（展示 10 / 人工评论 41 / 全部 42，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2024-06-30T06:41:48Z`

Others:
1.This is the first time I ran Dify, so I didn't change anything.
2.I tried to search issues like "/docker-entrypoint.sh: not found" "localhost", but I didn't find solution,
3.I downloaded the whole repo but not only docker-compose.yaml.
4.I've pulled the latest code.
5.I've created a discussion(https://github.com/langgenius/dify/discussions/5746), but no reply, so sorry but I created an issue...

### 评论 2

- 作者角色：`community`
- 时间：`2024-06-30T07:00:34Z`

Hi,

I am facing the same issue, initially all containers started but 2 of them are in restarting mode Nginx and SSRF
I followed the same step, everything, seems something going wrong with the script

[图片]

[图片]

### 评论 3

- 作者角色：`community`
- 时间：`2024-06-30T10:50:07Z`

Hey @用户 @用户 , can you help me out by replacing these two lines in the docker-compose.yaml with the following commands?

https://github.com/langgenius/dify/blob/eab0ac3a13bea3a2f952fa42eccf2a12cd3e2508/docker/docker-compose.yaml#L366
https://github.com/langgenius/dify/blob/eab0ac3a13bea3a2f952fa42eccf2a12cd3e2508/docker/docker-compose.yaml#L389

entrypoint: ["sh", "-c", "sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]

### 评论 4

- 作者角色：`community`
- 时间：`2024-06-30T10:50:39Z`

> Hey @用户 @用户 , can you help me out by replacing these two lines in the docker-compose.yaml with the following commands?
> 
> https://github.com/langgenius/dify/blob/eab0ac3a13bea3a2f952fa42eccf2a12cd3e2508/docker/docker-compose.yaml#L366
> 
> 
> https://github.com/langgenius/dify/blob/eab0ac3a13bea3a2f952fa42eccf2a12cd3e2508/docker/docker-compose.yaml#L389
> 
> entrypoint: ["sh", "-c", "sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]

Sure

### 评论 5

- 作者角色：`community`
- 时间：`2024-06-30T10:53:46Z`

> Hey @用户 @用户 , can you help me out by replacing these two lines in the docker-compose.yaml with the following commands?
> 
> https://github.com/langgenius/dify/blob/eab0ac3a13bea3a2f952fa42eccf2a12cd3e2508/docker/docker-compose.yaml#L366
> 
> 
> https://github.com/langgenius/dify/blob/eab0ac3a13bea3a2f952fa42eccf2a12cd3e2508/docker/docker-compose.yaml#L389
> 
> entrypoint: ["sh", "-c", "sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]

docker compose down

Replace these two lines and save

Docker compose up -d

same error, issue with two containers

### 评论 6

- 作者角色：`community`
- 时间：`2024-06-30T11:17:41Z`

@用户 Maybe the mounted files can't be modified, so I'll try changing the entrypoint script to make the script writable. 

```
  ssrf_proxy:
    image: ubuntu/squid:latest
    restart: always
    volumes:
      - ./ssrf_proxy/squid.conf.template:/etc/squid/squid.conf.template
      - ./ssrf_proxy/docker-entrypoint.sh:/docker-entrypoint-mount.sh
    entrypoint: ["sh", "-c", "cp /docker-entrypoint-mount.sh /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]
    environment:
      # pls clearly modify the squid env vars to fit your network environment.
      HTTP_PORT: ${SSRF_HTTP_PORT:-3128}
      COREDUMP_DIR: ${COREDUMP_DIR:-/var/spool/squid}
      REVERSE_PROXY_PORT: ${REVERSE_PROXY_PORT:-8194}
      SANDBOX_HOST: ${SANDBOX_HOST:-sandbox}
      SANDBOX_PORT: ${SANDBOX_PORT:-8194}
    networks:
      - ssrf_proxy_network
      - default
```

1. Changed the target of the second line in volumes to docker-entrypoint-mount.sh 
   ```
   - ./ssrf_proxy/docker-entrypoint.sh:/docker-entrypoint-mount.sh
   ```
2. Modded the entrypoint command
   ```
   entrypoint: ["sh", "-c", "cp /docker-entrypoint-mount.sh /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]
   ```

### 评论 7

- 作者角色：`community`
- 时间：`2024-06-30T11:27:03Z`

> @用户 Maybe the mounted files can't be modified, so I'll try changing the entrypoint script to make the script writable.
> 
> ```
>   ssrf_proxy:
>     image: ubuntu/squid:latest
>     restart: always
>     volumes:
>       - ./ssrf_proxy/squid.conf.template:/etc/squid/squid.conf.template
>       - ./ssrf_proxy/docker-entrypoint.sh:/docker-entrypoint-mount.sh
>     entrypoint: ["sh", "-c", "cp /docker-entrypoint-mount.sh /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]
>     environment:
>       # pls clearly modify the squid env vars to fit your network environment.
>       HTTP_PORT: ${SSRF_HTTP_PORT:-3128}
>       COREDUMP_DIR: ${COREDUMP_DIR:-/var/spool/squid}
>       REVERSE_PROXY_PORT: ${REVERSE_PROXY_PORT:-8194}
>       SANDBOX_HOST: ${SANDBOX_HOST:-sandbox}
>       SANDBOX_PORT: ${SANDBOX_PORT:-8194}
>     networks:
>       - ssrf_proxy_network
>       - default
> ```
> 
> 1. Changed the target of the second line in volumes to docker-entrypoint-mount.sh
>    ```
>    - ./ssrf_proxy/docker-entrypoint.sh:/docker-entrypoint-mount.sh
>    ```
> 2. Modded the entrypoint command
>    ```
>    entrypoint: ["sh", "-c", "cp /docker-entrypoint-mount.sh /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]
>    ```


now one container is left, Nginx which is in restarting mode, ssrf is fixed, 8/9 containers running

[图片]

### 评论 8

- 作者角色：`community`
- 时间：`2024-06-30T11:32:13Z`

> > @用户 Maybe the mounted files can't be modified, so I'll try changing the entrypoint script to make the script writable.
> > ```
> >   ssrf_proxy:
> >     image: ubuntu/squid:latest
> >     restart: always
> >     volumes:
> >       - ./ssrf_proxy/squid.conf.template:/etc/squid/squid.conf.template
> >       - ./ssrf_proxy/docker-entrypoint.sh:/docker-entrypoint-mount.sh
> >     entrypoint: ["sh", "-c", "cp /docker-entrypoint-mount.sh /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]
> >     environment:
> >       # pls clearly modify the squid env vars to fit your network environment.
> >       HTTP_PORT: ${SSRF_HTTP_PORT:-3128}
> >       COREDUMP_DIR: ${COREDUMP_DIR:-/var/spool/squid}
> >       REVERSE_PROXY_PORT: ${REVERSE_PROXY_PORT:-8194}
> >       SANDBOX_HOST: ${SANDBOX_HOST:-sandbox}
> >       SANDBOX_PORT: ${SANDBOX_PORT:-8194}
> >     networks:
> >       - ssrf_proxy_network
> >       - default
> > ```
> > 
> > 
> >     
> >       
> >     
> > 
> >       
> >     
> > 
> >     
> >   
> > 
> > 1. Changed the target of the second line in volumes to docker-entrypoint-mount.sh
> >    ```
> >    - ./ssrf_proxy/docker-entrypoint.sh:/docker-entrypoint-mount.sh
> >    ```
> > 2. Modded the entrypoint command
> >    ```
> >    entrypoint: ["sh", "-c", "cp /docker-entrypoint-mount.sh /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh"]
> >    ```
> 
> now one container is left, Nginx which is in restarting mode, ssrf is fixed, 8/9 containers running
> 
> [图片]

Oh, that's good news! I just updated the config for the ssrf proxy, and let's do the same for `nginx`.

```
    volumes:
      - ./nginx/nginx.conf.template:/etc/nginx/nginx.conf.template
      - ./nginx/proxy.conf.template:/etc/nginx/proxy.conf.template
      - ./nginx/conf.d:/etc/nginx/conf.d
      - ./nginx/docker-entrypoint.sh:/docker-entrypoint-mount.sh
      - ./nginx/ssl:/etc/ssl
    entrypoint: [ "sh", "-c", "cp /docker-entrypoint-mount.sh /docker-entrypoint.sh && sed -i 's/\r$//' /docker-entrypoint.sh && chmod +x /docker-entrypoint.sh && /docker-entrypoint.sh" ]
    
```

### 评论 9

- 作者角色：`community`
- 时间：`2024-06-30T12:20:35Z`

Hi @用户 @用户, I've fixed this issue in #5776. You guys can pull the latest main branch and redeploy to give it a try!

### 评论 10

- 作者角色：`community`
- 时间：`2024-06-30T12:28:18Z`

Thanks!
It's OK now!
