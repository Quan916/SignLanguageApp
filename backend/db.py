from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google.api_core.exceptions import GoogleAPIError
from google.auth.credentials import AnonymousCredentials
from google.auth.exceptions import DefaultCredentialsError
from google.cloud import firestore
from google.cloud.firestore import FieldFilter
from google.oauth2 import service_account

def _utc_now() -> datetime:
    return datetime.now(timezone.utc)

def _serialize_doc(doc_id: str, data: dict[str, Any] | None) -> dict[str, Any]:
    out = dict(data or {})
    out["id"] = doc_id
    for key, val in out.items():
        if isinstance(val, datetime):
            dt = val if val.tzinfo else val.replace(tzinfo=timezone.utc)
            out[key] = dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return out

def create_firestore_client(
    credentials_path: str = "",
    project_id: str = "",
    database_id: str = "(default)",
    emulator_host: str = "",
) -> tuple[firestore.Client | None, str, str | None]:
    emu = (emulator_host or os.environ.get("FIRESTORE_EMULATOR_HOST", "")).strip()
    db_id = (database_id or "(default)").strip() or "(default)"
    proj = (project_id or "").strip()

    if emu:
        os.environ["FIRESTORE_EMULATOR_HOST"] = emu
        resolved_proj = proj or "sign-language-app-local"
        client = firestore.Client(
            project=resolved_proj,
            database=db_id,
            credentials=AnonymousCredentials(),
        )
        return client, resolved_proj, None

    cred_path = (credentials_path or "").strip()
    if cred_path:
        path_obj = Path(cred_path)
        if not path_obj.exists():
            return None, proj, f"Không tìm thấy file Service Account: {path_obj}"
        try:
            creds = service_account.Credentials.from_service_account_file(str(path_obj))
            resolved_proj = proj or getattr(creds, "project_id", "") or ""
            if not resolved_proj:
                return None, "", "File Service Account thiếu project_id và chưa đặt FIRESTORE_PROJECT_ID."
            client = firestore.Client(project=resolved_proj, database=db_id, credentials=creds)
            return client, resolved_proj, None
        except Exception as exc:
            return None, proj, f"Lỗi đọc Service Account JSON: {exc}"

    env_gac = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if env_gac:
        if not Path(env_gac).exists():
            return None, proj, f"Không tìm thấy GOOGLE_APPLICATION_CREDENTIALS: {env_gac}"
        try:
            client = firestore.Client(project=proj or None, database=db_id)
            return client, str(client.project or proj), None
        except Exception as exc:
            return None, proj, f"Lỗi khởi tạo Firestore ADC: {exc}"

    if proj:
        try:
            client = firestore.Client(project=proj, database=db_id)
            return client, str(client.project or proj), None
        except (DefaultCredentialsError, Exception) as exc:
            return None, proj, f"Chưa có thông tin xác thực Firebase/GCP: {exc}"

    return (
        None,
        "",
        "Chưa cấu hình Firebase/Firestore (cần FIREBASE_CREDENTIALS_PATH hoặc FIRESTORE_EMULATOR_HOST).",
    )

