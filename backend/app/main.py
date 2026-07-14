from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from .routers import auth, finance, grades, products, reports, sales, students, users, wallet
from .seed import run_seed

Base.metadata.create_all(bind=engine)
run_seed()

app = FastAPI(title="Pyc School POS")

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(products.router)
app.include_router(students.router)
app.include_router(grades.router)
app.include_router(sales.router)
app.include_router(wallet.router)
app.include_router(finance.router)
app.include_router(reports.router)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    fields = []
    for error in exc.errors():
        loc = [str(part) for part in error["loc"] if part != "body"]
        fields.append(".".join(loc) if loc else error["msg"])
    field_list = ", ".join(dict.fromkeys(fields)) if fields else ""
    message = f"ข้อมูลไม่ถูกต้องหรือกรอกไม่ครบถ้วน: {field_list}" if field_list else "ข้อมูลไม่ถูกต้องหรือกรอกไม่ครบถ้วน"
    return JSONResponse(status_code=422, content={"detail": message})


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/login.html")


UPLOADS_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
