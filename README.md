# SignLanguageApp

Ứng dụng web nhận diện ngôn ngữ ký hiệu (Sign Language MNIST – 24 chữ cái tiếng Anh từ A đến Y, trừ J) sử dụng mô hình Deep Learning (Keras/TensorFlow), Flask backend, giao diện web hỗ trợ tải ảnh hoặc dùng webcam, và tích hợp lưu trữ Cloud Firestore.

## Cấu trúc thư mục

```text
SignLanguageApp/
├── backend/                        # Backend API (Flask) & dịch vụ nhận diện
│   ├── app.py                      # Điểm khởi chạy server, nạp model, kết nối Firestore & phục vụ frontend
│   ├── config.py                   # Cấu hình đường dẫn, tham số model, biến môi trường (.env), host/port
│   ├── routes.py                   # Định nghĩa các REST API (/api/health, /api/info, /api/predict, ...)
│   ├── model_service.py            # Nạp model .keras và xử lý tiền xử lý ảnh + dự đoán
│   ├── db.py                       # Dịch vụ kết nối và thao tác với Cloud Firestore
│   ├── import_data.py              # Script import dữ liệu CSV vào Cloud Firestore
│   └── requirements.txt            # Danh sách thư viện Python cần thiết
├── frontend/                       # Giao diện người dùng (HTML/CSS/JS thuần)
│   ├── index.html                  # Trang web chính
│   ├── css/
│   │   ├── base.css                # Style cơ bản, bố cục chung
│   │   └── components.css          # Style cho các thành phần giao diện
│   └── js/
│       ├── config.js               # Cấu hình API_BASE_URL
│       ├── api.js                  # Hàm gọi REST API tới backend
│       ├── main.js                 # Khởi tạo và điều phối sự kiện chính
│       ├── ui.js                   # Cập nhật hiển thị kết quả và trạng thái UI
│       ├── uploader.js             # Xử lý tải ảnh lên để nhận diện
│       └── webcam.js               # Xử lý chụp/nhận diện từ webcam
├── models/                         # Các mô hình đã huấn luyện
│   ├── sign_language_cnn_model.keras   # Mô hình CNN (mặc định khi chạy backend)
│   └── sign_language_dnn_model.keras   # Mô hình DNN
├── data/                           # Bộ dữ liệu Sign Language MNIST & ảnh minh họa
│   ├── sign_mnist_train.csv
│   ├── sign_mnist_test.csv
│   ├── sign_mnist_train_augmented.csv
│   ├── amer_sign2.png
│   ├── amer_sign3.png
│   └── sign_language_samples.png
├── notebooks/                      # Jupyter Notebooks huấn luyện & đánh giá
│   ├── model_training.ipynb        # Huấn luyện mô hình
│   └── model_testing.ipynb         # Kiểm thử mô hình
├── firebase.json                   # Cấu hình Firebase Firestore
├── firestore.rules                 # Quy tắc bảo mật Firestore
├── firestore.indexes.json          # Cấu hình index Firestore
└── .firebaserc                     # Liên kết project Firebase
```

## Cách chạy

### 1. Yêu cầu môi trường
- Python 3.10 trở lên (khuyến nghị Python 3.11 hoặc 3.12 để tương thích tốt với `tensorflow>=2.16`).
- (Tùy chọn) Tài khoản/khóa dịch vụ Firebase nếu muốn lưu dữ liệu lên Cloud Firestore.

### 2. Cài đặt thư viện
Mở terminal tại thư mục gốc `SignLanguageApp`, di chuyển vào `backend` và tạo/kích hoạt môi trường ảo:

```powershell
cd backend
python -m venv venv
```

Kích hoạt môi trường ảo:
- **Windows (PowerShell):**
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
- **Windows (CMD):**
  ```cmd
  venv\Scripts\activate.bat
  ```
- **macOS / Linux:**
  ```bash
  source venv/bin/activate
  ```

Cài đặt các thư viện cần thiết:

```bash
pip install -r requirements.txt
```

### 3. Cấu hình (tùy chọn)
- **Chạy cơ bản (không cần Firestore):** Có thể bỏ qua bước này. Nếu chưa cấu hình Firestore, backend vẫn khởi động bình thường để nhận diện ảnh và hiển thị cảnh báo chưa kết nối DB.
- **Kết nối Cloud Firestore:** Đặt file khóa dịch vụ `firebase-service-account.json` vào thư mục `backend/`, hoặc tạo file `backend/.env` để tùy chỉnh các biến môi trường như:
  - `FIREBASE_CREDENTIALS_PATH`
  - `FIRESTORE_PROJECT_ID`
  - `FIRESTORE_DATABASE_ID`
  - `FIRESTORE_EMULATOR_HOST`
  - `MODEL_PATH` (mặc định dùng `models/sign_language_cnn_model.keras`)
  - `HOST` (mặc định `127.0.0.1`), `PORT` (mặc định `5000`)

### 4. Khởi động ứng dụng
Tại thư mục `backend` (đã kích hoạt `venv`), chạy:

```bash
python app.py
```

Sau khi server khởi động thành công, mở trình duyệt và truy cập:

```text
http://127.0.0.1:5000/
```

> **Lưu ý:** Nếu mở `frontend/index.html` bằng Live Server (cổng `5500`), giao diện sẽ tự động gọi API tới `http://127.0.0.1:5000` (vẫn cần chạy `python app.py` song song).

### 5. Một số lệnh bổ sung (tùy chọn)
- **Import dữ liệu CSV lên Firestore:**
  ```bash
  cd backend
  python import_data.py
  ```
- **Giải phóng cổng 5000 trên Windows (nếu báo cổng đang bị chiếm):**
  ```powershell
  netstat -ano | findstr :5000
  taskkill /PID <PID> /F
  ```
