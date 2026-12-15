from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional
from uuid import uuid4

from app.core.config import Settings
from app.services.storage_service import resolve_storage_path


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    filename TEXT NOT NULL,
    stored_image_path TEXT NOT NULL,
    image_width INTEGER,
    image_height INTEGER,
    selected_model TEXT NOT NULL,
    summary_predicted_class TEXT,
    summary_p_crack REAL,
    summary_p_no_crack REAL,
    summary_confidence REAL,
    summary_inference_time_ms REAL,
    status TEXT NOT NULL DEFAULT 'completed'
);

CREATE TABLE IF NOT EXISTS analysis_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    predicted_class TEXT NOT NULL,
    p_crack REAL NOT NULL,
    p_no_crack REAL NOT NULL,
    confidence REAL NOT NULL,
    inference_time_ms REAL NOT NULL,
    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS analysis_gradcam (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    target_layer TEXT NOT NULL,
    predicted_class TEXT NOT NULL,
    p_crack REAL NOT NULL,
    p_no_crack REAL NOT NULL,
    processing_time_ms REAL NOT NULL,
    heatmap_path TEXT NOT NULL,
    overlay_path TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE,
    UNIQUE (analysis_id, model_id)
);

CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analyses_selected_model ON analyses(selected_model);
CREATE INDEX IF NOT EXISTS idx_analyses_predicted_class ON analyses(summary_predicted_class);
CREATE INDEX IF NOT EXISTS idx_results_analysis_id ON analysis_results(analysis_id);
CREATE INDEX IF NOT EXISTS idx_gradcam_analysis_id ON analysis_gradcam(analysis_id);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    return conn


@contextmanager
def db_session(db_path: Path) -> Iterator[sqlite3.Connection]:
    conn = _connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(settings: Settings) -> None:
    with db_session(settings.history_db_path) as conn:
        conn.executescript(SCHEMA_SQL)


def _summary_from_results(results: list[dict[str, Any]], selected_model: str) -> dict[str, Any]:
    if not results:
        return {
            "summary_predicted_class": None,
            "summary_p_crack": None,
            "summary_p_no_crack": None,
            "summary_confidence": None,
            "summary_inference_time_ms": None,
        }
    if len(results) == 1 or selected_model in ("custom_cnn", "mobilenetv2"):
        r = results[0]
        return {
            "summary_predicted_class": r["predicted_class"],
            "summary_p_crack": float(r["p_crack"]),
            "summary_p_no_crack": float(r["p_no_crack"]),
            "summary_confidence": float(r["confidence"]),
            "summary_inference_time_ms": float(r["inference_time_ms"]),
        }
    classes = {r["predicted_class"] for r in results}
    predicted = results[0]["predicted_class"] if len(classes) == 1 else "Mixed"
    avg_conf = sum(float(r["confidence"]) for r in results) / len(results)
    avg_p_crack = sum(float(r["p_crack"]) for r in results) / len(results)
    avg_p_no_crack = sum(float(r["p_no_crack"]) for r in results) / len(results)
    total_time = sum(float(r["inference_time_ms"]) for r in results)
    return {
        "summary_predicted_class": predicted,
        "summary_p_crack": avg_p_crack,
        "summary_p_no_crack": avg_p_no_crack,
        "summary_confidence": avg_conf,
        "summary_inference_time_ms": total_time,
    }


