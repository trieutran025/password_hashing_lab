# Password Hashing Evaluation Lab

Bộ sản phẩm này phục vụ đề tài **đánh giá và so sánh hiệu quả của các thuật toán lưu trữ mật khẩu người dùng** với ba thuật toán chính:

- PBKDF2-HMAC-SHA256
- bcrypt
- Argon2id

## 1. Mục đích

Sản phẩm hỗ trợ hai nhóm chức năng:

1. **Mô phỏng lưu trữ và xác thực mật khẩu** cho người dùng mẫu.
2. **Benchmark thực nghiệm** để đo thời gian băm, thời gian xác thực và mức tăng bộ nhớ trung bình.

## 2. Cấu trúc thư mục

- `main.py`: điểm vào dòng lệnh.
- `password_hashing_lab/algorithms.py`: cài đặt ba thuật toán.
- `password_hashing_lab/user_store.py`: lưu người dùng vào JSON.
- `password_hashing_lab/benchmark.py`: benchmark, biểu đồ và dashboard HTML.
- `data/users.json`: dữ liệu người dùng mẫu.
- `outputs/`: nơi lưu CSV, biểu đồ PNG và dashboard HTML.

## 3. Cài đặt

```bash
pip install -r requirements.txt
```

## 4. Cách chạy nhanh

### Xem cấu hình mặc định

```bash
python main.py show-config
```

### Tạo người dùng mẫu

```bash
python main.py register alice "P@ssw0rd2026!" --algo argon2id
python main.py register bob "BaoMatManh!2026" --algo pbkdf2
python main.py register carol "LegacyPass!2026" --algo bcrypt
```

### Đăng nhập thử

```bash
python main.py login alice "P@ssw0rd2026!"
```

### Chạy benchmark và sinh báo cáo trực quan

```bash
python main.py benchmark --output outputs --repetitions 5
```

Sau khi chạy xong, thư mục `outputs/` sẽ có:

- `benchmark_detail.csv`
- `benchmark_summary.csv`
- `benchmark_tuning.csv`
- `hash_time.png`
- `verify_time.png`
- `memory_usage.png`
- `tuning_hash_time.png`
- `dashboard.html`

## 5. Lưu ý kỹ thuật

- **bcrypt** chỉ hỗ trợ mật khẩu tối đa 72 byte UTF-8.
- **PBKDF2** trong bộ sản phẩm dùng cấu hình 600.000 vòng lặp HMAC-SHA256 để phù hợp với hướng dẫn thực hành hiện đại.
- **Argon2id** được cài với cấu hình 19 MiB, `t=2`, `p=1` để dễ so sánh với khuyến nghị tối thiểu phổ biến.

## 6. Gợi ý sử dụng trong báo cáo

- Dùng `benchmark_summary.csv` cho bảng tổng hợp chính.
- Dùng `benchmark_tuning.csv` để bàn về ảnh hưởng của tham số chi phí.
- Chèn `hash_time.png`, `verify_time.png`, `memory_usage.png` vào chương thực nghiệm.
