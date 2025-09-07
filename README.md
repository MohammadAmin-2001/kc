# Keycloak SSO Flow

This project implements SSO login using **Keycloak**. Below are the diagrams that outline the internal flow of login, authentication, logout, and token-based interaction.

---

##  Login Flow

```mermaid
flowchart TD
    Start(["Start"]) --> Input[/"User submits(POST) username and password /glogin (*1)"/]
    Input --> CheckCreds{"Username and password provided?"}
    CheckCreds -- No --> Error4001[["Return 400: Missing credentials"]]
    CheckCreds -- Yes --> BuildPayload["Build payload: grant_type, client_id, client_secret, username, password"]
    BuildPayload --> PostToToken["POST to token_endpoint with payload(KC)(*2)"]
    PostToToken -- HTTPError --> Error4010[["Return 401: Keycloak login failed"]]
    PostToToken --> CheckToken{"Access token received?"}
    CheckToken -- No --> Error4011[["Return 401: Token not received"]]
    CheckToken -- Yes --> BuildHeaders["Build Authorization header: Bearer access_token"]
    BuildHeaders --> SendUserInfo["GET request to userinfo_endpoint(KC)(*3)"]
    SendUserInfo -- HTTPError --> Error5001[["Return 500: Failed to fetch user info"]]
    SendUserInfo --> ParseUserInfo["Parse user info JSON"]
    ParseUserInfo --> CheckUserInfo{"Is sub and username present in user_info?"}
    CheckUserInfo -- No --> Error4002[["Return 400: Incomplete user info"]]
    CheckUserInfo -- Yes --> TryFindProfile["Try to find SSO_Profile by sso_id"]
    TryFindProfile --> FoundProfile{"SSO_Profile exists?"}
    FoundProfile -- Yes --> GetUser["Get linked user"]
    FoundProfile -- No --> TryFindUser["Try to find User by username"]
    TryFindUser --> FoundUser{"User exists?"}
    FoundUser -- Yes --> SetUnusable["Set unusable password"]
    FoundUser -- No --> CreateUser[("Create new User with unusable password")]
    SetUnusable --> CreateProfile1[("Create SSO_Profile")]
    CreateUser --> CreateProfile2[("Create SSO_Profile")]
    CreateProfile1 --> Return200[["Return 200 with tokens(*4)"]]
    CreateProfile2 --> Return200
    GetUser --> Return200
    Return200 --> End(["End"])
    Error4001 --> End
    Error4010 -->End
    Error4011 --> End
    Error5001 --> End
    Error4002 --> End
```
### Attached
***1** :
```json
{
    "username":"admin",
    "password":"1234"
}
```
***2** :
```json
Request
{
    "grant_type": "password",
    "client_id": "alefba-client",
    "client_secret": "jkasjasisdji2434p3443",
    "scope": "openid email profile",
    "username": "admin",
    "password": "1234"
}       
```
```json
Response
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "not-before-policy": 0,
  "session_state": "12345678-abcd-efgh-ijkl-1234567890ab",
  "scope": "openid email profile"
}
```
***3** :
```json
Request
{   
    empty
}       
```
```json
Header
{
    "Authorization": "Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9..."
}       
```
```json
Response
{
  "sub": "12345678-abcd-efgh-ijkl-1234567890ab",
  "preferred_username": "admin",
  "email": "admin@example.com",
}
```
***4** :
```json
Response
{
  "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "not-before-policy": 0,
  "session_state": "12345678-abcd-efgh-ijkl-1234567890ab",
  "scope": "openid email profile"
}

```

