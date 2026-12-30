---
ticket_id: DFY-ISSUE-34173
title: http request [Errno -2] Name or service not known
source_type: github_issue
source_url: https://github.com/langgenius/dify/issues/34173
topic: workflow
status: closed
state_reason: completed
labels:
- 🐞 bug
- 🤔 cant-reproduce
created_at: '2026-03-27T02:36:52Z'
closed_at: '2026-04-10T03:50:57Z'
comments_total: 27
human_comments_total: 16
comments_included: 10
comments_truncated: true
resolution_type: community_comment
resolution_created_at: '2026-07-13T03:03:18Z'
suggested_acl_groups:
- agent
- admin
fetched_at: '2026-12-25T04:47:50+00:00'
---

# http request [Errno -2] Name or service not known

> 脱敏历史工单 · `DFY-ISSUE-34173` · 主题 `workflow` · 状态 `closed` · 可见角色 `agent`、`admin`

## 元数据

| 字段 | 值 |
|---|---|
| ticket_id | `DFY-ISSUE-34173` |
| source_type | `github_issue` |
| source_url | <https://github.com/langgenius/dify/issues/34173> |
| topic | `workflow` |
| status | `closed` |
| state_reason | `completed` |
| labels | `🐞 bug`、`🤔 cant-reproduce` |
| created_at | `2026-03-27T02:36:52Z` |
| closed_at | `2026-04-10T03:50:57Z` |
| comments_total | 27 |
| human_comments_total | 16 |
| comments_included | 10 |
| comments_truncated | `true` |
| resolution_type | `community_comment` |
| resolution_created_at | `2026-07-13T03:03:18Z` |
| suggested_acl_groups | `agent`、`admin` |
| fetched_at | `2026-12-25T04:47:50+00:00` |

## 问题描述

### Dify version

1.13.3

### Cloud or Self Hosted

Self Hosted (Docker)

### Steps to reproduce

1.9.0->1.13.3

http  request
[Errno -2] Name or service not known

[图片]

### ✔️ Expected Behavior

success!

### ❌ Actual Behavior

[Errno -2] Name or service not known

## 处理结论

- 结论类型：`community_comment`
- 结论时间：`2026-07-13T03:03:18Z`
- 建议可见角色：`agent`、`admin`

**结论摘录**：

> ```
> acl allow_private dst 192.168.66.2
> http_access allow allow_private
> ```
>
> [图片]
>
> dosubot ai are all nonsense; they can't solve any problems.

## 评论（展示 10 / 人工评论 16 / 全部 27，已截断）

### 评论 1

- 作者角色：`community`
- 时间：`2026-03-27T02:49:45Z`

@用户

It's still not working. I added the DNS

[图片]

### 评论 2

- 作者角色：`community`
- 时间：`2026-03-27T02:51:19Z`

[图片]

[图片]

### 评论 3

- 作者角色：`community`
- 时间：`2026-03-27T03:38:47Z`

@用户

[图片]

Why is the squid service unable to start and keeps restarting

### 评论 4

- 作者角色：`community`
- 时间：`2026-03-27T03:46:41Z`

@用户
squid  not running

ssrf_proxy:
  cap_add:
    - SYS_PTRACE
    - NET_ADMIN
  security_opt:
    - seccomp=unconfined

[图片]

### 评论 5

- 作者角色：`community`
- 时间：`2026-03-27T03:49:06Z`

@用户

