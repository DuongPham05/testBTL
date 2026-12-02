"""
main.py - Phân cụm ảnh bằng ISODATA và so sánh với K-Means (OpenCV).

Cách chạy (trong thư mục isodata_clustering):
    python main.py                          # chạy mọi ảnh trong thư mục images/
    python main.py --image images/hoa_qua.png
    python main.py --image anh_cua_ban.jpg --k-init 5 --theta-s 15 --theta-c 12
    python main.py --show                   # hiện cửa sổ OpenCV (bấm phím bất kỳ để qua ảnh)

Kết quả lưu ở thư mục output/<tên ảnh>/.
"""
import argparse
import csv
import glob
import os
import time

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from isodata import ISODATA
from kmeans_baseline import run_kmeans
from histogram_analysis import (cluster_stats, render_segmentation, plot_stacked_gray,
                                save_cluster_histograms)
import metrics

HERE = os.path.dirname(os.path.abspath(__file__))


# ----------------------------------------------------------------------
# Tiền xử lý: ảnh -> ma trận đặc trưng (N, 3)
# ----------------------------------------------------------------------
def load_image(path, max_side):
    bgr = cv2.imread(path)
    if bgr is None:
        raise FileNotFoundError(f"Không đọc được ảnh: {path}")
    scale = max_side / max(bgr.shape[:2])
    if scale < 1:                                   # thu nhỏ cho chạy nhanh
        bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return bgr


def to_features(bgr, color_space):
    """Lab: khoảng cách Euclid gần với cảm nhận màu của mắt người hơn BGR.
    Cả hai đều quy về thang ~0-100 để dùng chung ngưỡng theta_s, theta_c."""
    if color_space == "lab":
        lab = cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)  # L:0-100
        return lab.reshape(-1, 3).astype(np.float64)
    return bgr.reshape(-1, 3).astype(np.float64) * (100.0 / 255.0)


# ----------------------------------------------------------------------
# Hình minh hoạ
# ----------------------------------------------------------------------
def bgr2rgb(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def save_steps_figure(bgr, iso, path):
    """Mỗi ô là kết quả phân cụm ở 1 vòng lặp -> thấy rõ K đổi do tách/gộp."""
    n = len(iso.history_)
    cols = min(n, 4)
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(3.6 * cols, 3.4 * rows))
    axes = np.atleast_1d(axes).ravel()
    for ax in axes:
        ax.axis("off")
    for ax, h, (centers, labels) in zip(axes, iso.history_, iso.snapshots_):
        ax.imshow(bgr2rgb(render_segmentation(bgr, labels, len(centers))))
        ax.set_title(f"Vòng {h['iter']}: K={h['k_before']} → {h['k']}\n({h['events']})",
                     fontsize=9)
    fig.suptitle("ISODATA qua từng vòng lặp (K thay đổi nhờ tách / gộp)")
    fig.tight_layout(h_pad=2.0)
    fig.savefig(path, dpi=110)
    plt.close(fig)


def save_compare_figure(name, bgr, iso, runs, path):
    """runs: danh sách (nhãn phương pháp, ảnh phân cụm, thống kê cụm); phần tử đầu là ISODATA."""
    n = len(runs)
    fig, ax = plt.subplots(2, n + 1, figsize=(4.6 * (n + 1), 8))
    ax[0, 0].imshow(bgr2rgb(bgr)); ax[0, 0].set_title("Ảnh gốc")
    for i, (label, seg, stats) in enumerate(runs, start=1):
        ax[0, i].imshow(bgr2rgb(seg)); ax[0, i].set_title(label, fontsize=10)
        plot_stacked_gray(ax[1, i], stats, f"Histogram xám theo cụm\n{label}")
    for a in ax[0]:
        a.axis("off")

    k_km = [len(r[2]) for r in runs[1:]]
    its = [h["iter"] for h in iso.history_]
    a = ax[1, 0]
    a.plot(its, [h["k"] for h in iso.history_], "o-", color="tab:red", label="ISODATA")
    for kk, c in zip(k_km, ["tab:blue", "tab:green"]):
        a.axhline(kk, color=c, ls="--", label=f"K-Means (K={kk})")
    for h in iso.history_:
        if h["events"] != "-":
            a.annotate(h["events"], (h["iter"], h["k"]), fontsize=7,
                       xytext=(0, 6), textcoords="offset points", ha="center")
    a.set_title("Số cụm K qua các vòng lặp")
    a.set_xlabel("Vòng lặp"); a.set_ylabel("K"); a.legend(fontsize=8)
    a.set_ylim(0, max(max(h["k"] for h in iso.history_), *k_km) + 3)
    fig.suptitle(f"So sánh ISODATA và K-Means - {name}")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def print_cluster_table(title, stats):
    print(f"  {title}")
    print("    cụm |  %điểm | màu TB (R,G,B)     | xám std")
    for i, r in enumerate(stats):
        b, g, rr = r["mean_bgr"]
        print(f"    {i:3d} | {r['percent']:6.2f} | ({rr:5.1f},{g:5.1f},{b:5.1f}) | {r['gray_std']:6.2f}")


