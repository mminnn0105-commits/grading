from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = {"sid", "name", "dept", "mid", "fin", "absent", "hw"}
GRADE_ORDER = ["A", "B", "C", "F"]


class DataValidationError(ValueError):
    """Input file violates the grading data contract."""


def prepare_grades(frame: pd.DataFrame) -> pd.DataFrame:
    missing = sorted(REQUIRED_COLUMNS - set(frame.columns))
    if missing:
        raise DataValidationError(f"필수 컬럼 누락: {', '.join(missing)}")
    if frame.empty:
        raise DataValidationError("입력 데이터에 학생 행이 없습니다.")

    data = frame.copy()
    data.index = range(len(data))
    problems: list[str] = []
    for col in ("sid", "name", "dept"):
        data[col] = data[col].astype("string").str.strip()
        blank = data[col].isna() | data[col].eq("")
        for idx in data.index[blank]:
            problems.append(f"원본 행 {idx + 2}: {col} 값이 비어 있습니다.")
    duplicate = data["sid"].duplicated(keep=False)
    for idx in data.index[duplicate]:
        problems.append(f"원본 행 {idx + 2}: sid 중복({data.at[idx, 'sid']}).")

    for col, low, high in (("mid", 0, 40), ("fin", 0, 40), ("hw", 0, 10), ("absent", 0, None)):
        converted = pd.to_numeric(data[col], errors="coerce")
        invalid = converted.isna()
        for idx in data.index[invalid]:
            problems.append(f"원본 행 {idx + 2}: {col} 값이 숫자가 아니거나 결측입니다.")
        if col == "absent":
            invalid_integer = converted.notna() & (converted % 1 != 0)
            for idx in data.index[invalid_integer]:
                problems.append(f"원본 행 {idx + 2}: absent는 0 이상의 정수여야 합니다.")
        if low is not None:
            invalid_low = converted.notna() & (converted < low)
            for idx in data.index[invalid_low]:
                problems.append(f"원본 행 {idx + 2}: {col}는 {low} 이상이어야 합니다.")
        if high is not None:
            invalid_high = converted.notna() & (converted > high)
            for idx in data.index[invalid_high]:
                problems.append(f"원본 행 {idx + 2}: {col}는 {high} 이하여야 합니다.")
        data[col] = converted

    if "name" in data.columns:
        data["name"] = data["name"].astype("string").str.strip()
        missing_name = data["name"].isna() | data["name"].eq("")
        for idx in data.index[missing_name]:
            problems.append(f"원본 행 {idx + 2}: name 컬럼 값이 비어 있습니다.")
    if problems:
        raise DataValidationError("데이터 검증 실패:\n- " + "\n- ".join(problems))

    data["absent"] = data["absent"].astype("int64")
    data["att"] = data["absent"].map(lambda x: 10 if x <= 1 else 8 if x <= 3 else 6 if x <= 5 else 0)
    data["total"] = data["mid"] + data["fin"] + data["att"] + data["hw"]
    data = data.sort_values(["total", "sid"], ascending=[False, True], kind="mergesort").reset_index(drop=True)
    data["rank"] = range(1, len(data) + 1)

    n = len(data)
    a_end, b_end, c_end = n * 30 // 100, n * 70 // 100, n * 95 // 100
    grades = ["F"] * n
    for i in range(a_end):
        grades[i] = "A"
    for i in range(a_end, b_end):
        grades[i] = "B"
    for i in range(b_end, c_end):
        grades[i] = "C"
    data["grade"] = grades
    data.loc[(data["att"] == 0) | (data["hw"] == 0), "grade"] = "F"
    columns = ["sid", "dept", "mid", "fin", "absent", "att", "hw", "total", "rank", "grade"]
    if "name" in data.columns:
        columns.insert(1, "name")
    return data[columns]