[root@用户 docker]# docker logs $(docker ps -aqf "name=ssrf_proxy") --tail 50
2026/03/27 03:47:35| With 65536 file descriptors available
2026/03/27 03:47:35| Initializing IP Cache...
2026/03/27 03:47:35| DNS IPv6 socket created at [::], FD 7ting)   6
2026/03/27 03:47:35| DNS IPv4 socket created at 0.0.0.0, FD 8
2026/03/27 03:47:35| Adding nameserver 8.8.8.8 from squid.conf        5
2026/03/27 03:47:35| Adding nameserver 8.8.4.4 from squid.conf
2026/03/27 03:47:35| Logfile: opening log daemon:/var/log/squid/access.log
2026/03/27 03:47:35| Logfile Daemon: opening log /var/log/squid/access.log
2026/03/27 03:47:35| Local cache digest enabled; rebuild/rewrite every 3600/3600 sec
2026/03/27 03:47:35| Store logging disabled
2026/03/27 03:47:35| Swap maxSize 0 + 262144 KB, estimated 20164 objects
2026/03/27 03:47:35| Target number of buckets: 1008
2026/03/27 03:47:35| Using 8192 Store buckets
2026/03/27 03:47:35| Max Mem  size: 262144 KB
2026/03/27 03:47:35| Max Swap size: 0 KB
2026/03/27 03:47:35| Using Least Load store dir selection
2026/03/27 03:47:35| Set Current Directory to /var/spool/squid
2026/03/27 03:47:36| Finished loading MIME types and icons.
2026/03/27 03:47:36| HTCP Disabled.
2026/03/27 03:47:36| Pinger socket opened on FD 14
2026/03/27 03:47:36| Squid plugin modules loaded: 0
2026/03/27 03:47:36| Adaptation support is off.ting)
2026/03/27 03:47:36| Accepting HTTP Socket connections at conn3 local=[::]:3128 remote=[::] FD 11 flags=9
    listening port: 3128 second a
2026/03/27 03:47:36| Accepting reverse-proxy HTTP Socket connections at conn5 local=[::]:8194 remote=[::] FD 12 flags=9
    listening port: 8194
fopen: Permission denied
2026/03/27 03:47:36 pinger| Initialising ICMP pinger ...ting)
2026/03/27 03:47:36 pinger| Open  icmp_sock: (1) Operation not permitted
2026/03/27 03:47:36 pinger| ERROR: Unable to start ICMP pinger.
2026/03/27 03:47:36 pinger| Open  icmp_sock: (1) Operation not permitted
2026/03/27 03:47:36 pinger| ERROR: Unable to start ICMPv6 pinger.
2026/03/27 03:47:36 pinger| FATAL: Unable to open any ICMP sockets.
2026/03/27 03:47:36| Configuring Parent sandbox
2026/03/27 03:47:36| WARNING: DNS lookup for 'sandbox' failed!
2026/03/27 03:47:36| ERROR: logfileHandleWrite: daemon:/var/log/squid/access.log: error writing ((32) Broken pipe)
2026/03/27 03:47:36| Closing HTTP(S) port [::]:3128
    listening port: 3128
2026/03/27 03:47:36| Closing HTTP(S) port [::]:8194
    listening port: 8194
2026/03/27 03:47:36| storeDirWriteCleanLogs: Starting...
2026/03/27 03:47:36|   Finished.  Wrote 0 entries.
2026/03/27 03:47:36|   Took 0.00 seconds (  0.00 entries/sec).
2026/03/27 03:47:36| FATAL: I don't handle this error well!
2026/03/27 03:47:36| Squid Cache (Version 6.6): Terminated abnormally.
CPU Usage: 0.033 seconds = 0.018 user + 0.016 sys
Maximum Resident Size: 104256 KBrting)
Page faults with physical i/o: 0
2026/03/27 03:47:36| Removing PID file (/run/squid.pid)o
2026/03/27 03:47:36| Closing Pinger so
...[已截断]

### 评论 6

- 作者角色：`community`
- 时间：`2026-03-27T04:31:16Z`

@用户

.env edit
SSRF_SANDBOX_HOST = sandbox..svc.cluster.local

squid log

2026/03/27 04:26:10| Set Current Directory to /var/spool/squid
2026/03/27 04:26:10| Creating missing swap directories
2026/03/27 04:26:10| No cache_dir stores are configured.
2026/03/27 04:26:10| Removing PID file (/run/squid.pid)
[ENTRYPOINT] starting squid
2026/03/27 04:26:10| Processing Configuration File: /etc/squid/squid.conf (depth 0)
2026/03/27 04:26:10| Processing Configuration File: /etc/squid/conf.d/debian.conf (depth 1)
2026/03/27 04:26:10| Processing Configuration File: /etc/squid/conf.d/rock.conf (depth 1)
2026/03/27 04:26:10| Created PID file (/run/squid.pid)
2026/03/27 04:26:10| ERROR: Cannot open cache_log (/var/log/squid/cache.log) for writing;
    fopen(3) error: (13) Permission denied
