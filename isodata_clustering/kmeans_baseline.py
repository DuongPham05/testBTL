"""
kmeans_baseline.py - K-Means của OpenCV (cv2.kmeans) làm mốc so sánh với ISODATA.
"""
import cv2
import numpy as np


def run_kmeans(X, k, seed=0):
    """Chạy cv2.kmeans trên ma trận đặc trưng X (N, D). Trả về (nhãn, tâm)."""
    cv2.setRNGSeed(seed)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.2)
    _, labels, centers = cv2.kmeans(X.astype(np.float32), k, None, criteria,
                                    3, cv2.KMEANS_PP_CENTERS)
    return labels.ravel(), centers.astype(np.float64)
