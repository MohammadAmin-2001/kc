# Let's Get Started

## Install the Package
1- Clone the project from GitLab:
```git

git clone https://gitlab.roshan-ai.ir/roshan-ai/devops/sso.git
```

2- Update INSTALLED_APPS in settings.py:
```python
# settings.py
INSTALLED_APPS = [
    'kc', # MUST be before django.contrib.admin and top of all apps 
    ...
]
```
3- Add the Keycloak authentication backend to REST_FRAMEWORK:
```python
# settings.py
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'kc.authentication.backends.KeycloakBearerAuthentication'
    ]
}
```
4- Add kc routes to your root urls.py:
```python
# urls.py
urlpatterns = [
    path('admin/', admin.site.urls),
    path('auth', include("kc.urls"))
]
```

After configuration, the DRF system will use Keycloak Bearer token authentication.

for api calling at first we must be have a token as ```access_token```.
to get an ```access_token```, call the glogin API:
```http
POST http://localhost:8000/glogin
Content-Type: application/json

{
    "username": "bob",
    "password": "yourpassword",
    "otp_code": "123456" # optional
}
```
after post request you should recieve tokens.
```python
{
    "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "expires_in": 300,
    "refresh_expires_in": 1800,
    "token_type": "Bearer",
    "id_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    "scope": "openid email profile"
}
```

for Send the token in the Authorization header:
```http
header
 Authorization: Bearer <access_token>
```

# How to use kc auth for django admin panel(authentication + otp)

1- Change ```AUTHENTICATION_BACKENDS``` in settings.py
```python
# settings.py
AUTHENTICATION_BACKENDS = [
    'kc.admin.backends.KeycloakAdminBackend',
    'django.contrib.auth.backends.ModelBackend',
]
```
2- Add keycloak middleware for managing django sessions.
```python

MIDDLEWARE = [
    ...
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'kc.admin.middleware.KeycloakSessionMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    ...
]
```
3- Change templates Dirs path list to :
```python 
# settings.py
import os

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],  
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]
```


4- For change admin form we should use:
```python
#urls.py
from kc.admin.forms import AdminAuthenticationWithOTPForm
admin.site.login_form = AdminAuthenticationWithOTPForm
admin.site.login_template = "admin/login_otp.html"
urlpatterns = [
    ....
]
```
After applying these changes, the Django admin panel will use the new login form with OTP support.  
!['admin-panel'](images/admin-panel.png)


# Clinet
---

## 🚀 Initialization

```python
from kc.authentication.clients import KeycloakAuthClient
from kc.config import KeycloakConfig

# Method 1: Default config
client = KeycloakAuthClient()

# Method 2: Custom config
config = KeycloakConfig()
client = KeycloakAuthClient(config)
```

### Constructor

```python
KeycloakAuthClient(config: Optional[KeycloakConfig] = None)
```

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `config` | `KeycloakConfig` | No | Configuration object. If None, uses default |

---

## 📚 Methods

### 1. direct_login()

Login user with username and password (Resource Owner Password Credentials grant).

```python
tokens = client.direct_login(
    username="john.doe",
    password="SecurePass123!"
)
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `username` | `str` | **Yes** | User's username |
| `password` | `str` | **Yes** | User's password |

#### Returns

**Type:** `Dict`

```python
{
    "access_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "expires_in": 300,
    "refresh_expires_in": 1800,
    "token_type": "Bearer",
    "id_token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    "scope": "openid email profile"
}
```

#### Raises

- `KeycloakAuthenticationError` - Invalid credentials
- `KeycloakConnectionError` - Connection to Keycloak failed

#### Example

```python
try:
    tokens = client.direct_login("john.doe", "MyPassword123!")
    print(f"Access Token: {tokens['access_token'][:20]}...")
    print(f"Expires in: {tokens['expires_in']} seconds")
except KeycloakAuthenticationError:
    print("Invalid username or password")
except KeycloakConnectionError:
    print("Cannot connect to Keycloak server")
```

---

### 2. get_user_info()

Fetch user information using access token.

```python
user_info = client.get_user_info("eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...")
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `access_token` | `str` | **Yes** | Valid access token from login |

#### Returns

**Type:** `Dict`

```python
{
    "sub": "f7a8b9c0-1234-5678-90ab-cdef12345678",
    "preferred_username": "john.doe",
    "email": "john@example.com",
    "email_verified": True,
    "given_name": "John",
    "family_name": "Doe",
    "name": "John Doe"
}
```

#### Raises

- `KeycloakAuthenticationError` - Invalid or expired token
- `KeycloakConnectionError` - Connection failed

#### Example