2026/03/27 04:26:10| Set Current Directory to /var/spool/squid
2026/03/27 04:26:10| Starting Squid Cache version 6.6 for x86_64-pc-linux-gnu...
2026/03/27 04:26:10| Service Name: squid
2026/03/27 04:26:10| Process ID 16
2026/03/27 04:26:10| Process Roles: master worker
2026/03/27 04:26:10| With 65536 file descriptors available
2026/03/27 04:26:10| Initializing IP Cache...
2026/03/27 04:26:10| DNS IPv6 socket created at [::], FD 7
2026/03/27 04:26:10| DNS IPv4 socket created at 0.0.0.0, FD 8
2026/03/27 04:26:10| Adding nameserver 8.8.8.8 from squid.conf
2026/03/27 04:26:10| Adding nameserver 8.8.4.4 from squid.conf
2026/03/27 04:26:10| Logfile: opening log daemon:/var/log/squid/access.log
2026/03/27 04:26:10| Logfile Daemon: opening log /var/log/squid/access.log
2026/03/27 04:26:10| Local cache digest enabled; rebuild/rewrite every 3600/3600 sec
2026/03/27 04:26:10| Store logging disabled
2026/03/27 04:26:10| Swap maxSize 0 + 262144 KB, estimated 20164 objects
2026/03/27 04:26:10| Target number of buckets: 1008
2026/03/27 04:26:10| Using 8192 Store buckets
2026/03/27 04:26:10| Max Mem  size: 262144 KB
2026/03/27 04:26:10| Max Swap size: 0 KB
2026/03/27 04:26:10| Using Least Load store dir selection
2026/03/27 04:26:10| Set Current Directory to /var/spool/squid
2026/03/27 04:26:10| Finished loading MIME types and icons.
2026/03/27 04:26:10| HTCP Disabled.
2026/03/27 04:26:10| Squid plugin modules loaded: 0
2026/03/27 04:26:10| Adaptation support is off.
2026/03/27 04:26:10| Accepting HTTP Socket connections at conn3 local=[::]:3128 remote=[::] FD 11 flags=9
    listening port: 3128
2026/03/27 04:26:10| Accepting reverse-proxy HTTP Socket connections at conn5 local=[::]:8194 remote=[::] FD 12 flags=9
    listening port: 8194
fopen: Permission denied
2026/03/27 04:26:11| ERROR: logfileHandleWrite: daemon:/var/log/squid/access.log: error writing ((32) Broken pipe)
2026/03/27 04:26:11| Closing HTTP(S) port [::]:3128
    listening port: 3128
2026/03/27 04:26:11| Closing HTTP(S) port [::]:8194
    listening port: 8194
2026/03/27 04:26:11| storeDirWriteCleanLogs: Starting...
2026/03/27 04:26:11|   Finished.  Wrote 0 entries.
2026/03/27 04:26:11|   Took 0.00 se
...[已截断]

### 评论 7

- 作者角色：`community`
- 时间：`2026-03-27T05:11:11Z`

@用户
success!!!!

but    library  failed

[图片]

[图片]

### 评论 8

- 作者角色：`community`
- 时间：`2026-03-27T05:17:25Z`

@用户

The knowledge base created previously is now experiencing retrieval issues, with errors occurring during the recall test

### 评论 9

- 作者角色：`community`
- 时间：`2026-07-13T02:41:31Z`

[图片]

### 评论 10

- 作者角色：`community`
- 时间：`2026-07-13T03:03:18Z`

```
acl allow_private dst 192.168.66.2
http_access allow allow_private
```

[图片]

dosubot ai are all nonsense; they can't solve any problems.
