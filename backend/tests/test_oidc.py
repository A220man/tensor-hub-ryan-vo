"""OIDC Authentication with Keycloak - unit tests for core models and helpers."""

import json
import re
import pytest

from backend.app.core.oidc import (
    OIDCSettings,
    Token,
    UserInfo,
    OIDCSession,
    _build_auth_url,
    _token_url,
    _revocation_url,
    generate_code_challenge,
)


class TestOIDCSettings:
    def test_minimal_settings(self):
        """OIDCSettings with minimal required fields."""
        settings = OIDCSettings()
        assert settings.enabled == False
        assert settings.authority == ""
        assert settings.client_id == ""
        assert settings.redirect_uri == ""
        assert settings.scopes == "openid profile email roles"

    def test_authority_validates_scheme(self):
        """Authority must include http:// or https://."""
        with pytest.raises(ValueError, match="Authority must include"):
            OIDCSettings(enabled=True, authority="localhost:8080")

    def test_redirect_uri_validates_scheme(self):
        """Redirect URI must include scheme."""
        with pytest.raises(ValueError, match="Redirect URI must include"):
            OIDCSettings(enabled=True, redirect_uri="localhost:5173/callback")

    def test_defaults(self):
        """Test default values."""
        settings = OIDCSettings()
        assert settings.scopes == "openid profile email roles"


class TestToken:
    def test_token_creation(self):
        """Test token creation with all fields."""
        token = Token(access_token="dummy-token", expires_in=3600)
        assert token.access_token == "dummy-token"
        assert token.refresh_token is None
        assert token.token_type == "bearer"
        assert token.expires_in == 3600


class TestUserInfo:
    def test_userinfo_creation(self):
        """Test userinfo creation with all fields."""
        user = UserInfo(sub="user123", email="test@example.com", name="Test User")
        assert user.sub == "user123"
        assert user.email == "test@example.com"
        assert user.name == "Test User"

    def test_userinfo_minimal(self):
        """Test userinfo with minimal fields."""
        user = UserInfo(sub="user123")
        assert user.sub == "user123"
        assert user.email is None


class TestOIDCSession:
    def test_session_to_from_cookie(self):
        """Test session round-trip through cookie serialization."""
        session = OIDCSession(user_id="user123", email="test@example.com", roles=["admin"])
        cookie_val = session.to_cookie_value()
        restored = OIDCSession.from_cookie_value(cookie_val)
        assert restored.user_id == "user123"
        assert restored.email == "test@example.com"
        assert restored.roles == ["admin"]
        assert restored.authenticated_at is not None

    def test_session_minimal(self):
        """Test session with minimal fields."""
        session = OIDCSession(user_id="minimal-user")
        cookie_val = session.to_cookie_value()
        restored = OIDCSession.from_cookie_value(cookie_val)
        assert restored.user_id == "minimal-user"
        assert restored.email is None
        assert restored.roles == []
        assert restored.authenticated_at is not None


class TestAuthURLHelpers:
    def test_build_auth_url_structure(self):
        """Build Keycloak authorization PKCE URL with proper structure."""
        settings = OIDCSettings(
            enabled=True,
            authority="http://localhost:8080/realms/tensor-hub",
            client_id="tensor-hub-client",
            redirect_uri="http://localhost:5173/callback",
        )
        state = "test-state-123"
        code_verifier = "a very long code verifier string for testing"
        auth_url = _build_auth_url(settings, state, code_verifier)
        assert isinstance(auth_url, str)
        assert "protocol/openid-connect/auth" in auth_url
        assert "client_id=tensor-hub-client" in auth_url
        assert "redirect_uri=http%3A%2F%2Flocalhost%3A5173%2Fcallback" in auth_url
        assert "response_type=code" in auth_url
        assert "scope=openid+profile+email+roles" in auth_url
        assert "state=test-state-123" in auth_url
        assert "code_challenge" in auth_url
        assert "code_challenge_method=S256" in auth_url

    def test_token_url(self):
        """Token endpoint URL is correct."""
        settings = OIDCSettings(
            enabled=True,
            authority="http://localhost:8080/realms/tensor-hub",
        )
        url = _token_url(settings)
        assert url == "http://localhost:8080/realms/tensor-hub/protocol/openid-connect/token"

    def test_revocation_url(self):
        """Revocation/logout endpoint URL is correct."""
        settings = OIDCSettings(
            enabled=True,
            authority="http://localhost:8080/realms/tensor-hub",
        )
        url = _revocation_url(settings)
        assert url == "http://localhost:8080/realms/tensor-hub/protocol/openid-connect/logout"


class TestGenerateCodeChallenge:
    def test_generate_code_challenge_s256(self):
        """S256 method produces base64url-encoded SHA256 hash."""
        code_verifier = "a very long code verifier string for testing"
        challenge = generate_code_challenge(code_verifier, method="S256")
        assert isinstance(challenge, str)
        assert len(challenge) > 0
        # Verify it's base64url-encoded (no padding, alphanumeric + - _)
        assert re.match(r"^[A-Za-z0-9_-]+$", challenge)

    def test_generate_code_challenge_plain(self):
        """Plain method returns the code verifier unchanged."""
        code_verifier = "test-verifier-42"
        challenge = generate_code_challenge(code_verifier, method="plain")
        assert challenge == code_verifier

    def test_generate_code_challenge_deterministic(self):
        """S256 method produces same output for same input."""
        code_verifier = "deterministic-test-123"
        challenge1 = generate_code_challenge(code_verifier, method="S256")
        challenge2 = generate_code_challenge(code_verifier, method="S256")
        assert challenge1 == challenge2

    def test_generate_code_challenge_invalid_method(self):
        """Invalid method raises ValueError."""
        with pytest.raises(ValueError, match="Unsupported code challenge method"):
            generate_code_challenge("test", method="invalid")