class FirestoreService:

    PREDICTIONS_COL = "predictions"
    SAMPLES_COL = "sign_mnist_samples"
    LABELS_COL = "sign_labels"
    METADATA_COL = "metadata"
    STATS_DOC = "predictions_stats"

    def __init__(
        self,
        credentials_path: str = "",
        project_id: str = "",
        database_id: str = "(default)",
        emulator_host: str = "",
        timeout_sec: float = 3.0,
    ):
        self.credentials_path = credentials_path
        self.project_id = project_id
        self.database_id = (database_id or "(default)").strip() or "(default)"
        self.emulator_host = emulator_host
        self.timeout_sec = float(timeout_sec)
        self._client: firestore.Client | None = None
        self._verified = False
        self.last_error: str | None = None
        self._connect(verify=True)

    def _connect(self, verify: bool = False) -> bool:
        if self._client is None:
            client, resolved_proj, err = create_firestore_client(
                credentials_path=self.credentials_path,
                project_id=self.project_id,
                database_id=self.database_id,
                emulator_host=self.emulator_host,
            )
            if err or client is None:
                self.last_error = err or "Không thể khởi tạo Firestore client."
                self._client = None
                self._verified = False
                return False
            self._client = client
            if resolved_proj:
                self.project_id = resolved_proj

        if verify or not self._verified:
            try:
                list(
                    self._client.collection(self.LABELS_COL)
                    .limit(1)
                    .stream(timeout=self.timeout_sec)
                )
                self._verified = True
                self.last_error = None
                return True
            except Exception as exc:
                self.last_error = str(exc)
                self._verified = False
                return False
        return True

    @property
    def db(self) -> firestore.Client | None:
        if self._client is None or not self._verified:
            if not self._connect(verify=True):
                return None
        return self._client

    def status(self) -> dict[str, Any]:
        ok = self._connect(verify=True)
        db_label = f"{self.project_id}/{self.database_id}" if self.project_id else self.database_id
        return {
            "connected": ok,
            "db_name": db_label,
            "project_id": self.project_id or None,
            "database_id": self.database_id,
            "emulator": bool(self.emulator_host or os.environ.get("FIRESTORE_EMULATOR_HOST")),
            "error": None if ok else self.last_error,
        }

    def _stats_ref(self, db: firestore.Client):
        return db.collection(self.METADATA_COL).document(self.STATS_DOC)

    def _adjust_prediction_stats(
        self,
        db: firestore.Client,
        letter: str,
        confidence: float,
        delta: int,
    ) -> None:
        stats_ref = self._stats_ref(db)
        transaction = db.transaction()

        @firestore.transactional
        def _update(tx):
            snap = stats_ref.get(transaction=tx)
            data = snap.to_dict() if snap.exists else {}
            total = max(0, int(data.get("total", 0)) + delta)
            by_letter = dict(data.get("by_letter") or {})
            entry = dict(by_letter.get(letter) or {"count": 0, "conf_sum": 0.0})

            new_count = max(0, int(entry.get("count", 0)) + delta)
            new_sum = max(0.0, float(entry.get("conf_sum", 0.0)) + (delta * confidence))
            if new_count == 0:
                by_letter.pop(letter, None)
            else:
                by_letter[letter] = {"count": new_count, "conf_sum": round(new_sum, 6)}

            tx.set(
                stats_ref,
                {
                    "total": total,
                    "by_letter": by_letter,
                    "updated_at": _utc_now(),
                },
            )

        _update(transaction)

    def save_prediction(
        self,
        result: dict[str, Any],
        source: str = "upload",
        filename: str | None = None,
    ) -> str | None:
        db = self.db
        if db is None:
            return None
        letter = str(result["letter"])
        confidence = float(result["confidence"])
        doc = {
            "letter": letter,
            "confidence": confidence,
            "top3": result.get("top3", []),
            "low_confidence": bool(result.get("low_confidence", False)),
            "source": source,
            "filename": filename,
            "created_at": _utc_now(),
        }
        try:
            _, doc_ref = db.collection(self.PREDICTIONS_COL).add(doc)
            self._adjust_prediction_stats(db, letter, confidence, delta=1)
            self.last_error = None
            return doc_ref.id
        except GoogleAPIError as exc:
            self.last_error = str(exc)
            return None
        except Exception as exc:
            self.last_error = str(exc)
            return None

    def get_predictions(
        self,
        limit: int = 20,
        letter: str | None = None,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        db = self.db
        if db is None:
            return []
        limit = max(1, min(int(limit), 100))
        query = db.collection(self.PREDICTIONS_COL)
        if letter:
            query = query.where(filter=FieldFilter("letter", "==", letter.upper()))
        if source:
            query = query.where(filter=FieldFilter("source", "==", source))
        query = query.order_by("created_at", direction=firestore.Query.DESCENDING).limit(limit)
        try:
            docs = query.stream(timeout=self.timeout_sec)
            self.last_error = None
            return [_serialize_doc(doc.id, doc.to_dict()) for doc in docs]
        except Exception as exc:
            self.last_error = str(exc)
            return []

    def delete_prediction(self, pred_id: str) -> bool:
        db = self.db
        if db is None or not pred_id or "/" in pred_id:
            return False
        doc_ref = db.collection(self.PREDICTIONS_COL).document(pred_id)
        try:
            snap = doc_ref.get(timeout=self.timeout_sec)
            if not snap.exists:
                return False
            data = snap.to_dict() or {}
            doc_ref.delete()
            if data.get("letter"):
                self._adjust_prediction_stats(
                    db,
                    str(data["letter"]),
                    float(data.get("confidence", 0.0)),
                    delta=-1,
                )
            self.last_error = None
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False

    def clear_predictions(self) -> int:
        db = self.db
        if db is None:
            return 0
        deleted = 0
        try:
            col = db.collection(self.PREDICTIONS_COL)
            while True:
                docs = list(col.limit(400).stream(timeout=self.timeout_sec))
                if not docs:
                    break
                batch = db.batch()
                for doc in docs:
                    batch.delete(doc.reference)
                batch.commit()
                deleted += len(docs)

            self._stats_ref(db).set(
                {"total": 0, "by_letter": {}, "updated_at": _utc_now()}
            )
            self.last_error = None
            return deleted
        except Exception as exc:
            self.last_error = str(exc)
            return deleted

    def get_dataset_samples(
        self,
        split: str | None = None,
        letter: str | None = None,
        limit: int = 20,
        include_pixels: bool = False,
    ) -> list[dict[str, Any]]:
        db = self.db
        if db is None:
            return []
        limit = max(1, min(int(limit), 100))
        query = db.collection(self.SAMPLES_COL)
        if split in ("train", "test"):
            query = query.where(filter=FieldFilter("split", "==", split))
        if letter:
            query = query.where(filter=FieldFilter("letter", "==", letter.upper()))
        if not include_pixels:
            query = query.select(["split", "row_index", "label_id", "letter", "image_size", "imported_at"])
        query = query.limit(limit)
        try:
            docs = query.stream(timeout=self.timeout_sec)
            self.last_error = None
            return [_serialize_doc(doc.id, doc.to_dict()) for doc in docs]
        except Exception as exc:
            self.last_error = str(exc)
            return []

    def _rebuild_prediction_stats(self, db: firestore.Client) -> dict[str, Any]:
        total = 0
        by_letter: dict[str, dict[str, Any]] = {}
        for doc in db.collection(self.PREDICTIONS_COL).select(["letter", "confidence"]).stream():
            data = doc.to_dict() or {}
            letter = data.get("letter")
            if not letter:
                continue
            conf = float(data.get("confidence", 0.0))
            total += 1
            entry = by_letter.setdefault(str(letter), {"count": 0, "conf_sum": 0.0})
            entry["count"] += 1
            entry["conf_sum"] = round(entry["conf_sum"] + conf, 6)

        payload = {"total": total, "by_letter": by_letter, "updated_at": _utc_now()}
        self._stats_ref(db).set(payload)
        return payload

    def get_stats(self) -> dict[str, Any]:
        db = self.db
        if db is None:
            return {
                "connected": False,
                "error": self.last_error,
                "predictions_total": 0,
                "predictions_by_letter": [],
                "dataset": {"train": 0, "test": 0, "total": 0},
                "labels_count": 0,
            }

        try:
            stats_snap = self._stats_ref(db).get(timeout=self.timeout_sec)
            if stats_snap.exists:
                stats_data = stats_snap.to_dict() or {}
            else:
                stats_data = self._rebuild_prediction_stats(db)

            predictions_total = int(stats_data.get("total", 0))
            by_letter_map = stats_data.get("by_letter") or {}
            predictions_by_letter = sorted(
                [
                    {
                        "letter": letter,
                        "count": int(info.get("count", 0)),
                        "avg_confidence": round(
                            float(info.get("conf_sum", 0.0)) / max(1, int(info.get("count", 1))),
                            4,
                        ),
                    }
                    for letter, info in by_letter_map.items()
                    if int(info.get("count", 0)) > 0
                ],
                key=lambda x: (-x["count"], x["letter"]),
            )[:10]

            train_count = 0
            test_count = 0
            labels_count = 0
            for doc in db.collection(self.LABELS_COL).stream(timeout=self.timeout_sec):
                labels_count += 1
                ldata = doc.to_dict() or {}
                train_count += int(ldata.get("train_count", 0))
                test_count += int(ldata.get("test_count", 0))

            db_label = f"{self.project_id}/{self.database_id}" if self.project_id else self.database_id
            return {
                "connected": True,
                "db_name": db_label,
                "predictions_total": predictions_total,
                "predictions_by_letter": predictions_by_letter,
                "dataset": {
                    "train": train_count,
                    "test": test_count,
                    "total": train_count + test_count,
                },
                "labels_count": labels_count,
            }
        except Exception as exc:
            self.last_error = str(exc)
            return {
                "connected": False,
                "error": self.last_error,
                "predictions_total": 0,
                "predictions_by_letter": [],
                "dataset": {"train": 0, "test": 0, "total": 0},
                "labels_count": 0,
            }
