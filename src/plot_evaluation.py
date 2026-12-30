"""可在独立的 matplotlib 环境中根据汇总文件重画图表。"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

DOCS = Path(__file__).resolve().parents[1] / "docs"


def plot(modes):
    """按同一百分比刻度绘制三组比较图。"""
    out = DOCS / "figures"
    out.mkdir(exist_ok=True)
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams["font.sans-serif"] = [
        f
        for f in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "SimSun", "DejaVu Sans")
        if f in fonts
    ]
    plt.rcParams["axes.unicode_minus"] = False
    kinds = list(next(iter(modes.values()))["by_kind"])
    charts = [
        (
            "检索对比",
            "检索结果与标准来源的匹配程度",
            list(modes),
            {
                "首条来源命中率": [s["top1"] for s in modes.values()],
                "前四条标签覆盖率": [s["top4"] for s in modes.values()],
            },
        ),
        (
            "归因准确率",
            "各类错题的归因准确率",
            kinds,
            {m: [s["by_kind"][k] for k in kinds] for m, s in modes.items()},
        ),
        (
            "拒答表现",
            "资料外问题的正确拒答率",
            list(modes),
            {"正确拒答率": [s["refusal"] for s in modes.values()]},
        ),
    ]
    for name, title, labels, series in charts:
        fig, ax = plt.subplots(figsize=(11, 5.2), layout="constrained")
        width = 0.76 / max(2, len(series))
        for i, (label, metrics) in enumerate(series.items()):
            x = [j + (i - (len(series) - 1) / 2) * width for j in range(len(labels))]
            bars = ax.bar(
                x,
                [100 * (v["rate"] or 0) for v in metrics],
                width * 0.92,
                label=label,
                color=["#21618c", "#008777", "#bb591f"][i],
            )
            texts = [f"{v['rate']:.1%}" if v["total"] else "无样例" for v in metrics]
            if len(series) == 1:
                texts = [f"{t}（{v['correct']}/{v['total']}）" for t, v in zip(texts, metrics)]
            ax.bar_label(bars, labels=texts, padding=4, fontsize=9)
        ax.set_xticks(range(len(labels)), labels)
        ax.set(ylim=(0, 113), ylabel="百分比（%）")
        ax.set_title(title, fontsize=16, pad=15)
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)
        if len(series) > 1:
            ax.legend(
                ncols=len(series), loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False
            )
        fig.savefig(out / (name + ".png"), dpi=160)
        plt.close(fig)


if __name__ == "__main__":
    plot(json.loads((DOCS / "evaluation_summary.json").read_text("utf8"))["modes"])
