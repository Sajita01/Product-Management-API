from fastapi import FastAPI

from app.routes.auth import router as auth_router
from app.routes.product import router as product_router
from app.routes.user import router as user_router

app = FastAPI(
    title="Product Management API",
    description="Product CRUD with JWT login and role-based access control.",
    swagger_ui_parameters={"persistAuthorization": True}
)

# Every address starts with /api
app.include_router(auth_router, prefix="/api")
app.include_router(product_router, prefix="/api")
app.include_router(user_router, prefix="/api")


@app.get("/", tags=["Health"])
def home():
    return {"message": "FastAPI and PostgreSQL connected!"}
