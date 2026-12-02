"""
make_sample_images.py - Tạo vài ảnh mẫu tổng hợp vào thư mục images/.
(Bạn có thể tự bỏ ảnh của mình vào images/ - .jpg/.png đều được.)
Chạy:  python make_sample_images.py
"""
import os
import cv2
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
H, W = 300, 400
rng = np.random.default_rng(1)


def noise(img, s=6):
    n = rng.normal(0, s, img.shape)
    return np.clip(img.astype(np.float64) + n, 0, 255).astype(np.uint8)


def phong_canh():
    """Bầu trời (gradient) + mặt trời + núi + đồng cỏ + hồ nước."""
    img = np.zeros((H, W, 3), np.uint8)
    for y in range(H):                                   # trời: xanh đậm -> xanh nhạt
        t = y / H
        img[y] = (255 - 60 * t, 200 - 20 * t, 90 + 30 * t)   # BGR
    cv2.circle(img, (320, 60), 30, (80, 220, 255), -1)       # mặt trời
    mountain = np.array([[0, 190], [90, 90], [170, 180], [250, 110], [W, 190],
                         [W, 210], [0, 210]], np.int32)
    cv2.fillPoly(img, [mountain], (110, 100, 95))            # núi xám
    cv2.rectangle(img, (0, 200), (W, 255), (50, 160, 60), -1)  # đồng cỏ
    cv2.rectangle(img, (0, 255), (W, H), (170, 110, 40), -1)   # hồ nước
    cv2.ellipse(img, (110, 230), (60, 18), 0, 0, 360, (40, 120, 40), -1)
    return noise(cv2.GaussianBlur(img, (0, 0), 1.2))


def hoa_qua():
    """Vài quả tròn nhiều màu trên nền bàn."""
    img = np.full((H, W, 3), (150, 170, 190), np.uint8)
    img[:, :] = img[:, :] * 0.9
    img[200:, :] = (60, 90, 130)                             # mặt bàn nâu
    for (cx, cy, r, col) in [(90, 170, 50, (40, 40, 220)),    # táo đỏ
                             (200, 160, 55, (40, 190, 250)),  # cam/vàng
                             (310, 175, 45, (60, 180, 60)),   # táo xanh
                             (150, 240, 35, (200, 60, 120))]: # nho tím
        cv2.circle(img, (cx + 4, cy + 6), r, (30, 40, 60), -1)   # bóng đổ
        cv2.circle(img, (cx, cy), r, col, -1)
        cv2.circle(img, (cx - r // 3, cy - r // 3), r // 4,
                   tuple(min(255, c + 70) for c in col), -1)      # điểm sáng
    return noise(cv2.GaussianBlur(img, (0, 0), 1.0))


def hinh_hoc():
    """Các khối màu đơn giản: dễ nhìn kết quả đúng/sai."""
    img = np.full((H, W, 3), (235, 235, 235), np.uint8)
    cv2.rectangle(img, (30, 30), (180, 140), (200, 60, 60), -1)
    cv2.circle(img, (290, 90), 60, (50, 50, 200), -1)
    cv2.fillPoly(img, [np.array([[60, 270], [190, 270], [125, 160]])], (60, 190, 70))
    cv2.rectangle(img, (230, 190), (370, 270), (40, 200, 230), -1)
    return noise(img, 8)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, fn in [("phong_canh", phong_canh), ("hoa_qua", hoa_qua), ("hinh_hoc", hinh_hoc)]:
        path = os.path.join(OUT, name + ".png")
        cv2.imwrite(path, fn())
        print("Đã tạo", path)
