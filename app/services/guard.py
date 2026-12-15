"""SQL 安全闸门：模型生成的 SQL 必须过这里才能执行。

七步判定：
  1. 清洗 markdown 包裹与结尾分号
  2. 拆语句，非空语句数必须为 1
  3. 首词白名单 SELECT / WITH
  4. 关键字与危险函数黑名单
  5. 禁系统库
  6. 最外层补 LIMIT
  7. 执行兜底（只读账号 + 会话超时 + 行数截断，见 executor）

设计取舍：不用正则硬扫全文，而是用 sqlparse 的 token 流判定，
避免把字符串字面量里的 'delete' 误判成攻击。
"""
import re

import sqlparse
from sqlparse import tokens as T

# 写操作 / 权限 / 文件 / 延时函数
BLACK_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE", "CREATE",
    "GRANT", "REVOKE", "REPLACE", "RENAME", "INTO", "OUTFILE", "DUMPFILE",
    "LOAD", "LOAD_FILE", "HANDLER", "SLEEP", "BENCHMARK", "GET_LOCK",
    "RELEASE_LOCK", "SET", "CALL", "EXECUTE", "PREPARE", "SHUTDOWN", "KILL",
}

SYS_DB = ("mysql.", "performance_schema", "information_schema", "sys.")

MAX_ROWS = 500


class GuardError(Exception):
    """SQL 未通过安全校验。"""


def strip_markdown(sql: str) -> str:
    """去掉 ```sql 包裹、首尾空白与结尾分号。"""
    sql = (sql or "").strip()
    if sql.startswith("```"):
        sql = re.sub(r"^```[a-zA-Z]*\s*", "", sql)
        sql = re.sub(r"\s*```$", "", sql)
    return sql.strip().rstrip(";").strip()


def _has_outer_limit(stmt) -> bool:
    """只看最外层是否有 LIMIT；子查询里的 LIMIT 不算数。"""
    for tok in stmt.tokens:
        if tok.is_group and tok.ttype is None and isinstance(tok, sqlparse.sql.Parenthesis):
            continue  # 跳过括号子查询
        if tok.ttype in T.Keyword and tok.value.upper() == "LIMIT":
            return True
        # sqlparse 有时把 LIMIT n 合并成一个 token
        if tok.ttype in T.Keyword and tok.value.upper().startswith("LIMIT"):
            return True
    return False


def guard(sql: str, max_rows: int = MAX_ROWS) -> str:
    """校验并返回可安全执行的 SQL；不通过则抛 GuardError。"""
    # 1. 清洗
    sql = strip_markdown(sql)
    if not sql:
        raise GuardError("SQL 为空")

    # 2. 单语句
    stmts = [s for s in sqlparse.parse(sql) if str(s).strip()]
    if len(stmts) != 1:
        raise GuardError("只允许单条语句")
    stmt = stmts[0]

    # 3. 首词白名单
    head = stmt.token_first(skip_cm=True, skip_ws=True)
    if head is None or head.value.upper() not in ("SELECT", "WITH"):
        raise GuardError("只允许 SELECT / WITH 查询")

    # 4. 黑名单（关键字 + 函数名，跳过字符串字面量避免误判）
    for tok in stmt.flatten():
        if tok.ttype in T.Keyword or tok.ttype in T.Name:
            word = tok.value.strip("`").upper()
            if word in BLACK_KEYWORDS:
                raise GuardError(f"禁用关键字或函数：{tok.value}")

    # 5. 禁系统库
    low = sql.lower()
    for db in SYS_DB:
        if db in low:
            raise GuardError("禁止访问系统库")

    # 6. 最外层补 LIMIT —— 必须包一层，直接拼尾巴对子查询无效
    if not _has_outer_limit(stmt):
        sql = f"SELECT * FROM ({sql}) AS _guarded LIMIT {max_rows}"

    return sql