"""
isodata.py - Cài đặt thuật toán ISODATA (Iterative Self-Organizing Data Analysis)
từ đầu bằng NumPy, dùng để phân cụm các điểm ảnh.

Ý tưởng: giống K-Means (gán cụm -> cập nhật tâm) nhưng số cụm K KHÔNG cố định:
    - LOẠI   : cụm quá ít điểm (< theta_n) bị bỏ đi.
    - TÁCH   : cụm quá "loãng" (độ lệch chuẩn lớn > theta_s) bị tách làm 2.
    - GỘP    : hai cụm có tâm quá gần nhau (< theta_c) bị gộp làm 1.

Vòng lặp mỗi iteration:
    1. Gán cụm        : mỗi điểm -> tâm gần nhất.
    2. Loại cụm nhỏ   : cụm có < theta_n điểm bị loại, điểm của nó gán lại.
    3. Cập nhật tâm   : tâm = trung bình các điểm trong cụm.
    4. Tách / Gộp     : xem hàm _split và _merge.
    5. Kiểm tra hội tụ: không tách/gộp và tâm gần như không dịch chuyển.
"""

import numpy as np


class ISODATA:
    def __init__(self, k_init=4, k_min=2, k_max=10,
                 theta_n=50, theta_s=12.0, theta_c=15.0,
                 max_pairs=2, max_iter=20, eps=0.5,
                 seed=0, verbose=True):
        """
        k_init    : số cụm khởi tạo ban đầu
        k_min/max : giới hạn số cụm cho phép
        theta_n   : số điểm tối thiểu của 1 cụm (nhỏ hơn thì bị loại)
        theta_s   : ngưỡng độ lệch chuẩn để TÁCH (lớn hơn thì xét tách)
        theta_c   : ngưỡng khoảng cách giữa 2 tâm để GỘP (nhỏ hơn thì xét gộp)
        max_pairs : số cặp cụm tối đa được gộp trong 1 vòng lặp
        max_iter  : số vòng lặp tối đa
        eps       : tâm dịch chuyển < eps thì coi là hội tụ
        """
        self.k_init, self.k_min, self.k_max = k_init, k_min, k_max
        self.theta_n, self.theta_s, self.theta_c = theta_n, theta_s, theta_c
        self.max_pairs, self.max_iter, self.eps = max_pairs, max_iter, eps
        self.rng = np.random.default_rng(seed)
        self.verbose = verbose

        self.centers_ = None    # (K, D) tâm cụm cuối cùng
        self.labels_ = None     # (N,)   nhãn của từng điểm
        self.history_ = []      # nhật ký từng vòng lặp (để vẽ / báo cáo)
        self.snapshots_ = []    # (tâm, nhãn) của mỗi vòng lặp, trước khi tách/gộp (để minh hoạ)

    # ------------------------------------------------------------------
    # Các hàm cơ bản
    # ------------------------------------------------------------------
    @staticmethod
    def _assign(X, centers):
        """BƯỚC GÁN CỤM: trả về nhãn (tâm gần nhất) của mọi điểm.
        Dùng khai triển |x-c|^2 = |x|^2 - 2x.c + |c|^2 để tính nhanh."""
        d2 = (np.sum(X ** 2, axis=1, keepdims=True)
              - 2.0 * X @ centers.T
              + np.sum(centers ** 2, axis=1))
        return np.argmin(d2, axis=1)

    @staticmethod
    def _update(X, labels, k):
        """BƯỚC CẬP NHẬT TÂM: tâm mỗi cụm = trung bình các điểm thuộc cụm."""
        centers = np.zeros((k, X.shape[1]), dtype=np.float64)
        counts = np.bincount(labels, minlength=k)
        for d in range(X.shape[1]):
            centers[:, d] = np.bincount(labels, weights=X[:, d], minlength=k)
        return centers / np.maximum(counts, 1)[:, None], counts

    def _init_centers(self, X):
        """Khởi tạo tâm kiểu k-means++ (chọn điểm xa các tâm đã có) cho ổn định."""
        n = len(X)
        centers = [X[self.rng.integers(n)]]
        for _ in range(self.k_init - 1):
            d2 = np.min(((X[:, None, :] - np.array(centers)[None]) ** 2).sum(2), axis=1)
            centers.append(X[self.rng.choice(n, p=d2 / d2.sum())])
        return np.array(centers, dtype=np.float64)

    # ------------------------------------------------------------------
    # TÁCH cụm
    # ------------------------------------------------------------------
    def _split(self, X, centers, labels, counts):
        """Với mỗi cụm: tìm chiều có độ lệch chuẩn lớn nhất (sigma_max).
        Nếu sigma_max > theta_s và cụm đủ lớn -> tách tâm thành
        c + gamma*sigma_max  và  c - gamma*sigma_max (dọc theo chiều đó)."""
        k = len(centers)
        # độ lệch chuẩn từng chiều của từng cụm
        sigma = np.zeros_like(centers)
        for j in range(k):
            sigma[j] = X[labels == j].std(axis=0)
        # khoảng cách trung bình từ điểm tới tâm của cụm nó (toàn cục & từng cụm)
        dist = np.linalg.norm(X - centers[labels], axis=1)
        d_j = np.bincount(labels, weights=dist, minlength=k) / counts
        d_all = dist.mean()

        gamma = 0.5
        new_centers, n_split = [], 0
        order = np.argsort(-sigma.max(axis=1))          # cụm "loãng" nhất xét trước
        to_split = set()
        for j in order:
            enough_points = counts[j] > 2 * (self.theta_n + 1)
            # tách khi cụm loãng hơn trung bình, hoặc khi đang có quá ít cụm
            crowded = d_j[j] > d_all or k <= self.k_init / 2
            if sigma[j].max() > self.theta_s and enough_points and crowded \
                    and k + len(to_split) < self.k_max:
                to_split.add(j)

        for j in range(k):
            if j in to_split:
                axis = np.argmax(sigma[j])
                delta = np.zeros(centers.shape[1])
                delta[axis] = gamma * sigma[j, axis]
                new_centers += [centers[j] + delta, centers[j] - delta]
                n_split += 1
            else:
                new_centers.append(centers[j])
        return np.array(new_centers), n_split

    # ------------------------------------------------------------------
    # GỘP cụm
    # ------------------------------------------------------------------
    def _merge(self, centers, counts):
        """Tính khoảng cách mọi cặp tâm. Cặp nào < theta_c thì gộp
        (ưu tiên cặp gần nhất, tối đa max_pairs cặp, mỗi cụm gộp 1 lần).
        Tâm mới = trung bình có trọng số theo số điểm."""
        k = len(centers)
        pairs = []
        for i in range(k):
            for j in range(i + 1, k):
                d = np.linalg.norm(centers[i] - centers[j])
                if d < self.theta_c:
                    pairs.append((d, i, j))
        pairs.sort()

        used, merged, n_merge = set(), [], 0
        for d, i, j in pairs:
            if n_merge >= self.max_pairs or k - n_merge <= self.k_min:
                break
            if i in used or j in used:
                continue
            c = (counts[i] * centers[i] + counts[j] * centers[j]) / (counts[i] + counts[j])
            merged.append(c)
            used |= {i, j}
            n_merge += 1
        kept = [centers[j] for j in range(k) if j not in used]
        return np.array(kept + merged), n_merge

    # ------------------------------------------------------------------
    # Vòng lặp chính
    # ------------------------------------------------------------------
    def fit(self, X):
        X = np.asarray(X, dtype=np.float64)
        centers = self._init_centers(X)
        self.history_, self.snapshots_ = [], []

        for it in range(1, self.max_iter + 1):
            old_k, old_centers = len(centers), centers.copy()
            events = []

            # 1) GÁN CỤM
            labels = self._assign(X, centers)

            # 2) LOẠI các cụm quá nhỏ rồi gán lại
            counts = np.bincount(labels, minlength=len(centers))
            keep = counts >= max(self.theta_n, 1)
            if not keep.any():
                keep[np.argmax(counts)] = True
            if not keep.all():
                events.append(f"loại {int((~keep).sum())}")
                centers = centers[keep]
                labels = self._assign(X, centers)

            # 3) CẬP NHẬT TÂM
            centers, counts = self._update(X, labels, len(centers))
            sse = float(((X - centers[labels]) ** 2).sum())

            # lưu ảnh chụp (nhãn + tâm) trước khi tách/gộp để minh hoạ từng vòng lặp
            self.snapshots_.append((centers.copy(), labels.copy()))

            # 4) QUYẾT ĐỊNH TÁCH hay GỘP
            k = len(centers)
            n_split = n_merge = 0
            if it < self.max_iter:                      # vòng cuối chỉ để ổn định tâm
                if k <= self.k_init / 2 and k < self.k_max:
                    mode = "split"
                elif k >= 2 * self.k_init or (it % 2 == 0 and k > self.k_min):
                    mode = "merge"
                else:
                    mode = "split" if k < self.k_max else "merge"
                if mode == "split":
                    centers, n_split = self._split(X, centers, labels, counts)
                else:
                    centers, n_merge = self._merge(centers, counts)
            if n_split:
                events.append(f"tách {n_split}")
            if n_merge:
                events.append(f"gộp {n_merge}")

            # 5) KIỂM TRA HỘI TỤ
            changed = bool(events) or len(centers) != old_k
            shift = float("inf") if changed else \
                float(np.linalg.norm(centers - old_centers, axis=1).max())

            self.history_.append(dict(iter=it, k_before=k, k=len(centers), sse=sse,
                                      shift=shift, events=", ".join(events) or "-"))
            if self.verbose:
                s = "  -  " if shift == float("inf") else f"{shift:6.2f}"
                print(f"  [ISODATA] it={it:2d}  K={len(centers):2d}  "
                      f"SSE={sse:12.1f}  dịch tâm={s}  sự kiện: {self.history_[-1]['events']}")
            if not changed and shift < self.eps:
                break

        # Ổn định lần cuối: gán + cập nhật tâm với các tâm cuối cùng
        labels = self._assign(X, centers)
        keep = np.bincount(labels, minlength=len(centers)) > 0
        centers = centers[keep]
        labels = self._assign(X, centers)
        self.centers_, _ = self._update(X, labels, len(centers))
        self.labels_ = labels
        return self
