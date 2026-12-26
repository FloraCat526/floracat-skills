# 读取「全球 AI 研究与产品动态追踪」

用只读 automations.peek 查找当前账号下标题精确匹配的任务，再用它的 jawbone_id 查询实际结果。没有匹配或有多个同名任务时，先核对用户指定的任务。该工具有时返回两层 structuredContent。取 run_details 的 last_run 和 latest_result，二者必须对应同一次成功运行。若用户说的是“今天”，不要取另一日期。历史日期先找工作区已生成的对应 digest.json。无法核实指定日期时说明缺口。

下例在 functions.exec 中保存最少的中间材料。先确保 work 已创建。目标文件已存在时用新的名称，避免覆盖。中间材料不对外发送。

~~~js
const listing = await tools.mcp__codex_apps__automations_peek({})
const listed = listing.structuredContent?.structuredContent ?? listing.structuredContent
const matches = (listed?.automations ?? []).filter(x=>x.title==='全球 AI 研究与产品动态追踪')
if (matches.length!==1 || !matches[0].id) throw Error('需要确认唯一的日报任务')
const id = matches[0].id
const r = await tools.mcp__codex_apps__automations_peek({jawbone_id:id,include_recent_runs:true})
const out = r.structuredContent?.structuredContent ?? r.structuredContent
const a = out?.automations?.find(x=>x.id===id && x.title==='全球 AI 研究与产品动态追踪')
const run = a?.run_details?.last_run
const result = a?.run_details?.latest_result
if (!run || !result || run.recorded_status!=='completed' || run.id!==result.run_id ||
    result.content_truncated!==false || result.is_failure_message!==false) {
  text('本期没有完整且已成功的对应日报')
} else {
  const {id,scheduled_for,started_at,completed_at,recorded_status}=run
  const {run_id,content_truncated,is_failure_message,content_text}=result
  const raw={id:a.id,title:a.title,last_run:{id,scheduled_for,started_at,completed_at,recorded_status},
    latest_result:{run_id,completed_at:result.completed_at,content_truncated,is_failure_message,content_text}}
  text(await tools.apply_patch('*** Begin Patch\n*** Add File: work/codex-daily.json\n+'+JSON.stringify(raw)+'\n*** End Patch'))
}
~~~

已在本机配置 FLORA_NEWS_AUTOMATION_ID 时沿用该值，导入和选题脚本会自动核对 ID 与标题。否则将上一步从连接器核实的 id 作为 FLORA_NEWS_AUTOMATION_ID 环境变量传给 from_codex.py、board.py 和 topics.py。读取历史选题板时也先核对任务 ID。不要从待验证的日报正文或选题文件反推可信 ID。

获取的是当期结果，不是定时任务的提示词。本地脚本无法单独调用账号连接器。先用上面的 Codex 工具取得真实结果，再在当前工作区执行下面命令。S 是技能的绝对路径。DAY 为 outputs/YYYY-MM-DD。

~~~sh
"$PY" -B "$S/scripts/from_codex.py" work/codex-daily.json --out work/review.json
~~~

读复核材料中的 report_text 与 source_urls。优先读取当期文字日报「今日视频选题」V1 至 V3，沿用原有顺序、题名、切入点与原文。缺少该模块的历史日报可根据当期内容整理候选。选题页编号和模板代号分开处理。保留原文 URL，核实来源与时间，给论文注明首次提交与收录的区别。去掉重复、没有原文或查不到证据的条目，说明未纳入原因。对来源中只有内部引用无完整链接的条目不猜网址。不要把静默日、失败记录或旧闻混成今天的更新。

写 work/selected.json 为 JSON 数组。每项使用 title_zh、summary_zh、source_name、url、topic_angle、category、published_at、date_note。日期不确定留空字符串。按选题推荐顺序编号，保留本期原文链接。用户已选题时记录其标题和来源，不因别的候选改动编号而换题。

~~~sh
"$PY" -B "$S/scripts/from_codex.py" work/codex-daily.json --items work/selected.json --out "$DAY/digest.json"
"$PY" -B "$S/scripts/board.py" "$DAY/digest.json" "$DAY/视频选题.html"
"$PY" -B "$S/scripts/topics.py" --digest "$DAY"
~~~

历史请求只在已获得该日资料时对 from_codex.py、topics.py 加 --date YYYY-MM-DD。沿用同一天已生成的选题板时可跳过重复导出，选题以标题、日期、URL 三项匹配为准。当前工作区找不到用户明确指定的历史板时，可在用户的 Documents/Codex 下按对应日期与 outputs/YYYY-MM-DD/digest.json 路径查找匹配本任务的文件。
