from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os

from app.api.routes import router
from app.db.database import init_db

app = FastAPI(title="Smart Attendance System")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database
init_db()

# Mount static files and templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Include API routes
app.include_router(router)

# Page Routes
from fastapi import Request
@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/register")
async def register(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})

@app.get("/logs")
async def logs(request: Request):
    return templates.TemplateResponse("logs.html", {"request": request})

@app.get("/scan")
async def scan(request: Request):
    return templates.TemplateResponse("scan.html", {"request": request})

@app.get("/records")
async def records(request: Request):
    return templates.TemplateResponse("records.html", {"request": request})

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
