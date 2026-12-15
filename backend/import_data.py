from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import config
from db import FirestoreService, create_firestore_client

def clear_collection(db, collection_name: str, batch_size: int = 400) -> int:
    deleted = 0
    col = db.collection(collection_name)
    while True:
        docs = list(col.limit(batch_size).stream())
        if not docs:
            break
        batch = db.batch()
        for doc in docs:
            batch.delete(doc.reference)
        batch.commit()
        deleted += len(docs)
    return deleted

def import_csv_split(
    db,
    csv_path: Path,
    split: str,
    batch_size: int = 400,
    limit: int | None = None,
) -> tuple[int, Counter]:
    if not csv_path.exists():
        print(f"Bỏ qua {split}: không tìm thấy {csv_path}")
        return 0, Counter()

    safe_batch_size = max(1, min(int(batch_size), 500))
    now = datetime.now(timezone.utc)
    col = db.collection(FirestoreService.SAMPLES_COL)
    batch = db.batch()
    pending = 0
    inserted = 0
    counts: Counter = Counter()

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header or header[0] != "label":
            raise ValueError(f"Định dạng CSV không hợp lệ: {csv_path}")

        for idx, row in enumerate(reader):
            if limit is not None and idx >= limit:
                break
            label_id = int(row[0])
            letter = config.LABEL_ID_TO_LETTER.get(label_id, "?")
            pixels = [int(v) for v in row[1:]]
            doc_id = f"{split}_{idx}"

            batch.set(
                col.document(doc_id),
                {
                    "split": split,
                    "row_index": idx,
                    "label_id": label_id,
                    "letter": letter,
                    "image_size": config.IMG_SIZE,
                    "pixels": pixels,
                    "imported_at": now,
                },
            )
            counts[label_id] += 1
            pending += 1

            if pending >= safe_batch_size:
                batch.commit()
                inserted += pending
                batch = db.batch()
                pending = 0
                print(f"  [{split}] Đã import {inserted} dòng...")

    if pending > 0:
        batch.commit()
        inserted += pending

    print(f"Hoàn tất [{split}]: {inserted} bản ghi.")
    return inserted, counts

def upsert_labels(db, train_counts: Counter, test_counts: Counter) -> int:
    col = db.collection(FirestoreService.LABELS_COL)
    batch = db.batch()
    now = datetime.now(timezone.utc)
    total = 0

    for label_id, letter in sorted(config.LABEL_ID_TO_LETTER.items()):
        batch.set(
            col.document(letter),
            {
                "label_id": label_id,
                "letter": letter,
                "type": "static",
                "train_count": int(train_counts.get(label_id, 0)),
                "test_count": int(test_counts.get(label_id, 0)),
                "updated_at": now,
            },
            merge=True,
        )
        total += 1

    batch.commit()
    return total

def main():
    parser = argparse.ArgumentParser(
        description="Import Sign Language MNIST CSV vào Cloud Firestore (NoSQL)"
    )
    parser.add_argument(
        "--credentials",
        default=config.FIREBASE_CREDENTIALS_PATH,
        help="Đường dẫn file Service Account JSON của Firebase",
    )
    parser.add_argument(
        "--project",
        default=config.FIRESTORE_PROJECT_ID,
        help="Firebase / GCP Project ID",
    )
    parser.add_argument(
        "--database",
        default=config.FIRESTORE_DATABASE_ID,
        help="Firestore Database ID (mặc định: '(default)')",
    )
    parser.add_argument(
        "--emulator",
        default=config.FIRESTORE_EMULATOR_HOST,
        help="Địa chỉ Firestore Emulator (vd: 127.0.0.1:8080)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Giới hạn số dòng mỗi file CSV (khuyên dùng --limit 100 khi test gói Spark miễn phí)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=400,
        help="Số document mỗi batch write (tối đa 500 theo giới hạn Firestore)",
    )
    parser.add_argument(
        "--drop",
        action="store_true",
        help="Xóa collection sign_mnist_samples cũ trước khi import",
    )
    args = parser.parse_args()

    print(f"Kết nối Cloud Firestore (database={args.database}) ...")
    client, resolved_proj, err = create_firestore_client(
        credentials_path=args.credentials,
        project_id=args.project,
        database_id=args.database,
        emulator_host=args.emulator,
    )
    if err or client is None:
        sys.exit(f"Lỗi kết nối Firestore: {err}")

    if args.drop:
        deleted = clear_collection(client, FirestoreService.SAMPLES_COL, batch_size=args.batch_size)
        print(f"Đã xóa {deleted} document cũ trong {FirestoreService.SAMPLES_COL}.")

    train_total, train_counts = import_csv_split(
        client,
        config.DATA_DIR / "sign_mnist_train.csv",
        "train",
        batch_size=args.batch_size,
        limit=args.limit,
    )
    test_total, test_counts = import_csv_split(
        client,
        config.DATA_DIR / "sign_mnist_test.csv",
        "test",
        batch_size=args.batch_size,
        limit=args.limit,
    )
    labels_total = upsert_labels(client, train_counts, test_counts)

    print(
        f"\nTổng kết Cloud Firestore ({resolved_proj}/{args.database}):\n"
        f"  - {FirestoreService.LABELS_COL}: {labels_total} nhãn\n"
        f"  - {FirestoreService.SAMPLES_COL} (train): {train_total}\n"
        f"  - {FirestoreService.SAMPLES_COL} (test): {test_total}\n"
        f"  - Tổng bản ghi vừa import: {train_total + test_total}"
    )

if __name__ == "__main__":
    main()
