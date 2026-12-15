"""重建表召回索引。

用法：
    .venv\\Scripts\\python.exe scripts\\build_index.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.services.retriever import build_index, index_status, recall_with_distances  # noqa: E402


def main() -> None:
    info = build_index()
    print(f"索引已重建：{info['count']} 张表，{info['dim']} 维，模型 {info['model']}")
    print(f"持久化目录：{info['path']}")
    print("状态：", index_status())

    print("\n召回抽查（距离越小越相似）：")
    for q in ("上个月各城市订单量前五", "各服务套餐的订单占比",
              "哪些阿姨接单量最多", "退款原因分布", "投诉平均处理时长"):
        hits = recall_with_distances(q)
        pretty = ", ".join(f"{t}({d:.3f})" for t, d in hits)
        print(f"  {q}\n    -> {pretty}")


if __name__ == "__main__":
    main()