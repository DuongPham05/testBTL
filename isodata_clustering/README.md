# Phân cụm ảnh bằng thuật toán ISODATA (so sánh với K-Means)

Bài tập lớn / thi cuối kỳ. Chạy bằng Python + OpenCV trong VS Code.

## Yêu cầu đề tài → nằm ở đâu trong code

| Yêu cầu | File / hàm |
|---|---|
| Bước **gán cụm** | `isodata.py` → `ISODATA._assign` |
| Bước **cập nhật tâm** | `isodata.py` → `ISODATA._update` |
| **Tách** cụm | `isodata.py` → `ISODATA._split` |
| **Gộp** cụm (và loại cụm quá nhỏ) | `isodata.py` → `ISODATA._merge`, bước "loại" trong `fit` |
| **Histogram** phân tích từng cụm | `histogram_analysis.py` (dùng `cv2.calcHist` + mặt nạ cụm) |
| **So sánh K-Means** | `kmeans_baseline.py` (`cv2.kmeans`), `metrics.py`, `main.py` |

## Cài đặt & chạy

```bash
cd isodata_clustering
pip install -r requirements.txt
python make_sample_images.py        # (tuỳ chọn) tạo lại 3 ảnh mẫu trong images/
python main.py                      # chạy tất cả ảnh trong images/
python main.py --image images/hoa_qua.png --show     # hiện cửa sổ OpenCV
python main.py --image anh_cua_ban.jpg --k-init 5 --theta-s 15 --theta-c 12
```

Bỏ ảnh `.jpg/.png` của bạn vào `images/` là chạy được. Kết quả nằm ở `output/<tên ảnh>/`
và bảng tổng hợp `output/tong_hop.csv`.

## Thuật toán ISODATA (tóm tắt)

Giống K-Means nhưng **số cụm K tự thay đổi** trong lúc chạy. Mỗi vòng lặp:

1. **Gán cụm**: mỗi điểm ảnh (vector Lab 3 chiều) → tâm gần nhất.
2. **Loại**: cụm có ít hơn `theta_n` điểm bị bỏ, điểm của nó được gán lại.
3. **Cập nhật tâm**: tâm = trung bình các điểm trong cụm.
4. **Tách hoặc gộp** (quy tắc cơ bản):
   - K ≤ k_init/2 → tách; K ≥ 2·k_init → gộp; còn lại vòng lẻ tách, vòng chẵn gộp.
   - **Tách**: cụm có độ lệch chuẩn lớn nhất `σmax > theta_s` (và đủ điểm, và loãng hơn mức trung bình)
     → tâm `c` thành `c ± 0.5·σmax` theo chiều đó.
   - **Gộp**: hai tâm cách nhau `< theta_c` → gộp thành tâm trung bình có trọng số theo số điểm
     (tối đa `max_pairs` cặp/vòng).
5. **Dừng** khi không còn tách/gộp/loại và tâm dịch chuyển `< eps`, hoặc hết `max_iter`.

Giản lược so với ISODATA đầy đủ trong sách: không có bước "đổi sang chỉ gộp ở vòng cuối với
theta_c lớn dần", và tách theo đúng 1 chiều có σ lớn nhất.

### Tham số

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--k-init` | 4 | số cụm ban đầu |
| `--k-min`, `--k-max` | 2, 10 | chặn dưới / trên của K |
| `--theta-n-pct` | 0.5 | cụm ít hơn x% số điểm ảnh bị loại |
| `--theta-s` | 12 | ngưỡng σ để tách (đơn vị Lab) |
| `--theta-c` | 15 | ngưỡng khoảng cách tâm để gộp |
| `--max-pairs` | 2 | số cặp gộp tối đa mỗi vòng |
| `--max-iter` | 15 | số vòng tối đa |

Thử: `--k-init 8` để thấy cơ chế **gộp** hoạt động; `--theta-s` nhỏ → tách nhiều hơn;
`--theta-c` lớn → gộp nhiều hơn.

## Phân tích histogram

Với mỗi cụm dựng mặt nạ rồi `cv2.calcHist` chỉ trên các điểm ảnh của cụm:
- `histogram_*.png`: histogram xám toàn ảnh, tô theo cụm; và mỗi cụm một ô (cột xám = histogram xám,
  đường B/G/R = histogram từng kênh màu, tiêu đề ghi % điểm, đỉnh xám, độ lệch chuẩn xám σ).
- Cụm có histogram hẹp, một đỉnh → cụm "thuần". Histogram rộng/nhiều đỉnh → cụm lẫn nhiều vùng.

## So sánh với K-Means

`main.py` chạy 3 cấu hình trên cùng ảnh, cùng không gian màu:
1. **ISODATA** (K tự chọn).
2. **K-Means với K = K cuối của ISODATA** → so sánh công bằng cùng số cụm.
3. **K-Means với K = k_init** → mô phỏng việc phải đoán K trước.

Độ đo: SSE (nhỏ tốt), Silhouette (lớn tốt), Davies-Bouldin (nhỏ tốt), thời gian.

Kết quả trên 3 ảnh mẫu (`output/tong_hop.csv`):
- Khi cùng K, ISODATA và K-Means cho kết quả **gần như trùng nhau** vì ảnh mẫu có các vùng màu tách rõ:
  ISODATA không "phân cụm tốt hơn", ưu điểm của nó là **tự tìm K**.
- K-Means với K đoán thiếu (K=4 so với 5-6 vùng màu) bị gộp nhầm các vùng khác màu (ví dụ quả cam
  và quả táo xanh thành một cụm) nên SSE tăng gấp khoảng 2,7 đến 8 lần (tuỳ ảnh).
- ISODATA chậm hơn K-Means (cài đặt NumPy thuần so với `cv2.kmeans` viết bằng C++) và nhạy với các
  ngưỡng `theta_*`, phải chỉnh tay theo từng loại ảnh.

## Hạn chế (nên nêu trong báo cáo)

- Ảnh được thu nhỏ (cạnh dài 200px) và chỉ dùng màu Lab, chưa dùng thông tin vị trí điểm ảnh
  nên các điểm rải rác cùng màu vẫn thuộc cùng cụm.
- Kết quả phụ thuộc khởi tạo (đã dùng khởi tạo kiểu k-means++, `--seed` để lặp lại được) và các ngưỡng.
- Silhouette tính trên mẫu ngẫu nhiên 1500 điểm cho nhanh.
- Ảnh mẫu là ảnh tổng hợp nên hơi "dễ"; nên thử cả ảnh chụp thật có nhiễu và chuyển màu.

## Cấu trúc thư mục

```
isodata_clustering/
├── main.py                # chạy chính, tham số dòng lệnh, xuất hình/CSV
├── isodata.py             # thuật toán ISODATA
├── kmeans_baseline.py     # K-Means của OpenCV
├── histogram_analysis.py  # histogram từng cụm
├── metrics.py             # SSE, Silhouette, Davies-Bouldin
├── make_sample_images.py  # tạo ảnh mẫu
├── images/                # ảnh đầu vào
└── output/                # kết quả (tự sinh, không đưa lên git)
```
