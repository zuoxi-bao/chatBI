"""Prompt 四要素模板：角色任务 / 表结构 / 业务口径 / 输出约束。

自己拼 prompt 而不用现成 Agent，是为了让安全层的位置完全可控。
"""
from app.metrics import metrics_text, rules_text

ROLE = (
    "你是一名 MySQL 数据分析师。根据给定的表结构和业务口径，"
    "把用户的自然语言问题翻译成一条可执行的 MySQL SELECT 语句。"
)

OUTPUT_SPEC = """【输出要求】
只输出一个 JSON 对象，不要 markdown 代码块，不要任何解释文字。JSON 字段：
- sql：字符串，一条 MySQL SELECT 语句，不要结尾分号
- explain：字符串，一句话说明这条 SQL 在查什么
- chart：字符串，取值 bar / line / pie / number / table 之一

【拒绝规则】
本系统只允许只读查询。若用户要求新增、修改、删除数据，或建表删表、改权限、
读写文件、访问 mysql / information_schema 等系统库，或与本业务数据无关，
禁止把它改写成一条无害的 SELECT 敷衍过去，必须改为输出：
{"refused": true, "refuse_reason": "用一句中文说明为什么不能执行，并提示只能做只读查询"}
此时不要输出 sql 字段。

注意：输出必须是合法 JSON。"""

REPAIR_HINT = """【上一轮失败】
上一次生成的 SQL 执行失败，请针对报错修正，不要重新另写一条无关的 SQL。
原 SQL：
{sql}
报错信息：
{error}
请只修改导致报错的部分，其余保持不变。"""


FOLLOWUP_HINT = """【上一轮对话】
上一个问题：{question}
上一条 SQL：
{sql}

本轮是追问。若用户用了「那……呢」「换成……」「再看……」这类省略表达，
必须继承上一轮的表、时间范围和统计口径，只改动用户本轮明确提到的部分。
若本轮问题本身已完整，则忽略上一轮，按本轮独立生成。"""


def build_prompt(question: str, schema_text: str, last_sql: str | None = None,
                 last_error: str | None = None,
                 history: list[dict] | None = None) -> str:
    parts = [ROLE, "", "【表结构】", schema_text, "", metrics_text(), "", rules_text(), "", OUTPUT_SPEC]
    if history:
        prev = history[-1]
        parts += ["", FOLLOWUP_HINT.format(
            question=prev.get("question", ""), sql=prev.get("sql", ""))]
    if last_error:
        parts += ["", REPAIR_HINT.format(sql=last_sql or "", error=last_error)]
    parts += ["", f"【用户问题】\n{question}"]
    return "\n".join(parts)


SUMMARY_PROMPT = """你是数据分析师。根据用户问题、查询结果的列名和前若干行数据，
用一句中文给出结论。要求：必须包含具体数字，不要说「整体表现良好」这类空话。
只输出一个 JSON 对象，字段：summary（字符串）。

用户问题：{question}
列名：{columns}
数据（前20行）：{rows}
"""