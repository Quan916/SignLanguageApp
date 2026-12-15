from flask import Blueprint, current_app, jsonify, request

from model_service import InvalidImageError

api = Blueprint("api", __name__, url_prefix="/api")

def _service():
    return current_app.extensions["sign_model"]

def _db():
    return current_app.extensions.get("firestore")

@api.get("/health")
def health():
    db = _db()
    db_status = db.status() if db else {"connected": False, "error": "Chưa khởi tạo"}
    return jsonify(status="ok", firestore=db_status, database=db_status)

@api.get("/info")
def info():
    svc = _service()
    db = _db()
    db_status = db.status() if db else {"connected": False}
    return jsonify(
        model=svc.name,
        labels=svc.labels,
        max_upload_mb=current_app.config["MAX_UPLOAD_MB"],
        low_confidence=svc.low_confidence,
        firestore=db_status,
        database=db_status,
    )

@api.post("/predict")
def predict():
    file = request.files.get("image")
    if file is None or file.filename == "":
        return jsonify(error="Chưa có ảnh. Hãy chọn một file ảnh."), 400

    try:
        result = _service().predict(file.read())
    except InvalidImageError as e:
        return jsonify(error=str(e)), 400

    should_save = request.form.get("save", "true").lower() != "false"
    source = request.form.get("source", "upload")
    if source == "webcam_live" and result.get("low_confidence"):
        should_save = False
    db = _db()
    if should_save and db is not None:
        saved_id = db.save_prediction(result, source=source, filename=file.filename)
        if saved_id:
            result["saved_id"] = saved_id

    return jsonify(result)

@api.get("/history")
def history():
    db = _db()
    if db is None:
        return jsonify(items=[], connected=False)
    limit = request.args.get("limit", default=20, type=int)
    letter = request.args.get("letter")
    source = request.args.get("source")
    items = db.get_predictions(limit=limit, letter=letter, source=source)
    return jsonify(items=items, connected=db.last_error is None)

@api.delete("/history")
def clear_history():
    db = _db()
    if db is None:
        return jsonify(error="Cloud Firestore chưa sẵn sàng."), 503
    deleted = db.clear_predictions()
    return jsonify(deleted=deleted)

@api.delete("/history/<pred_id>")
def delete_history_item(pred_id: str):
    db = _db()
    if db is None:
        return jsonify(error="Cloud Firestore chưa sẵn sàng."), 503
    if not db.delete_prediction(pred_id):
        return jsonify(error="Không tìm thấy bản ghi cần xóa."), 404
    return jsonify(deleted=1, id=pred_id)

@api.get("/stats")
def stats():
    db = _db()
    if db is None:
        return jsonify(connected=False)
    return jsonify(db.get_stats())

@api.get("/dataset")
def dataset_samples():
    db = _db()
    if db is None:
        return jsonify(items=[], connected=False)
    split = request.args.get("split")
    letter = request.args.get("letter")
    limit = request.args.get("limit", default=20, type=int)
    include_pixels = request.args.get("include_pixels", "false").lower() == "true"
    items = db.get_dataset_samples(
        split=split,
        letter=letter,
        limit=limit,
        include_pixels=include_pixels,
    )
    return jsonify(items=items)
