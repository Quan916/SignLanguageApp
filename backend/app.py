import socket
import sys

import config
from db import FirestoreService
from flask import Flask, jsonify, request, send_from_directory
from model_service import SignLanguageModel
from routes import api

def port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0

def create_app() -> Flask:
    index_file = config.FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise FileNotFoundError(f"Không tìm thấy giao diện: {index_file}")

    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
    app.config["MAX_UPLOAD_MB"] = config.MAX_UPLOAD_MB

    app.extensions["sign_model"] = SignLanguageModel(
        config.MODEL_PATH, config.LABELS, config.IMG_SIZE,
        config.TOP_K, config.LOW_CONFIDENCE, config.PREVIEW_SCALE,
    )
    print(f"Đã nạp model: {config.MODEL_PATH}")

    db_service = FirestoreService(
        credentials_path=config.FIREBASE_CREDENTIALS_PATH,
        project_id=config.FIRESTORE_PROJECT_ID,
        database_id=config.FIRESTORE_DATABASE_ID,
        emulator_host=config.FIRESTORE_EMULATOR_HOST,
        timeout_sec=config.DB_TIMEOUT_SEC,
    )
    app.extensions["firestore"] = db_service
    db_status = db_service.status()
    if db_status["connected"]:
        print(f"Đã kết nối Cloud Firestore ({db_status['db_name']})")
    else:
        print(f"Cảnh báo: Chưa kết nối được Cloud Firestore ({db_status['error']})")

    app.register_blueprint(api)

    @app.get("/")
    def index():
        return send_from_directory(config.FRONTEND_DIR, "index.html")

    @app.get("/<path:filename>")
    def frontend_files(filename):
        return send_from_directory(config.FRONTEND_DIR, filename)

    @app.after_request
    def add_cors(resp):
        origin = request.headers.get("Origin")
        if origin and ("*" in config.CORS_ORIGINS or origin in config.CORS_ORIGINS):
            resp.headers["Access-Control-Allow-Origin"] = origin
            resp.headers["Vary"] = "Origin"
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return resp

    @app.errorhandler(404)
    def not_found(_):
        return jsonify(error="Không tìm thấy đường dẫn."), 404

    @app.errorhandler(405)
    def not_allowed(_):
        return jsonify(error="Phương thức không được hỗ trợ."), 405

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error=f"Ảnh quá lớn (tối đa {config.MAX_UPLOAD_MB} MB)."), 413

    @app.errorhandler(500)
    def server_error(_):
        return jsonify(error="Lỗi máy chủ khi xử lý ảnh."), 500

    return app

if __name__ == "__main__":
    if port_in_use(config.HOST, config.PORT):
        sys.exit(
            f"\nCổng {config.PORT} đang bị một tiến trình khác chiếm (có thể là server cũ chưa tắt).\n"
            f"Tắt nó rồi chạy lại:\n"
            f"  netstat -ano | findstr :{config.PORT}\n"
            f"  taskkill /PID <số PID ở cột cuối> /F\n"
        )

    app = create_app()
    print(f"\nMở trình duyệt: http://{config.HOST}:{config.PORT}/\n")
    app.run(host=config.HOST, port=config.PORT, debug=False)
