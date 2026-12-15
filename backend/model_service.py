import base64
from pathlib import Path

import cv2
import numpy as np
from keras.models import load_model

class InvalidImageError(ValueError):
    pass

class SignLanguageModel:
    def __init__(self, model_path: Path, labels: list, img_size: int = 28,
                 top_k: int = 3, low_confidence: float = 0.6, preview_scale: int = 8):
        model_path = Path(model_path)
        if not model_path.exists():
            raise FileNotFoundError(f"Không tìm thấy model: {model_path}")

        self.model = load_model(model_path)
        self.name = model_path.name
        self.labels = labels
        self.img_size = img_size
        self.top_k = top_k
        self.low_confidence = low_confidence
        self.preview_scale = preview_scale

        out_dim = self.model.output_shape[-1]
        if out_dim != len(labels):
            raise ValueError(f"Model có {out_dim} đầu ra nhưng có {len(labels)} nhãn - kiểm tra lại LABELS.")

    def preprocess_cv2(self, img: np.ndarray):
        if img is None or img.size == 0:
            raise InvalidImageError("Dữ liệu ảnh trống hoặc không hợp lệ.")

        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img

        h, w = gray.shape
        side = min(h, w)
        y0, x0 = (h - side) // 2, (w - side) // 2
        square = gray[y0:y0 + side, x0:x0 + side]

        small = cv2.resize(square, (self.img_size, self.img_size), interpolation=cv2.INTER_AREA)
        tensor = (small.astype(np.float32) / 255.0).reshape(1, self.img_size, self.img_size, 1)
        return small, tensor

    def preprocess(self, image_bytes: bytes):
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        gray = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
        if gray is None:
            raise InvalidImageError("Không đọc được ảnh. Hãy dùng file JPG, PNG, WEBP hoặc BMP hợp lệ.")
        return self.preprocess_cv2(gray)

    def _to_data_uri(self, gray_img: np.ndarray) -> str:
        big = cv2.resize(gray_img, None, fx=self.preview_scale, fy=self.preview_scale,
                         interpolation=cv2.INTER_NEAREST)
        _, buf = cv2.imencode(".png", big)
        return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode()

    def predict_cv2(self, img: np.ndarray) -> dict:
        small, tensor = self.preprocess_cv2(img)
        probs = self.model.predict(tensor, verbose=0)[0]
        order = np.argsort(probs)[::-1][: self.top_k]
        top = [{"letter": self.labels[i], "confidence": round(float(probs[i]), 4)} for i in order]
        return {
            "letter": top[0]["letter"],
            "confidence": top[0]["confidence"],
            "top3": top,
            "low_confidence": top[0]["confidence"] < self.low_confidence,
            "processed_image": self._to_data_uri(small),
            "small_gray": small,
        }

    def predict(self, image_bytes: bytes) -> dict:
        small, tensor = self.preprocess(image_bytes)
        probs = self.model.predict(tensor, verbose=0)[0]
        order = np.argsort(probs)[::-1][: self.top_k]
        top = [{"letter": self.labels[i], "confidence": round(float(probs[i]), 4)} for i in order]
        return {
            "letter": top[0]["letter"],
            "confidence": top[0]["confidence"],
            "top3": top,
            "low_confidence": top[0]["confidence"] < self.low_confidence,
            "processed_image": self._to_data_uri(small),
        }
