import math
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

DB_PATH = Path("micro_dc.db")
BACKUP_DIR = Path("backups")
BACKUP_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="Modular Micro Data Center Commissioning API",
    version="2.0.0",
    description="API для введення в експлуатацію модульного мікродата-центру на сенсорному макеті",
)


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS modules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                rack_unit TEXT NOT NULL,
                serial_number TEXT UNIQUE NOT NULL,
                commissioning_stage TEXT DEFAULT 'pending',
                is_complete INTEGER DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module_id INTEGER NOT NULL,
                temperature_c REAL NOT NULL,
                humidity_pct REAL NOT NULL,
                door_open INTEGER DEFAULT 0,
                current_a REAL NOT NULL,
                recorded_at_utc TEXT NOT NULL,
                FOREIGN KEY (module_id) REFERENCES modules(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS acceptance_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module_id INTEGER NOT NULL,
                min_temp_c REAL DEFAULT 15.0,
                max_temp_c REAL DEFAULT 35.0,
                max_humidity_pct REAL DEFAULT 70.0,
                max_current_a REAL DEFAULT 10.0,
                readiness_score REAL NOT NULL,
                status TEXT NOT NULL,
                checked_at_utc TEXT NOT NULL,
                FOREIGN KEY (module_id) REFERENCES modules(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                details TEXT,
                created_at_utc TEXT NOT NULL
            );
        """)


init_db()


class ModuleCreate(BaseModel):
    name: str
    rack_unit: str
    serial_number: str
    is_complete: bool = True


class StageUpdate(BaseModel):
    stage: Literal["pending", "testing", "accepted", "rejected"]


class TelemetryCreate(BaseModel):
    module_id: int
    temperature_c: float = Field(..., ge=-20, le=100)
    humidity_pct: float = Field(..., ge=0, le=100)
    door_open: bool = False
    current_a: float = Field(..., ge=0, le=50)


def c_to_f(temp_c: float) -> float:
    return round((temp_c * 9 / 5) + 32, 2)


def calc_dew_point_c(temp_c: float, humidity_pct: float) -> float:
    """Формула Магнуса-Тетенса для розрахунку точки роси."""
    a, b = 17.27, 237.7
    rh = max(1.0, min(100.0, humidity_pct)) / 100.0
    alpha = ((a * temp_c) / (b + temp_c)) + math.log(rh)
    return round((b * alpha) / (a - alpha), 2)


def localize_verdict(passed: bool, lang: str) -> str:
    if lang == "en":
        return "ACCEPTED" if passed else "REJECTED"
    return "ПРИЙНЯТО" if passed else "ВІДХИЛЕНО"


def log_audit(conn: sqlite3.Connection, action: str, details: str) -> None:
    conn.execute(
        "INSERT INTO audit_logs (action, details, created_at_utc) VALUES (?, ?, ?)",
        (action, details, datetime.now(timezone.utc).isoformat()),
    )


def analyze_module_telemetry(
    rows: List[sqlite3.Row],
    min_temp_c: float,
    max_temp_c: float,
    max_hum_pct: float,
    max_curr_a: float,
    lang: str,
    units: str,
) -> dict:
    if not rows:
        return {"error": "No telemetry data" if lang == "en" else "Немає даних телеметрії"}

    temps = [r["temperature_c"] for r in rows]
    hums = [r["humidity_pct"] for r in rows]
    currs = [r["current_a"] for r in rows]
    door_events = sum(1 for r in rows if r["door_open"] == 1)

    avg_temp = sum(temps) / len(temps)
    avg_hum = sum(hums) / len(hums)
    avg_curr = sum(currs) / len(currs)
    dew_point = calc_dew_point_c(avg_temp, avg_hum)

    window = 3
    moving_avg_temp = [
        round(sum(temps[max(0, i - window + 1):i + 1]) / len(temps[max(0, i - window + 1):i + 1]), 2)
        for i in range(len(temps))
    ]

    temp_ok = sum(1 for t in temps if min_temp_c <= t <= max_temp_c) / len(temps)
    hum_ok = sum(1 for h in hums if h <= max_hum_pct) / len(hums)
    curr_ok = sum(1 for c in currs if c <= max_curr_a) / len(currs)
    door_ok = 1.0 - (door_events / len(rows))
    readiness_score = round((0.35 * temp_ok + 0.25 * hum_ok + 0.25 * curr_ok + 0.15 * door_ok) * 100, 2)

    passed = (
        (min_temp_c <= avg_temp <= max_temp_c)
        and (avg_hum <= max_hum_pct)
        and (avg_curr <= max_curr_a)
        and (dew_point < avg_temp - 2.0)
    )

    return {
        "samples_count": len(rows),
        "avg_temperature": c_to_f(avg_temp) if units == "imperial" else round(avg_temp, 2),
        "temperature_unit": "°F" if units == "imperial" else "°C",
        "moving_avg_temp": [c_to_f(t) for t in moving_avg_temp] if units == "imperial" else moving_avg_temp,
        "avg_humidity_pct": round(avg_hum, 2),
        "dew_point": c_to_f(dew_point) if units == "imperial" else dew_point,
        "avg_current_a": round(avg_curr, 2),
        "door_open_events": door_events,
        "readiness_score": readiness_score,
        "passed": passed,
        "verdict": localize_verdict(passed, lang),
    }


@app.post("/api/modules")
def create_module(payload: ModuleCreate):
    try:
        with get_db() as conn:
            cur = conn.execute(
                "INSERT INTO modules (name, rack_unit, serial_number, is_complete) VALUES (?, ?, ?, ?)",
                (payload.name, payload.rack_unit, payload.serial_number, int(payload.is_complete)),
            )
            log_audit(conn, "CREATE_MODULE", f"Module {payload.serial_number}")
            return {"id": cur.lastrowid, **payload.model_dump(), "commissioning_stage": "pending"}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=400, detail="Serial number already exists") from exc


@app.get("/api/modules")
def list_modules():
    with get_db() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM modules").fetchall()]


@app.patch("/api/modules/{module_id}/stage")
def update_module_stage(module_id: int, payload: StageUpdate):
    with get_db() as conn:
        module = conn.execute("SELECT * FROM modules WHERE id = ?", (module_id,)).fetchone()
        if not module:
            raise HTTPException(status_code=404, detail="Module not found")
        conn.execute(
            "UPDATE modules SET commissioning_stage = ? WHERE id = ?",
            (payload.stage, module_id),
        )
        log_audit(conn, "UPDATE_STAGE", f"Module {module_id}: {module['commissioning_stage']} -> {payload.stage}")
        return {"module_id": module_id, "commissioning_stage": payload.stage}


@app.post("/api/telemetry")
def add_telemetry(payload: TelemetryCreate):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        module = conn.execute("SELECT id FROM modules WHERE id = ?", (payload.module_id,)).fetchone()
        if not module:
            raise HTTPException(status_code=404, detail="Module not found")
        conn.execute(
            """INSERT INTO telemetry (module_id, temperature_c, humidity_pct, door_open, current_a, recorded_at_utc)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (payload.module_id, payload.temperature_c, payload.humidity_pct, int(payload.door_open), payload.current_a, now),
        )
    return {"status": "saved", "recorded_at_utc": now}


