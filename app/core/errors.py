import logging
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger("nour_distribution")


def server_error(
    exc: Exception,
    context: str = "Erreur serveur",
    user_message: str = "Une erreur interne est survenue. Veuillez réessayer plus tard.",
    log: logging.Logger | None = None,
) -> HTTPException:
    """Log the full exception server-side and return a safe French HTTP 500 error."""
    target_logger = log or logger
    target_logger.exception("%s: %s", context, exc)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=user_message,
    )


async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Catch any unhandled SQLAlchemy errors and hide raw SQL details from clients."""
    logger.exception("Unhandled database error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Une erreur de base de données est survenue. Veuillez réessayer plus tard."},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch any unhandled exceptions and hide internal details from clients."""
    logger.exception("Unhandled server error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Une erreur interne est survenue. Veuillez réessayer plus tard."},
    )