```python
access_token = tokens['access_token']
user_info = client.get_user_info(access_token)

print(f"User ID: {user_info['sub']}")
print(f"Username: {user_info['preferred_username']}")
print(f"Email: {user_info['email']}")
print(f"Name: {user_info['given_name']} {user_info['family_name']}")
```

---

### 3. refresh_token()

Get new access token using refresh token.

```python
new_tokens = client.refresh_token("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...")
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `refresh_token` | `str` | **Yes** | Valid refresh token |

#### Returns

**Type:** `Dict` - New tokens (same structure as `direct_login()`)

#### Raises

- `KeycloakAuthenticationError` - Refresh token expired or invalid
- `KeycloakConnectionError` - Connection failed

#### Example

```python
try:
    new_tokens = client.refresh_token(old_refresh_token)
    access_token = new_tokens['access_token']
    refresh_token = new_tokens['refresh_token']
    print("Token refreshed successfully")
except KeycloakAuthenticationError:
    print("Refresh token expired - user must login again")
```

---

### 4. logout()

Logout user by invalidating refresh token.

```python
client.logout("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...")
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `refresh_token` | `str` | **Yes** | Refresh token to invalidate |

#### Returns

**Type:** `None`

#### Raises

- `KeycloakAuthenticationError` - Logout failed
- `KeycloakConnectionError` - Connection failed

#### Example

```python
try:
    client.logout(refresh_token)
    print("User logged out successfully")
except KeycloakAuthenticationError as e:
    print(f"Logout failed: {str(e)}")
```

---

### 5. get_authorization_url()

Build OAuth2 authorization URL for authorization code flow.

```python
auth_url = client.get_authorization_url(
    redirect_uri="http://localhost:8000/callback",
    state="random-state-123",
    scope="openid email profile"
)
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `redirect_uri` | `str` | **Yes** | Callback URL after authentication |
| `state` | `str` | No | State parameter for CSRF protection |
| `scope` | `str` | No | Custom scopes (uses default if not provided) |

#### Returns

**Type:** `str` - Complete authorization URL

**Example:**
```
http://localhost:18086/realms/roshan/protocol/openid-connect/auth?client_id=test_client&redirect_uri=http%3A%2F%2Flocalhost%3A8000%2Fcallback&response_type=code&scope=openid+email+profile&state=random-state-123
```

#### Example

```python
# Redirect user to this URL
auth_url = client.get_authorization_url(
    redirect_uri="http://localhost:8000/callback",
    state="csrf-protection-token"
)

# In Django view
from django.shortcuts import redirect
return redirect(auth_url)
```

---

### 6. exchange_code_for_token()

Exchange authorization code for tokens (OAuth2 authorization code flow).

```python
tokens = client.exchange_code_for_token(
    code="auth_code_from_callback",
    redirect_uri="http://localhost:8000/callback"
)
```

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `code` | `str` | **Yes** | Authorization code from callback |
| `redirect_uri` | `str` | **Yes** | Same redirect URI used in authorization |

#### Returns

**Type:** `Dict` - Tokens (same structure as `direct_login()`)

#### Raises

- `KeycloakAuthenticationError` - Code exchange failed
- `KeycloakConnectionError` - Connection failed

#### Example

```python
# In your callback view
def callback(request):
    code = request.GET.get('code')
    
    try:
        tokens = client.exchange_code_for_token(
            code=code,
            redirect_uri="http://localhost:8000/callback"
        )
        # Save tokens to session
        request.session['access_token'] = tokens['access_token']
        return redirect('dashboard')
    except KeycloakAuthenticationError:
        return redirect('login')
```

---

### 7. decode_token()

Decode and validate JWT token.

```python
payload = client.decode_token(
    token="eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
    expected_audience="account",
    verify=True
)
```

#### Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `token` | `str` | **Yes** | - | JWT token to decode |
| `expected_audience` | `str` | No | `"account"` | Expected audience claim |
| `verify` | `bool` | No | `True` | Verify signature and claims |

#### Returns

**Type:** `Dict` - Decoded token payload

```python
{
    "sub": "user-id-123",
    "preferred_username": "john.doe",
    "email": "john@example.com",
    "iat": 1640000000,
    "exp": 1640000300,
    "aud": "account",
    "iss": "http://localhost:18086/realms/roshan"
}
```

#### Raises

- `KeycloakAuthenticationError` - Invalid token or validation failed
- `KeycloakConnectionError` - Failed to fetch public keys

#### Example

```python
# Decode without verification (not recommended)
payload = client.decode_token(token, verify=False)

# Decode with verification (recommended)
try:
    payload = client.decode_token(token, verify=True)
    print(f"Token valid for user: {payload['preferred_username']}")
    print(f"Expires at: {payload['exp']}")
except KeycloakAuthenticationError:
    print("Invalid or expired token")