@app.get("/api/modules/{module_id}/commissioning-report")
def get_commissioning_report(
    module_id: int,
    min_temp_c: float = Query(15.0),
    max_temp_c: float = Query(35.0),
    max_hum_pct: float = Query(70.0),
    max_curr_a: float = Query(10.0),
    save_check: bool = Query(True),
    lang: str = Query("uk", pattern="^(uk|en)$"),
    units: str = Query("metric", pattern="^(metric|imperial)$"),
):
    with get_db() as conn:
        module = conn.execute("SELECT * FROM modules WHERE id = ?", (module_id,)).fetchone()
        if not module:
            raise HTTPException(status_code=404, detail="Module not found")
        rows = conn.execute(
            "SELECT * FROM telemetry WHERE module_id = ? ORDER BY id ASC", (module_id,)
        ).fetchall()
        report = analyze_module_telemetry(rows, min_temp_c, max_temp_c, max_hum_pct, max_curr_a, lang, units)

        if save_check and "readiness_score" in report:
            now = datetime.now(timezone.utc).isoformat()
            status = "accepted" if report["passed"] else "rejected"
            conn.execute(
                """INSERT INTO acceptance_checks
                   (module_id, min_temp_c, max_temp_c, max_humidity_pct, max_current_a, readiness_score, status, checked_at_utc)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (module_id, min_temp_c, max_temp_c, max_hum_pct, max_curr_a, report["readiness_score"], status, now),
            )
            log_audit(conn, "ACCEPTANCE_CHECK", f"Module {module_id}: {status} (score={report['readiness_score']})")

        return {"module_id": module_id, "serial_number": module["serial_number"], **report}


@app.get("/api/acceptance-checks")
def list_acceptance_checks():
    with get_db() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM acceptance_checks ORDER BY id DESC").fetchall()]


@app.get("/api/admin/backup")
def create_backup():
    if not DB_PATH.exists():
        raise HTTPException(status_code=404, detail="Database not found")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"micro_dc_{stamp}.db"
    shutil.copy2(DB_PATH, dest)
    with get_db() as conn:
        log_audit(conn, "BACKUP_DB", str(dest))
    return {"status": "backup_created", "file": str(dest)}


@app.get("/api/admin/export")
def export_data():
    with get_db() as conn:
        return {
            "modules": [dict(r) for r in conn.execute("SELECT * FROM modules").fetchall()],
            "telemetry": [dict(r) for r in conn.execute("SELECT * FROM telemetry").fetchall()],
            "acceptance_checks": [dict(r) for r in conn.execute("SELECT * FROM acceptance_checks").fetchall()],
            "audit_logs": [dict(r) for r in conn.execute("SELECT * FROM audit_logs").fetchall()],
        }


@app.post("/api/admin/import")
def import_data(data: dict):
    try:
        with get_db() as conn:
            for m in data.get("modules", []):
                conn.execute(
                    """INSERT OR IGNORE INTO modules
                       (id, name, rack_unit, serial_number, commissioning_stage, is_complete)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (m["id"], m["name"], m["rack_unit"], m["serial_number"], m.get("commissioning_stage", "pending"), m.get("is_complete", 1)),
                )
            for t in data.get("telemetry", []):
                conn.execute(
                    """INSERT OR IGNORE INTO telemetry
                       (id, module_id, temperature_c, humidity_pct, door_open, current_a, recorded_at_utc)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (t["id"], t["module_id"], t["temperature_c"], t["humidity_pct"], t.get("door_open", 0), t["current_a"], t["recorded_at_utc"]),
                )
            for c in data.get("acceptance_checks", []):
                conn.execute(
                    """INSERT OR IGNORE INTO acceptance_checks
                       (id, module_id, min_temp_c, max_temp_c, max_humidity_pct, max_current_a, readiness_score, status, checked_at_utc)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (c["id"], c["module_id"], c["min_temp_c"], c["max_temp_c"], c["max_humidity_pct"], c["max_current_a"], c["readiness_score"], c["status"], c["checked_at_utc"]),
                )
            for a in data.get("audit_logs", []):
                conn.execute(
                    """INSERT OR IGNORE INTO audit_logs
                       (id, action, details, created_at_utc)
                       VALUES (?, ?, ?, ?)""",
                    (a["id"], a["action"], a.get("details"), a["created_at_utc"]),
                )
            log_audit(conn, "IMPORT_DATA", f"Imported modules={len(data.get('modules', []))}, telemetry={len(data.get('telemetry', []))}")
        return {"status": "imported"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/admin/modules/{module_id}")
def delete_module_gdpr(module_id: int):
    """Адміністративне видалення модуля та всіх пов'язаних даних (відповідність GDPR)."""
    with get_db() as conn:
        module = conn.execute("SELECT serial_number FROM modules WHERE id = ?", (module_id,)).fetchone()
        if not module:
            raise HTTPException(status_code=404, detail="Module not found")
        conn.execute("DELETE FROM modules WHERE id = ?", (module_id,))
        log_audit(conn, "DELETE_MODULE_GDPR", f"Deleted module {module_id} ({module['serial_number']}) and cascade data")
    return {"status": "deleted", "module_id": module_id}
