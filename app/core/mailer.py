import logging

logger = logging.getLogger("uvicorn.error")


def send_email(to: str, subject: str, body: str) -> None:
    """Envoi simulé : le message s'affiche dans les logs de l'API."""
    logger.info("EMAIL SIMULÉ à %s | %s\n%s", to, subject, body)