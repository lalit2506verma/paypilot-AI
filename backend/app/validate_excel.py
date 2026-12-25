import json
from pathlib import Path

from backend.app.services.excel_reader import (
    read_excel,
    ExcelValidationError
)

from backend.app.services.import_validator import (
    validate_business_data
)


def main():

    file_path = Path(
        "data/sample/paypilot_sample_data.xlsx"
    )

    if not file_path.exists():

        print(f"File not found: {file_path}")

        return

    try:

        data = read_excel(file_path)

        result = validate_business_data(data)

        print(
            json.dumps(
                result,
                indent=4
            )
        )

    except ExcelValidationError as exc:

        print("Excel validation failed:")

        for error in exc.errors:
            print(f" - {error}")


if __name__ == "__main__":
    main()