"""
metrics.py - Các độ đo chất lượng phân cụm để so sánh ISODATA và K-Means.

    SSE (inertia)       : tổng bình phương khoảng cách tới tâm  -> càng nhỏ càng tốt
    Silhouette          : [-1, 1], càng gần 1 càng tốt (tính trên mẫu ngẫu nhiên cho nhanh)
    Davies-Bouldin (DB) : càng nhỏ càng tốt (cụm gọn và xa nhau)
"""
import numpy as np


def sse(X, labels, centers):
    return float(((X - centers[labels]) ** 2).sum())


def silhouette(X, labels, n_sample=1500, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(X), size=min(n_sample, len(X)), replace=False)
    Xs, ls = X[idx], labels[idx]
    ks = np.unique(ls)
    if len(ks) < 2:
        return 0.0
    D = np.linalg.norm(Xs[:, None, :] - Xs[None, :, :], axis=2)
    s = np.zeros(len(Xs))
    for i in range(len(Xs)):
        same = ls == ls[i]
        if same.sum() <= 1:
            continue
        a = D[i, same].sum() / (same.sum() - 1)
        b = min(D[i, ls == k].mean() for k in ks if k != ls[i])
        s[i] = (b - a) / max(a, b)
    return float(s.mean())


def davies_bouldin(X, labels, centers):
    k = len(centers)
    if k < 2:
        return 0.0
    scatter = np.array([np.linalg.norm(X[labels == j] - centers[j], axis=1).mean()
                        if np.any(labels == j) else 0.0 for j in range(k)])
    db = 0.0
    for i in range(k):
        db += max((scatter[i] + scatter[j]) / max(np.linalg.norm(centers[i] - centers[j]), 1e-9)
                  for j in range(k) if j != i)
    return float(db / k)