```

---

## 📦 Response Objects

### Token Response

```python
{
    "access_token": str,      # JWT access token (use for API calls)
    "refresh_token": str,     # Refresh token (use to get new access token)
    "expires_in": int,        # Access token lifetime in seconds (e.g., 300)
    "refresh_expires_in": int,# Refresh token lifetime in seconds (e.g., 1800)
    "token_type": str,        # Always "Bearer"
    "id_token": str,          # OpenID Connect ID token (optional)
    "scope": str              # Granted scopes
}
```

### User Info Response

```python
{
    "sub": str,                    # User ID (UUID) - unique identifier
    "preferred_username": str,     # Username
    "email": str,                  # Email address
    "email_verified": bool,        # Is email verified
    "given_name": str,             # First name
    "family_name": str,            # Last name
    "name": str                    # Full name
}
```

---
## 👤 User Operations

### 1️⃣ create_user()

**Create a new user in Keycloak**

```python
user_id = admin.create_user(
    username="john.doe",
    password="TempPass123!",
    email="john@example.com",
    first_name="John",
    last_name="Doe",
    enabled=True,
    email_verified=False,
    temporary_password=False
)
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `username` | str | ✅ Yes | - | Unique username |
| `password` | str | ✅ Yes | - | Initial password |
| `email` | str | No | `{username}@gmail.com` | Email address |
| `first_name` | str | No | `{username}_firstName` | First name |
| `last_name` | str | No | `{username}_lastname` | Last name |
| `enabled` | bool | No | `True` | User account enabled |
| `email_verified` | bool | No | `False` | Email verified status |
| `temporary_password` | bool | No | `False` | Force password change on login |

**Returns:** User ID (UUID string)

**Raises:** `KeycloakAdminError`

---

### 2️⃣ get_user()

**Get user by ID**

```python
user = admin.get_user("a1b2c3d4-e5f6-7890-...")
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `user_id` | str | ✅ Yes | User ID (UUID) |

**Returns:** User dict

```python
{
    "id": "uuid",
    "username": "john.doe",
    "email": "john@example.com",
    "firstName": "John",
    "lastName": "Doe",
    "enabled": True,
    "emailVerified": False
}
```

**Raises:** `KeycloakUserNotFoundError`

---

### 3️⃣ get_user_by_username()

**Get user by username**

```python
# Get full user object
user = admin.get_user_by_username("john.doe")

# Get only user ID
user_id = admin.get_user_by_username("john.doe", get_id=True)
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `username` | str | ✅ Yes | - | Username to search |
| `get_id` | bool | No | `False` | Return only ID if True |

**Returns:** 
- If `get_id=False`: User dict or `None`
- If `get_id=True`: User ID string or `None`

---

### 4️⃣ list_users()

**List users with pagination**

```python
# Get first 50 users
users = admin.list_users(first=0, max=50)

# Search users
users = admin.list_users(search="john")

# Get next page
users = admin.list_users(first=50, max=50)
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `first` | int | No | `0` | First result (offset) |
| `max` | int | No | `100` | Max results per page |
| `search` | str | No | `None` | Search username/email/name |

**Returns:** `List[Dict]` - List of users

---

### 5️⃣ delete_user()

**Permanently delete user**

```python
admin.delete_user("user-id-here")
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `user_id` | str | ✅ Yes | User ID to delete |

**Returns:** `None`

**⚠️ WARNING:** Cannot be undone!

---

### 6️⃣ set_user_password()

**Set or reset user password**

```python
# Permanent password
admin.set_user_password(user_id, "NewPass123!", temporary=False)

# Temporary password (must change on login)
admin.set_user_password(user_id, "TempPass123!", temporary=True)
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `user_id` | str | ✅ Yes | - | User ID |
| `password` | str | ✅ Yes | - | New password |
| `temporary` | bool | No | `False` | Force change on login |

**Returns:** `None`

---

### 7️⃣ count_users()

**Get total user count**

```python
total = admin.count_users()
print(f"Total users: {total}")
```

**Returns:** `int` - Total users in realm

---

## 👥 Group Operations

### 1️⃣ create_group()

**Create a new group**

```python
# Top-level group
group_id = admin.create_group("Developers")

# Subgroup
subgroup_id = admin.create_group("Backend", parent_id=group_id)
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `name` | str | ✅ Yes | - | Group name |
| `parent_id` | str | No | `None` | Parent group ID |

**Returns:** Group ID (UUID string)

---

### 2️⃣ get_group()

**Get group by ID**

```python
group = admin.get_group("group-id-here")
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `group_id` | str | ✅ Yes | Group ID |

**Returns:** Group dict

```python
{
    "id": "uuid",
    "name": "Developers",
    "path": "/Developers",
    "subGroups": [...]
}
```

---

### 3️⃣ get_group_by_name()

**Get group by name**

```python
group = admin.get_group_by_name("Developers")
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `name` | str | ✅ Yes | - | Group name |
| `parent_id` | str | No | `None` | Search within parent |

