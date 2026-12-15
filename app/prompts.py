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

注意：输出必须是合法 JSON。"""

REPAIR_HINT = """【上一轮失败】
上一次生成的 SQL 执行失败，请针对报错修正，不要重新另写一条无关的 SQL。
原 SQL：
{sql}
报错信息：
{error}
请只修改导致报错的部分，其余保持不变。"""


def build_prompt(question: str, schema_text: str, last_sql: str | None = None,
                 last_error: str | None = None) -> str:
    parts = [ROLE, "", "【表结构】", schema_text, "", metrics_text(), "", rules_text(), "", OUTPUT_SPEC]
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