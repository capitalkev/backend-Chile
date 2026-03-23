from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.interfaces.routes import operaciones, contactos, correos, auth, robot
from src.infrastructure.auth.firebase_init import initialize_firebase



def create_application() -> FastAPI:
    """
    Application factory function.
    Returns:
        FastAPI: The configured application instance.
    """
    application = FastAPI(
        title="Robot Chile",
        description="Api para el manejo de operaciones y envíos de correos electrónicos.",
        version="1.0.0",
    )

    application.include_router(auth.router)
    application.include_router(operaciones.router)
    application.include_router(contactos.router)
    application.include_router(correos.router)
    application.include_router(robot.router)

    
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["https://verificador-chile.web.app", "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    return application


initialize_firebase()
app = create_application()


@app.get("/")
async def root():
    return {}
