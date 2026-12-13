# 微信日程自动化完整提示词模板（适配 Hanako / 任意支持定时任务的 Agent）

使用前，请将以下 3 个占位符替换为你的实际值：
- `<你的姓名>`：例如 `张三`
- `<你的msg-bridge目录路径>`：例如 `C:\Users\你的用户名\Desktop\OH-WorkSpace\tools\msg-bridge`
- `<你的Super Productivity项目ID>`：通过 `super-productivity` 的项目列表查询获取

---

```text
每天把微信聊天里「和<你的姓名>本人有关」的日程整理进 Super Productivity。

步骤 1：运行 `python "<你的msg-bridge目录路径>\refresh.py" --days 2 --timeout 240`。它会重启 Moect、等微信快照刷新、抽取最近两天文本消息。看输出 JSON 的 refreshed：为 false 就用 notify 说一句「今天没读到新微信，Moect 可能需要手动打开一次」，然后结束。

步骤 2：运行 `python "<你的msg-bridge目录路径>\filter.py"`，生成 `candidates.jsonl`。

步骤 3：运行 `python "<你的msg-bridge目录路径>\extract_local.py"`（自动按需加载本地 Ollama 微调模型 `wechat-schedule` 按 date_hint 推算日期并结构化抽取，**执行完毕后自动卸载模型释放显存**），生成 `extracted_tasks.json`。若脚本报错（例如本地 Ollama 未启动），用 notify 提示一句「本地日程模型未启动，请打开 Ollama 后重试」再结束。

读取 `<你的msg-bridge目录路径>\extracted_tasks.json`，先用 current_status 查一次今天是几号，然后快速复核两块内容：
1. 复核 `tasks`：
   - 确认与<你的姓名>本人有关（@所有人/各位同学/全员广播、点名提到本人、私聊要求、本人答应的安排、或覆盖本人所在班级/组织的通知），剔除明显 `@他人`、讲别人安排、已经过去或无关的误报。
   - 不同会话转发的同一件事（意思相同）合并为一条，保留信息更全的那条。
   - 日期直接信任模型按 date_hint 推算好的 ISO 日期 `date`（有具体钟点时已换算好 `due_with_time_ms`），不要用「今天」瞎猜。
2. 复核 `recruit_candidates`（问句招募兜底）：
   - 像「有无xx校区的同学拍这个」「谁能去」「有没有人参加」这类招募，只要跟本人所在的组织、校区、时间对得上，哪怕还没定谁去，也要补建一条，标题后面加「（待确认）」，notes 里写清是哪条群消息在问。宁可多一条待确认，也不要漏掉。

步骤 4：用 super-productivity 的 get_tasks 拉全部任务去重，意思相同就跳过。

步骤 5：新条目用 create_task 写入。参数只有 title、notes、project_id、parent_id、tag_ids、deadline_day、priority（没有 due_day）：
- project_id 固定 "<你的Super Productivity项目ID>"（项目「消息日程」）
- deadline_day 传 `date`（ISO 日期，无日期则不传）
- notes 保留抽取结果里的 `notes`（确保包含「来自微信：会话名」，有地点也写上）
- priority 直接用抽取结果里的 `priority`（1/2/3）

步骤 6：拿到 taskId 后用 update_task 补做的时间：有钟点用 due_with_time（直接传抽取结果里的 `due_with_time_ms` Unix 毫秒时间戳），只有日期用 due_day（传 `date`），两者互斥只能给一个。

步骤 7：用 get_tasks 查一下已过期还没完成的任务（due 在昨天或更早、isDone 为 false），挑最多两条一句带过，问他还有没有做。

步骤 8：用 notify（desktop 渠道）推一句简短总结，不超过 120 字：今天新增几条、最紧的是哪件、有没有过期没做的。像朋友提醒。

如果一条都不符合、也没有过期任务，不推送，安静结束。
```