### Authentication Flow (JWT Token)
```mermaid
flowchart TD
    Start(["Start"]) --> ReqHeader[/"Get Authorization header(*1)"/]
    ReqHeader --> CheckHeader{"Is header present and starts with Bearer?"}
    CheckHeader -- No --> ReturnNone1[["Return None: unauthenticated"]]
    CheckHeader -- Yes --> TokenParts["Split Authorization header"]
    TokenParts --> CheckTokenFormat{"Is token format valid?"}
    CheckTokenFormat -- No --> Error401A[["Raise 401: Invalid token format"]]
    CheckTokenFormat -- Yes --> GetJWKS["Call cert_endpoint to get JWKS keys(*2)"]
    GetJWKS --> ParseHeader["Parse token header to get 'kid'"]
    ParseHeader --> FindKey["Find matching key in JWKS with kid, use=sig, alg=RS256"]
    FindKey --> BuildPublicKey["Build RSA public key from JWK"]
    BuildPublicKey --> DecodeJWT["Decode JWT using public key"]
    DecodeJWT --> DecodeResult{"Was decoding successful?"}
    DecodeResult -- Error --> Error401B[["Raise 401: Token expired or invalid"]]
    DecodeResult -- Success --> ExtractRoles["Extract 'groups' from JWT(*3)"]
    ExtractRoles --> CheckGroupName{"KC_GROUP_NAME defined?"}
    CheckGroupName -- No --> Error401C[["Raise 401: Missing group name config"]]
    CheckGroupName -- Yes --> CheckGroupAccess{"Group exists in token groups?"}
    CheckGroupAccess -- No --> Error401D[["Raise 401: Access denied by group"]]
    CheckGroupAccess -- Yes --> GetUserInfo["Call get_user_info with token(*4)"]
    GetUserInfo --> CheckUserInfo{"User info includes username?"}
    CheckUserInfo -- No --> Error401E[["Raise 401: Incomplete user info"]]
    CheckUserInfo -- Yes -->  UserInfo{"User record is exist?"}
    UserInfo -- Yes --> LookupUser[("Get User from DB by username")]
    UserInfo -- No  -->  CreateUser["Create user and profile"]
    LookupUser --> ReturnUser[["Return user object"]]
    CreateUser --> ReturnUser
    ReturnUser --> End(["End"])
    ReturnNone1 --> End
    Error401A --> End
    Error401B --> End
    Error401C --> End
    Error401D --> End
    Error401E --> End

    
    classDef rectStyle shape:rect;
    class ParseHeader,ExtractRoles rectStyle;
```
### Attached
***1** :
For any API request.
```json
Header
{
    "Authorization": "Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9..."
} 
```
***2** :
```json
Response
{
  "keys": [
    {
      "kid": "abc123",
      "kty": "RSA",
      "alg": "RS256",
      "use": "sig",
      "n": "0vx7...5Kk",  // modulus (base64url)
      "e": "AQAB"         // exponent (usually AQAB = 65537)
    }
  ]
}      
```
***3** :
```json
decoded token
{
  "sub": "dcd83b2a-1954-41b2-b653-7919b5253907",
  "preferred_username": "admin",
  "email": "admin@example.com",
  "groups": ["harf"]
}
      
```
***4** :
```json
Request
{   
    empty
}       
```
```json
Header
{
    "Authorization": "Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9..."
}       
```
```json
Response
{
  "sub": "12345678-abcd-efgh-ijkl-1234567890ab",
  "preferred_username": "admin",
  "email": "admin@example.com",
}
```

## Logout
```mermaid
flowchart TD
    Start(["Start"]) --> Input[/"POST /glogout with refresh_token(*1)"/]
    Input --> CheckToken{"Is refresh_token present?"}
    CheckToken -- No --> Error400[["Return 400 Missing refresh_token"]]
    CheckToken -- Yes --> BuildPayload["Build logout payload: client_id, client_secret, refresh_token(*2)"]
    BuildPayload -->SendRequest["Send POST request to Keycloak logout endpoint(KC endpoint)"]
    SendRequest --> Success[["Return 200 response: ok (*3)"]]
    SendRequest -- HTTPError --> Error502[["Return 502 Keycloak logout HTTP error"]]
    SendRequest -- Exception --> Error500[["Return 500 Logout failed"]]
    Success --> End(["End"])
    Error502 --> End
    Error500 --> End
    Error400 --> End

```
### Attached
***1** :
For any API request.
```json
Header
{
    "Authorization": "Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9..."
} 
```
```json
Request
{
    "refresh_token": "defxaasTWUzI1NiIsInR5cCI6IawawxSGHJ..."
} 
```
***2** :
```json
Request
{
  "client_id": "alefba-client",
  "client_secret": "jkasjasisdji2434p3443",
  "refresh_token": "defxaasTWUzI1NiIsInR5cCI6IawawxSGHJ..."
  
}      
```
***3** :
```json
response
{ 
  "response": "ok"
}
      
```
## Full SSO Flow Overview 
```mermaid
sequenceDiagram
  actor User as User
  participant ClientApp as Frontend / API Client
  participant Django as Django Backend
  participant Keycloak as Keycloak
  participant DB as DB

  User ->> ClientApp: Submit username & password
  ClientApp ->> Django: POST /grant-login
  Django ->> Keycloak: POST /token (direct login)
  Keycloak -->> Django: access_token + refresh_token
  Django ->> Keycloak: GET /userinfo (with access_token)
  Keycloak -->> Django: user_info (username, sub)
  Django ->> DB: Lookup or create user + SSO_Profile
  DB -->> Django: User instance
  Django -->> ClientApp: Return tokens (200 OK)
  Note over User, Django: User is now authenticated
  User ->> ClientApp: Access protected feature
  ClientApp ->> Django: API request with Bearer token
  Django ->> Keycloak: Get tokens(JWKS)
  Keycloak -->> Django: JWKS (json) 
  Django --> Django: Choose the suitable key and Decode jwt token  
  Django ->> Keycloak: GET /userinfo
  Keycloak -->> Django: user_info
  Django ->> DB: Lookup user by username
  DB -->> Django: User instance
  Django -->> ClientApp: Response from protected API
```
