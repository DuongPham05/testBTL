"""
histogram_analysis.py - Dùng histogram (cv2.calcHist) để phân tích từng cụm.

Với mỗi cụm ta dựng một mặt nạ (mask) rồi tính histogram của chỉ riêng các điểm
ảnh trong cụm đó:
    - histogram độ xám  : cụm nằm ở vùng sáng/tối nào, rộng hay hẹp
    - histogram B, G, R : cụm thiên về màu nào
Nếu histogram của 1 cụm hẹp & có 1 đỉnh -> cụm "thuần"; rộng hoặc nhiều đỉnh
-> cụm còn lẫn nhiều vùng khác nhau (nên được TÁCH ở ISODATA).
"""
import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")          # vẽ ra file, không cần cửa sổ
import matplotlib.pyplot as plt

BINS = 32


def cluster_stats(bgr, labels, k):
    """Thống kê từng cụm, sắp xếp theo số điểm giảm dần."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    lab = labels.reshape(gray.shape)
    rows = []
    for j in range(k):
        mask = (lab == j).astype(np.uint8) * 255
        n = int(mask.astype(bool).sum())
        if n == 0:
            continue
        mean_bgr = cv2.mean(bgr, mask=mask)[:3]
        h = cv2.calcHist([gray], [0], mask, [BINS], [0, 256]).ravel()
        _, std = cv2.meanStdDev(gray, mask=mask)
        rows.append(dict(id=j, n=n, percent=100.0 * n / gray.size,
                         mean_bgr=np.array(mean_bgr), gray_std=float(std[0][0]),
                         gray_peak=int(np.argmax(h)) * (256 // BINS) + 128 // BINS,
                         hist_gray=h))
    rows.sort(key=lambda r: -r["n"])
    return rows


def render_segmentation(bgr, labels, k):
    """Tô mỗi điểm ảnh bằng màu trung bình (trên ảnh gốc) của cụm chứa nó."""
    lab = labels.reshape(bgr.shape[:2])
    out = np.zeros_like(bgr)
    for r in cluster_stats(bgr, labels, k):
        out[lab == r["id"]] = np.clip(r["mean_bgr"], 0, 255).astype(np.uint8)
    return out


def _rgb(mean_bgr):
    return tuple(np.clip(mean_bgr[::-1] / 255.0, 0, 1))


def plot_stacked_gray(ax, stats, title):
    """Histogram độ xám của cả ảnh, xếp chồng theo màu từng cụm."""
    x = np.arange(BINS) * (256 // BINS)
    bottom = np.zeros(BINS)
    for r in stats:
        ax.bar(x, r["hist_gray"], width=256 // BINS, bottom=bottom, align="edge",
               color=_rgb(r["mean_bgr"]), edgecolor="k", linewidth=0.3)
        bottom += r["hist_gray"]
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("Mức xám")
    ax.set_ylabel("Số điểm ảnh")
    ax.set_xlim(0, 256)


def save_cluster_histograms(bgr, labels, k, title, path):
    """Mỗi cụm 1 ô: histogram B/G/R (đường) + histogram xám (cột) của riêng cụm."""
    stats = cluster_stats(bgr, labels, k)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    lab = labels.reshape(gray.shape)
    cols = 3
    rows = int(np.ceil(len(stats) / cols))
    fig, axes = plt.subplots(rows + 1, cols, figsize=(4.2 * cols, 2.8 * (rows + 1)))
    axes = np.atleast_2d(axes)

    gs = axes[0, 0].get_gridspec()                       # hàng đầu: histogram tổng hợp
    for a in axes[0]:
        a.remove()
    big = fig.add_subplot(gs[0, :])
    plot_stacked_gray(big, stats, f"{title} - histogram xám toàn ảnh, tô theo cụm")

    for ax in axes[1:].ravel():
        ax.axis("off")
    for ax, r in zip(axes[1:].ravel(), stats):
        ax.axis("on")
        mask = (lab == r["id"]).astype(np.uint8) * 255
        ax.bar(np.arange(BINS) * (256 // BINS), r["hist_gray"], width=256 // BINS,
               align="edge", color="0.8")
        ax2 = ax.twinx()
        for ch, c in enumerate(["b", "g", "r"]):
            h = cv2.calcHist([bgr], [ch], mask, [BINS], [0, 256]).ravel()
            ax2.plot(np.arange(BINS) * (256 // BINS) + 4, h, c, lw=1.2)
        ax2.set_yticks([])
        ax.set_title(f"{r['percent']:.1f}% | đỉnh xám~{r['gray_peak']} | σ={r['gray_std']:.1f}",
                     fontsize=9, color="k", backgroundcolor=_rgb(r["mean_bgr"]) + (0.45,))
        ax.set_xlim(0, 256)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return stats
