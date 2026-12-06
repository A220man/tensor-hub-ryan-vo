from fastapi import APIRouter, Depends
from typing import Optional

from backend.app.core.oidc import OIDCSettings, generate_code_challenge, _build_auth_url
from backend.app.core.config import get_settings

router = APIRouter(prefix="/api/oidc", tags=["oidc"])


@router.get("/login", response_model=dict)
async def login(
    settings: OIDCSettings = Depends(lambda: get_settings().oidc_settings if hasattr(get_settings(), 'oidc_settings') else OIDCSettings()),
) -> dict:
    """Initiate OIDC Keycloak PKCE login flow.

    Generates a code verifier/code challenge pair and builds the
    Keycloak authorization URL. The frontend should redirect the
    user to this URL and then exchange the returned code for tokens.
    """
    import secrets
    import string

    # Generate a random code verifier (PKCE recommendation: 43-128 char alphanumeric)
    code_verifier = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(64))
    code_challenge = generate_code_challenge(code_verifier, method="S256")

    # Build the authorization URL
    auth_url = _build_auth_url(
        settings=settings,
        state=code_verifier,  # using code_verifier as state for simplicity
        code_verifier=code_challenge,
    )

    return {
        "auth_url": auth_url,
        "code_verifier": code_verifier,
        "note": "Redirect the user to auth_url, then exchange the resulting code for tokens",
    }
