import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Generate an ephemeral RSA keypair and point the app at an in-memory DB
# before app.main is imported anywhere.
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

_tmp = Path(tempfile.mkdtemp(prefix="quantik-identity-test-"))
_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_private_pem = _key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
_public_pem = _key.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
)
(_tmp / "jwt-private.pem").write_bytes(_private_pem)
(_tmp / "jwt-public.pem").write_bytes(_public_pem)

os.environ.setdefault("QUANTIK_DATABASE_URL", "sqlite://")
os.environ.setdefault("QUANTIK_INTERNAL_TOKEN", "test-internal-token")
os.environ.setdefault("QUANTIK_JWT_PRIVATE_KEY_PATH", str(_tmp / "jwt-private.pem"))
os.environ.setdefault("QUANTIK_JWT_PUBLIC_KEY_PATH", str(_tmp / "jwt-public.pem"))
os.environ.setdefault("QUANTIK_DEMO_CODE", "demo")
# Tests turn the signup trial on explicitly; keep it off for every other test.
os.environ.setdefault("QUANTIK_SIGNUP_TRIAL_FROM", "")
os.environ.setdefault("QUANTIK_SIGNUP_TRIAL_UNTIL", "")
os.environ.setdefault("QUANTIK_ENVIRONMENT", "development")