def read_input(path: Path) -> pd.DataFrame:
    try:
        with path.open("rb") as stream:
            signature = stream.read(8)
        if signature.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
            return pd.read_excel(path, dtype={"sid": "string"}, engine="xlrd")
        if signature.startswith(b"PK\x03\x04"):
            return pd.read_excel(path, dtype={"sid": "string"}, engine="openpyxl")
        if path.suffix.lower() in (".xls", ".xlsx"):
            raise ValueError("파일 확장자는 Excel이지만 파일 내용이 XLS/XLSX 형식과 일치하지 않습니다.")
        last_error = None
        for encoding in ("utf-8-sig", "cp949", "utf-8"):
            try:
                return pd.read_csv(path, encoding=encoding, dtype={"sid": "string"})
            except UnicodeDecodeError as exc:
                last_error = exc
        raise ValueError(f"지원 인코딩(UTF-8, CP949)으로 읽지 못했습니다: {last_error}")
    except Exception as exc:
        raise ValueError(f"입력 파일을 읽을 수 없습니다 ({path}): {exc}") from exc


def initialize_database(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        existing = [row[1] for row in conn.execute("PRAGMA table_info(students)")]
        expected = ["sid", "name", "dept", "mid", "fin", "absent", "att", "hw", "total", "rank", "grade"]
        if existing and existing != expected:
            row_count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
            if row_count:
                raise DataValidationError("기존 DB 테이블 구조가 현재 스키마와 다릅니다. 기존 데이터를 보존했으며 백업 후 마이그레이션이 필요합니다.")
            conn.execute("DROP TABLE students")
        conn.execute("""CREATE TABLE IF NOT EXISTS students (
            sid TEXT PRIMARY KEY, name TEXT NOT NULL, dept TEXT NOT NULL, mid REAL NOT NULL CHECK(mid BETWEEN 0 AND 40),
            fin REAL NOT NULL CHECK(fin BETWEEN 0 AND 40), absent INTEGER NOT NULL CHECK(absent >= 0),
            att INTEGER NOT NULL CHECK(att IN (0,6,8,10)), hw REAL NOT NULL CHECK(hw BETWEEN 0 AND 10),
            total REAL NOT NULL, rank INTEGER NOT NULL UNIQUE CHECK(rank > 0),
            grade TEXT NOT NULL CHECK(grade IN ('A','B','C','F'))
        )""")


def replace_database(frame: pd.DataFrame, db_path: Path) -> int:
    if "name" not in frame.columns:
        raise DataValidationError("조회 본인 확인을 위해 필수 컬럼 'name'이 없습니다.")
    prepared = prepare_grades(frame)
    initialize_database(db_path)
    columns = list(prepared.columns)
    placeholders = ",".join("?" for _ in columns)
    with sqlite3.connect(db_path) as conn:
        existing = [row[1] for row in conn.execute("PRAGMA table_info(students)")]
        if existing != columns:
            raise DataValidationError("기존 DB 테이블 구조가 적재 데이터와 다릅니다. 데이터 삭제를 피하기 위해 교체를 중단했습니다.")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM students")
        conn.executemany(
            f"INSERT INTO students ({','.join(columns)}) VALUES ({placeholders})",
            [tuple(None if pd.isna(v) else v.item() if hasattr(v, "item") else v for v in row)
             for row in prepared.itertuples(index=False, name=None)],
        )
    return len(prepared)


def lookup_student(db_path: Path, sid: str, name: str) -> dict | None:
    if not db_path.exists():
        raise FileNotFoundError(f"데이터베이스가 없습니다: {db_path}")
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        columns = {row[1] for row in conn.execute("PRAGMA table_info(students)")}
        if not columns:
            return None
        if "name" not in columns:
            return None
        row = conn.execute("SELECT * FROM students WHERE sid = ?", (sid.strip(),)).fetchone()
    if row is None:
        return None
    result = dict(row)
    if str(result.get("name") or "").strip() != name.strip():
        return None
    return result


def load_students(db_path: Path) -> pd.DataFrame:
    if not db_path.exists():
        return pd.DataFrame()
    with sqlite3.connect(db_path) as conn:
        try:
            return pd.read_sql_query("SELECT * FROM students ORDER BY rank", conn)
        except sqlite3.OperationalError:
            return pd.DataFrame()
