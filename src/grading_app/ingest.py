from __future__ import annotations

import argparse
import sys
from pathlib import Path

from grading_app.core import DataValidationError, initialize_database, read_input, replace_database

PROJECT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = PROJECT_DIR / "data" / "scr.csv"
DEFAULT_DB = PROJECT_DIR / "data" / "stat2030.db"


def main() -> int:
    parser = argparse.ArgumentParser(description="성적 CSV/Excel 파일 검증 및 SQLite 적재")
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_SOURCE, help=f"입력 파일 (기본값: {DEFAULT_SOURCE})")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help=f"DB 경로 (기본값: {DEFAULT_DB})")
    args = parser.parse_args()
    if not args.input.exists():
        initialize_database(args.db)
        print(f"적재 실패: 성적 원본 파일을 찾을 수 없습니다: {args.input}", file=sys.stderr)
        return 1
    try:
        frame = read_input(args.input)
        if "name" not in frame.columns:
            raise DataValidationError("조회 본인 확인을 위해 필수 컬럼 'name'이 없습니다.")
        from grading_app.core import prepare_grades
        prepared = prepare_grades(frame)
        print(f"입력: {args.input} / {len(frame)}행 / 컬럼: {', '.join(map(str, frame.columns))}")
        print("검증된 컬럼 및 자료형:")
        print(frame.dtypes.to_string())
        print("결측값 수:")
        print(frame.isna().sum().to_string())
        print(f"중복 학번 수: {int(frame['sid'].astype('string').str.strip().duplicated(keep=False).sum())}")
        count = replace_database(prepared, args.db)
        print(f"검증 및 적재 완료: {count}명 -> {args.db}")
        return 0
    except (DataValidationError, ValueError, OSError) as exc:
        print(f"적재 실패: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