# ----------------------------------------------------------------------
# Xử lý 1 ảnh
# ----------------------------------------------------------------------
def process(path, args):
    name = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(args.output, name)
    os.makedirs(out, exist_ok=True)
    print(f"\n=== {name} ===")

    bgr = load_image(path, args.size)
    X = to_features(bgr, args.color_space)
    print(f"  Ảnh {bgr.shape[1]}x{bgr.shape[0]} -> {len(X)} điểm ảnh, không gian màu {args.color_space}")

    # --- ISODATA
    # theta_n tính theo % số điểm ảnh để không phụ thuộc kích thước ảnh
    theta_n = max(5, int(args.theta_n_pct / 100 * len(X)))
    iso = ISODATA(k_init=args.k_init, k_min=args.k_min, k_max=args.k_max, theta_n=theta_n,
                  theta_s=args.theta_s, theta_c=args.theta_c, max_pairs=args.max_pairs,
                  max_iter=args.max_iter, seed=args.seed)
    t0 = time.perf_counter()
    iso.fit(X)
    t_iso = time.perf_counter() - t0
    k_iso = len(iso.centers_)

    # --- K-Means A: cùng K với kết quả cuối của ISODATA (so sánh công bằng về số cụm)
    #     K-Means B: K = k_init, tức K phải "đoán trước" (mô phỏng khi không biết K đúng)
    k_km = args.k_kmeans or k_iso
    t0 = time.perf_counter()
    km_labels, km_centers = run_kmeans(X, k_km, seed=args.seed)
    t_km = time.perf_counter() - t0
    t0 = time.perf_counter()
    kb_labels, kb_centers = run_kmeans(X, args.k_init, seed=args.seed)
    t_kb = time.perf_counter() - t0

    # --- Độ đo
    res = {}
    for key, labels, centers, t in [("ISODATA", iso.labels_, iso.centers_, t_iso),
                                    (f"K-Means K={k_km}", km_labels, km_centers, t_km),
                                    (f"K-Means K={args.k_init}", kb_labels, kb_centers, t_kb)]:
        res[key] = dict(K=len(centers), SSE=metrics.sse(X, labels, centers),
                        Silhouette=metrics.silhouette(X, labels),
                        DaviesBouldin=metrics.davies_bouldin(X, labels, centers), Time=t)

    # --- Ảnh phân cụm + histogram
    iso_seg = render_segmentation(bgr, iso.labels_, k_iso)
    km_seg = render_segmentation(bgr, km_labels, k_km)
    kb_seg = render_segmentation(bgr, kb_labels, args.k_init)
    cv2.imwrite(os.path.join(out, "phan_cum_isodata.png"), iso_seg)
    cv2.imwrite(os.path.join(out, "phan_cum_kmeans.png"), km_seg)
    montage = np.hstack([bgr, iso_seg, km_seg, kb_seg])
    cv2.imwrite(os.path.join(out, "goc_isodata_kmeans.png"), montage)

    iso_stats = save_cluster_histograms(bgr, iso.labels_, k_iso, "ISODATA",
                                        os.path.join(out, "histogram_isodata.png"))
    km_stats = save_cluster_histograms(bgr, km_labels, k_km, f"K-Means (K={k_km})",
                                       os.path.join(out, "histogram_kmeans.png"))
    kb_stats = cluster_stats(bgr, kb_labels, args.k_init)
    save_steps_figure(bgr, iso, os.path.join(out, "isodata_tung_vong.png"))
    save_compare_figure(name, bgr, iso,
                        [(f"ISODATA (K={k_iso}, tự chọn)", iso_seg, iso_stats),
                         (f"K-Means (K={k_km}, bằng K của ISODATA)", km_seg, km_stats),
                         (f"K-Means (K={args.k_init}, K đoán trước)", kb_seg, kb_stats)],
                        os.path.join(out, "so_sanh.png"))

    # --- In kết quả
    print_cluster_table("ISODATA", iso_stats)
    print_cluster_table(f"K-Means (K={k_km})", km_stats)
    print("  So sánh:")
    print("    phương pháp   |  K |        SSE | Silhouette | Davies-Bouldin | thời gian(s)")
    for key, r in res.items():
        print(f"    {key:13s} | {r['K']:2d} | {r['SSE']:10.0f} | {r['Silhouette']:10.3f} | "
              f"{r['DaviesBouldin']:14.3f} | {r['Time']:.3f}")
    print(f"  Đã lưu kết quả vào: {out}")

    if args.show:
        cv2.putText(montage, "goc", (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(montage, "ISODATA", (bgr.shape[1] + 5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(montage, f"KMeans K={k_km}", (2 * bgr.shape[1] + 5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(montage, f"KMeans K={args.k_init}", (3 * bgr.shape[1] + 5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.imshow(f"{name}: goc | ISODATA | K-Means (phim bat ky de tiep tuc)", montage)
        cv2.waitKey(0)
        cv2.destroyAllWindows()

    return name, res, iso


def main():
    p = argparse.ArgumentParser(description="Phân cụm ảnh bằng ISODATA, so sánh với K-Means")
    p.add_argument("--image", help="đường dẫn 1 ảnh (mặc định: mọi ảnh trong images/)")
    p.add_argument("--output", default=os.path.join(HERE, "output"))
    p.add_argument("--size", type=int, default=200, help="cạnh dài nhất sau khi thu nhỏ")
    p.add_argument("--color-space", choices=["lab", "bgr"], default="lab")
    p.add_argument("--show", action="store_true", help="hiện cửa sổ OpenCV")
    p.add_argument("--seed", type=int, default=0)
    g = p.add_argument_group("tham số ISODATA")
    g.add_argument("--k-init", type=int, default=4, help="số cụm ban đầu")
    g.add_argument("--k-min", type=int, default=2)
    g.add_argument("--k-max", type=int, default=10)
    g.add_argument("--theta-n-pct", type=float, default=0.5,
                   help="cụm có ít hơn x%% số điểm ảnh sẽ bị loại")
    g.add_argument("--theta-s", type=float, default=12.0, help="ngưỡng độ lệch chuẩn để tách")
    g.add_argument("--theta-c", type=float, default=15.0, help="ngưỡng khoảng cách tâm để gộp")
    g.add_argument("--max-pairs", type=int, default=2, help="số cặp gộp tối đa mỗi vòng")
    g.add_argument("--max-iter", type=int, default=15)
    p.add_argument("--k-kmeans", type=int, default=0,
                   help="K cho K-Means A (mặc định = K cuối cùng của ISODATA)")
    args = p.parse_args()

    if args.image:
        paths = [args.image]
    else:
        paths = sorted(glob.glob(os.path.join(HERE, "images", "*.png")) +
                       glob.glob(os.path.join(HERE, "images", "*.jpg")) +
                       glob.glob(os.path.join(HERE, "images", "*.jpeg")))
        if not paths:
            raise SystemExit("Thư mục images/ trống. Chạy: python make_sample_images.py")

    summary = [process(p_, args) for p_ in paths]

    # Bảng tổng hợp CSV (dùng cho báo cáo)
    os.makedirs(args.output, exist_ok=True)
    csv_path = os.path.join(args.output, "tong_hop.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["anh", "phuong_phap", "K", "SSE", "Silhouette", "Davies-Bouldin", "thoi_gian_s"])
        for name, res, _ in summary:
            for key, r in res.items():
                w.writerow([name, key, r["K"], round(r["SSE"]), round(r["Silhouette"], 4),
                            round(r["DaviesBouldin"], 4), round(r["Time"], 4)])
    print(f"\nBảng tổng hợp: {csv_path}")


if __name__ == "__main__":
    main()
