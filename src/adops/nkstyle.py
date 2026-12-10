"""Shared matplotlib theme for the Industry Experience Series (navy, royal blue, amber, cream, deep red)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

NAVY, ROYAL, ROYAL2, AMBER, CREAM, PAPER, RED, MUTED = (
    "#0F1B3D", "#1F3A8A", "#2E4FA8", "#E8B04A", "#F6EEDC", "#FBF7EC", "#9E1B32", "#5a6580")
PALETTE = [ROYAL, AMBER, NAVY, RED, "#7A8BB8", "#C9962F", ROYAL2, "#B9A57A"]


def apply():
    plt.rcParams.update({
        "figure.facecolor": PAPER, "axes.facecolor": "#FFFFFF", "savefig.facecolor": PAPER,
        "axes.edgecolor": "#C9BFA5", "axes.labelcolor": NAVY, "axes.titlecolor": NAVY,
        "axes.titleweight": "bold", "axes.titlesize": 13, "axes.grid": True, "grid.color": "#EFE6CF",
        "xtick.color": "#1c2745", "ytick.color": "#1c2745", "font.size": 10.5,
        "axes.prop_cycle": matplotlib.cycler(color=PALETTE), "axes.spines.top": False, "axes.spines.right": False,
        "font.family": "DejaVu Sans", "figure.dpi": 110,
    })


def save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("nk", ["#F6EEDC", "#E8B04A", "#2E4FA8", "#0F1B3D"])


def cmap_seq():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("nkseq", ["#FBF7EC", "#E9D9B0", "#7A8BB8", "#1F3A8A", "#0F1B3D"])