def create_analysis(
    settings: Settings,
    *,
    filename: str,
    stored_image_path: str,
    image_width: int,
    image_height: int,
    selected_model: str,
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    analysis_id = uuid4().hex
    created_at = utc_now_iso()
    summary = _summary_from_results(results, selected_model)
    with db_session(settings.history_db_path) as conn:
        conn.execute(
            """
            INSERT INTO analyses (
                id, created_at, filename, stored_image_path, image_width, image_height,
                selected_model, summary_predicted_class, summary_p_crack, summary_p_no_crack,
                summary_confidence, summary_inference_time_ms, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'completed')
            """,
            (
                analysis_id,
                created_at,
                filename,
                stored_image_path,
                int(image_width),
                int(image_height),
                selected_model,
                summary["summary_predicted_class"],
                summary["summary_p_crack"],
                summary["summary_p_no_crack"],
                summary["summary_confidence"],
                summary["summary_inference_time_ms"],
            ),
        )
        for r in results:
            conn.execute(
                """
                INSERT INTO analysis_results (
                    analysis_id, model_id, model_name, predicted_class,
                    p_crack, p_no_crack, confidence, inference_time_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis_id,
                    r["model_id"],
                    r["model_name"],
                    r["predicted_class"],
                    float(r["p_crack"]),
                    float(r["p_no_crack"]),
                    float(r["confidence"]),
                    float(r["inference_time_ms"]),
                ),
            )
    return get_analysis(settings, analysis_id) or {"id": analysis_id}


def attach_gradcam(
    settings: Settings,
    *,
    analysis_id: str,
    model_id: str,
    model_name: str,
    target_layer: str,
    predicted_class: str,
    p_crack: float,
    p_no_crack: float,
    processing_time_ms: float,
    heatmap_path: str,
    overlay_path: str,
) -> Optional[dict[str, Any]]:
    now = utc_now_iso()
    with db_session(settings.history_db_path) as conn:
        exists = conn.execute("SELECT 1 FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
        if not exists:
            return None
        conn.execute(
            """
            INSERT INTO analysis_gradcam (
                analysis_id, model_id, model_name, target_layer, predicted_class,
                p_crack, p_no_crack, processing_time_ms, heatmap_path, overlay_path, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(analysis_id, model_id) DO UPDATE SET
                model_name=excluded.model_name,
                target_layer=excluded.target_layer,
                predicted_class=excluded.predicted_class,
                p_crack=excluded.p_crack,
                p_no_crack=excluded.p_no_crack,
                processing_time_ms=excluded.processing_time_ms,
                heatmap_path=excluded.heatmap_path,
                overlay_path=excluded.overlay_path,
                created_at=excluded.created_at
            """,
            (
                analysis_id,
                model_id,
                model_name,
                target_layer,
                predicted_class,
                float(p_crack),
                float(p_no_crack),
                float(processing_time_ms),
                heatmap_path,
                overlay_path,
                now,
            ),
        )
    return get_analysis(settings, analysis_id)


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {k: row[k] for k in row.keys()}


def _attach_details(conn: sqlite3.Connection, analysis: dict[str, Any]) -> dict[str, Any]:
    aid = analysis["id"]
    results = conn.execute(
        """
        SELECT model_id, model_name, predicted_class, p_crack, p_no_crack, confidence, inference_time_ms
        FROM analysis_results WHERE analysis_id = ? ORDER BY id ASC
        """,
        (aid,),
    ).fetchall()
    gradcams = conn.execute(
        """
        SELECT model_id, model_name, target_layer, predicted_class, p_crack, p_no_crack,
               processing_time_ms, heatmap_path, overlay_path, created_at
        FROM analysis_gradcam WHERE analysis_id = ? ORDER BY id ASC
        """,
        (aid,),
    ).fetchall()
    analysis["results"] = [_row_to_dict(r) for r in results]
    analysis["gradcam"] = [_row_to_dict(g) for g in gradcams]
    return analysis


def get_analysis(settings: Settings, analysis_id: str) -> Optional[dict[str, Any]]:
    with db_session(settings.history_db_path) as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
        if not row:
            return None
        return _attach_details(conn, _row_to_dict(row))


def list_analyses(
    settings: Settings,
    *,
    page: int = 1,
    page_size: int = 20,
    model: Optional[str] = None,
    predicted_class: Optional[str] = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    page_size = min(100, max(1, int(page_size)))
    where = []
    params: list[Any] = []
    if model:
        where.append("selected_model = ?")
        params.append(model)
    if predicted_class:
        where.append("summary_predicted_class = ?")
        params.append(predicted_class)
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    with db_session(settings.history_db_path) as conn:
        total_row = conn.execute(
            f"SELECT COUNT(*) AS n FROM analyses {where_sql}", params
        ).fetchone()
        total = int(total_row["n"] if total_row else 0)
        offset = (page - 1) * page_size
        rows = conn.execute(
            f"""
            SELECT * FROM analyses
            {where_sql}
            ORDER BY created_at DESC, rowid DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()
        items: list[dict[str, Any]] = []
        for row in rows:
            item = _row_to_dict(row)
            # Include lightweight per-model results for list UI badges.
            results = conn.execute(
                "SELECT model_id, model_name, predicted_class, confidence, p_crack, p_no_crack, inference_time_ms FROM analysis_results WHERE analysis_id = ? ORDER BY id ASC",
                (item["id"],),
            ).fetchall()
            gradcams = conn.execute(
                "SELECT model_id, target_layer FROM analysis_gradcam WHERE analysis_id = ? ORDER BY id ASC",
                (item["id"],),
            ).fetchall()
            item["results"] = [_row_to_dict(r) for r in results]
            item["gradcam"] = [_row_to_dict(g) for g in gradcams]
            items.append(item)

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


def delete_analysis(settings: Settings, analysis_id: str) -> dict[str, Any] | None:
    record = get_analysis(settings, analysis_id)
    if not record:
        return None

    # Collect file paths before DB delete.
    paths: list[str] = []
    if record.get("stored_image_path"):
        paths.append(str(record["stored_image_path"]))
    for g in record.get("gradcam", []) or []:
        if g.get("heatmap_path"):
            paths.append(str(g["heatmap_path"]))
        if g.get("overlay_path"):
            paths.append(str(g["overlay_path"]))

    with db_session(settings.history_db_path) as conn:
        conn.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))

    # Best-effort file cleanup.
    for rel in paths:
        try:
            p = resolve_storage_path(rel, settings)
            if p.exists() and p.is_file():
                p.unlink()
        except Exception:
            # Missing/invalid paths should not block deletion of DB record.
            pass

    return record
