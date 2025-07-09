from abc import ABC, abstractmethod
from os import getenv
import urllib.parse
import requests
import jwt
from jwt.algorithms import RSAAlgorithm
import json
class SSO(ABC):
    """
    Abstract base class for Single Sign-On (SSO) providers.
    Any SSO implementation must inherit from this and implement
    the abstract methods below.
    """

    @abstractmethod
    def configure(self, **settings) -> None:
        """
        Configure the SSO client with provider-specific settings.
        For example: issuer URL, client_id, client_secret, scopes, etc.

        :param settings: key-value pairs of configuration parameters
        """
        pass

    @abstractmethod
    def get_authorization_url(self, redirect_uri: str, state: str = None) -> str:
        """
        Build and return the URL to which the end user should be redirected
        in order to start the SSO login flow.

        :param redirect_uri: The callback/redirect URI registered with the provider
        :param state: Optional opaque value to maintain state between request and callback
        :return: A fully formed authorization endpoint URL
        """
        pass

    @abstractmethod
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> dict:
        """
        After the user authenticates, the provider will redirect back with
        an authorization code. Exchange that code for an access token (and
        possibly a refresh token, ID token, etc.).

        :param code: The authorization code received from provider
        :param redirect_uri: The same redirect URI used in get_authorization_url()
        :return: A dict containing token data (e.g. access_token, expires_in, etc.)
        """
        pass

    @abstractmethod
    def get_user_info(self, access_token: str) -> dict:
        """
        Given a valid access token, fetch the user’s profile/claims
        from the SSO provider’s UserInfo endpoint (or equivalent).

        :param access_token: The access token issued by provider
        :return: A dict of user attributes (e.g. sub, email, name, roles, etc.)
        """
        pass

    @abstractmethod
    def logout(self, refresh_token:str) -> str:
        """
            logout user with refresh_token
        """
        pass
    
    
class KeycloakSSO(SSO):
    """
    Concrete SSO implementation for Keycloak (OpenID Connect).
    You’ll generally need to know:
      - the Keycloak realm’s issuer/base URL
      - the client_id and client_secret registered in that realm
      - optionally, default scopes and endpoints
    """

    def __init__(self):
        """
        :param issuer: Base URL of the Keycloak realm, e.g. "https://auth.example.com/realms/myrealm"
        :param client_id: The client (application) identifier in Keycloak
        :param client_secret: The client secret (if configured as confidential)
        """
        self.issuer = getenv("KC_ISSUER")
        self.client_id = getenv("KC_CLIENT_ID")
        self.client_secret = getenv("KC_CLIENT_SECRET")

        # Endpoints derived from the realm URL
        self.authorization_endpoint = f"{self.issuer}/protocol/openid-connect/auth"
        self.token_endpoint = f"{self.issuer}/protocol/openid-connect/token"
        self.userinfo_endpoint = f"{self.issuer}/protocol/openid-connect/userinfo"
        self.logout_endpoint = f"{self.issuer}/protocol/openid-connect/logout"
        self.cert_endpoint = f"{self.issuer}/protocol/openid-connect/certs"

        # These will be set when configure() is called
        self.scopes = None

    def configure(self, **settings) -> None:
        """
        Example settings: scopes="openid email profile", optional custom parameters, etc.
        """
        self.scopes = settings.get("scopes", "openid profile email")
        # You could also allow overriding endpoints, timeouts, etc.
        # e.g. settings.get("verify_ssl"), settings.get("timeout"), etc.

    def get_authorization_url(self, redirect_uri: str, state: str = None) -> str:
        """
        Build the Keycloak authorization URL with query parameters.
        """

        query_params = {
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": self.scopes,
        }
        print(query_params)
        if state:
            query_params["state"] = state

        url = f"{self.authorization_endpoint}?{urllib.parse.urlencode(query_params)}"
        return url

    def exchange_code_for_token(self, code: str, redirect_uri: str) -> dict:
        """
        Perform a POST to the /token endpoint to exchange code for tokens.
        """

        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }
        response = requests.post(self.token_endpoint, data=data)
        response.raise_for_status()
        return response.json()

    def get_user_info(self, access_token: str) -> dict:
        """
        Perform a GET to the userinfo endpoint with the Bearer token.
        """

        headers = {"Authorization": f"Bearer {access_token}"}
        response = requests.get(self.userinfo_endpoint, headers=headers)
        response.raise_for_status()
        print(response.json())
        return response.json()

    def logout(self, refresh_token:str) -> str:
        # Build the basic logout URL
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token
            }

        url = f"{self.logout_endpoint}"
        
        requests.post(url=url,data=payload)

    def direct_login(self, username: str, password: str = None) -> str :
        """
        Build the Keycloak authorization URL with grant (user,pass).
        """
        data = {
    "grant_type": "password",
    "client_id": self.client_id,
    "client_secret": self.client_secret,
    "scope": self.scopes,
    "username": username,
    "password": password
}       
        response = requests.post(self.token_endpoint,data=data)
        response.raise_for_status()
        return response.json()
    
    def decode_token(self,token: str, expected_audience: str):
        jwks = requests.get(self.cert_endpoint).json()
        kid = jwt.get_unverified_header(token)["kid"]
        key_data = next(
    k for k in jwks["keys"]
    if k["kid"] == kid and k.get("use") == "sig" and k.get("alg") == "RS256"
)
        public_key = RSAAlgorithm.from_jwk(json.dumps(key_data))

        decoded = jwt.decode(
            token,
            key=public_key,
            algorithms=["RS256"],
            audience=expected_audience,
            options={"verify_exp": True, "verify_aud": True}
        )
        roles = decoded.get("groups", [])
        return roles