**Returns:** Group dict or `None`

---

### 4️⃣ list_groups()

**List all groups**

```python
groups = admin.list_groups(first=0, max=100, search=None)
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `first` | int | No | `0` | First result index |
| `max` | int | No | `100` | Max results |
| `search` | str | No | `None` | Search string |

**Returns:** `List[Dict]` - List of groups (includes subgroups)

---

### 5️⃣ delete_group()

**Delete group permanently**

```python
admin.delete_group("group-id-here")
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `group_id` | str | ✅ Yes | Group ID to delete |

**Returns:** `None`

**⚠️ WARNING:** Also deletes all subgroups!

---

### 6️⃣ count_groups()

**Get total group count**

```python
total = admin.count_groups()
```

**Returns:** `int` - Total groups

---

## 🔗 User-Group Operations

### 1️⃣ add_user_to_group()

**Add user to group**

```python
admin.add_user_to_group(user_id, group_id)
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `user_id` | str | ✅ Yes | User ID |
| `group_id` | str | ✅ Yes | Group ID |

**Returns:** `None`

---

### 2️⃣ remove_user_from_group()

**Remove user from group**

```python
admin.remove_user_from_group(user_id, group_id)
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `user_id` | str | ✅ Yes | User ID |
| `group_id` | str | ✅ Yes | Group ID |

**Returns:** `None`

---

### 3️⃣ get_user_groups()

**Get all groups user belongs to**

```python
groups = admin.get_user_groups(user_id)
for group in groups:
    print(group['name'])
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `user_id` | str | ✅ Yes | User ID |

**Returns:** `List[Dict]` - List of groups

---

### 4️⃣ get_group_members()

**Get all users in group**

```python
members = admin.get_group_members(group_id, first=0, max=100)
for member in members:
    print(member['username'])
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `group_id` | str | ✅ Yes | - | Group ID |
| `first` | int | No | `0` | First result index |
| `max` | int | No | `100` | Max results |

**Returns:** `List[Dict]` - List of users

---

## 📂 Subgroup Operations

### 1️⃣ get_subgroups()

**Get subgroups of parent**

```python
subgroups = admin.get_subgroups("parent-group-id")
```

**Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `parent_group_id` | str | ✅ Yes | Parent group ID |

**Returns:** `List[Dict]` - List of subgroups

---

### 2️⃣ create_subgroup()

**Create subgroup under parent**

```python
subgroup_id = admin.create_subgroup(
    parent_group_id="parent-id",
    name="Frontend",
    attributes={"level": "team"}
)
```

**Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `parent_group_id` | str | ✅ Yes | - | Parent group ID |
| `name` | str | ✅ Yes | - | Subgroup name |
| `attributes` | Dict | No | `None` | Custom attributes |

**Returns:** Subgroup ID

---
# Keycloak SSO Flow

This project implements SSO login using **Keycloak**. Below are the diagrams that outline the internal flow of login, authentication, logout, and token-based interaction.

---

##  Login Flow

```mermaid
flowchart TD
    Start(["Start"]) --> Input[/"User submits(POST) username , password and otp(if user configure otp.) /glogin (*1)"/]
    Input --> CheckCreds{"Username and password provided?"}
    CheckCreds -- No --> Error4001[["Return 400: Missing credentials"]]
    CheckCreds -- Yes --> BuildPayload["Build payload: grant_type, client_id, client_secret, username, password, topt(if user configure otp.)"]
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
    "password":"1234",
    "otp_code":"123456"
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
    "password": "1234",
    "topt":"123456"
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
    CheckTokenFormat -- Yes --> GetUserInfo["Call get_user_info with token(*4)"]
    GetUserInfo --> CheckUserInfo{"User info includes username?"}
    CheckUserInfo -- No --> Error401E[["Raise 401: Incomplete user info"]]
    CheckUserInfo -- Yes -->  UserInfo{"User record is exist?"}
    UserInfo -- Yes --> LookupUser[("Get User from DB by username")]
    UserInfo -- No  -->  CreateUser["Create user and profile"]
    LookupUser --> ReturnUser[["Return user object and Token"]]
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
## Has OTP
```mermaid
flowchart TD

A[Receive username*1] --> B[Get Keycloak admin client]

B --> C{User found?}

C -->|No| D[Return has_otp = false]

C -->|Yes| E{OTP configured?}

E -->|Yes| F[Return has_otp = true]

E -->|No| G[Return has_otp = false]

```
### Attached
***1** :
```json
Header
{
    "username": "bob"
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

  User ->> ClientApp: Submit username & password & otp (optional)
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
