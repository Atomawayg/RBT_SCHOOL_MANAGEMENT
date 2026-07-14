from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from .routers import auth, finance, grades, products, reports, sales, students, wallet
from .seed import run_seed

Base.metadata.create_all(bind=engine)
run_seed()

app = FastAPI(title="Pyc School POS")

app.include_router(auth.router)
app.include_router(products.router)
app.include_router(students.router)
app.include_router(grades.router)
app.include_router(sales.router)
app.include_router(wallet.router)
app.include_router(finance.router)
app.include_router(reports.router)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/login.html")


FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
