import hashlib
import secrets

PREFIX = "wp_"


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def generate_key() -> tuple[str, str, str]:
    """Retourne (clé complète, préfixe affichable, hash à stocker)."""
    key = PREFIX + secrets.token_urlsafe(32)
    return key, key[:8], hash_key(key)