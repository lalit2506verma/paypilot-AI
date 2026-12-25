import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Depends,
    HTTPException
)

from openpyxl.utils.exceptions import InvalidFileException

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.app.database import get_db

from backend.app.services.excel_reader import (
    read_excel,
    ExcelValidationError
)

from backend.app.services.import_validator import (
    validate_business_data
)

from backend.app.services.import_service import (
    import_workbook,
    ImportConflictError
)


router = APIRouter(
    prefix="/api/imports",
    tags=["Data Imports"]
)

MAX_FILE_SIZE = 5 * 1024 * 1024


@router.post("/excel", status_code=201)
def upload_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    filename = file.filename or ""

    # 1. Validate file extension
    if Path(filename).suffix.lower() != ".xlsx":

        raise HTTPException(
            status_code=400,
            detail="Only .xlsx files are supported"
        )

    # 2. Read uploaded file content
    try:
        content = file.file.read(MAX_FILE_SIZE + 1)
    finally:
        file.file.close()

    if not content:

        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(content) > MAX_FILE_SIZE:

        raise HTTPException(
            status_code=413,
            detail="File exceeds the 5 MB size limit"
        )

    # 3. Calculate file hash
    file_hash = hashlib.sha256(
        content
    ).hexdigest()

    # 4. Read and validate workbook
    try:

        data = read_excel(
            BytesIO(content)
        )

    except ExcelValidationError as exc:

        raise HTTPException(
            status_code=422,
            detail={
                "message": "Excel validation failed",
                "errors": exc.errors
            }
        ) from exc

    except (BadZipFile, InvalidFileException, OSError,
            ValueError, KeyError) as exc:

        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupted Excel file"
        ) from exc

    # 5. Validate business rules
    result = validate_business_data(data)

    if not result["valid"]:

        raise HTTPException(
            status_code=422,
            detail=result
        )

    # 6. Import validated records
    try:

        return import_workbook(
            db=db,
            data=data,
            filename=filename,
            file_hash=file_hash,
            validation_result=result
        )

    except ImportConflictError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

    except IntegrityError as exc:

        raise HTTPException(
            status_code=409,
            detail="Import conflicts with existing records"
        ) from exc

    except SQLAlchemyError as exc:

        raise HTTPException(
            status_code=500,
            detail="Database import failed"
        ) from exc