from fastapi import FastAPI
from app.api.routes_health import router as health_router
from app.api.routes_recommend import router as recommend_router
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

from app.services.spring.database import engine
from app.services.spring.models import Base

load_dotenv()

app = FastAPI(title="PC Recommender API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://localhost:8082", "http://127.0.0.1:8082"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/health", tags=["health"])
app.include_router(recommend_router, tags=["recommend"])            

Base.metadata.create_all(bind=engine)
