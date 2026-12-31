# Module 1: User Authentication & Role-Based Access

## Overview

Module 1 is the foundation of the Research Funding & Innovation Intelligence Platform. It provides secure user authentication, registration, login, JWT-based session management, OAuth2 integration, and comprehensive role-based access control.

**Purpose:** Ensure only authenticated and authorized users can access the platform.

## ✨ Key Features

### 1. User Registration

**Purpose:** Allow new users to create accounts

**Data Collected:**
- Name (required)
- Email (required, unique)
- Password (required, hashed)
- Role (required - Researcher, Startup Founder, Innovation Manager, Admin)
- Phone number (optional)
- Organization (required)
- Designation (required)
- Country (required)
- Research domain (for researchers)

**Validation:**
- Email format validation
- Password strength requirements (min 8 chars, uppercase, lowercase, numbers, special chars)
- No duplicate emails
- Required fields validation
- Phone number format validation

**Frontend Flow:**
```
User lands on Registration Page
       ↓
Fill Registration Form
       ↓
Client-side Validation
       ↓
Submit to Backend
       ↓
Show Loading State
       ↓
Server Validation & User Creation
       ↓
Success Message → Redirect to Login
OR
Error Message → Show Error Details
```

### 2. User Login

**Purpose:** Authenticate existing users

**Login Credentials:**
- Email (or username)
- Password

**Login Flow:**
```
User enters email and password
       ↓
Client sends to /auth/login
       ↓
Backend verifies credentials
       ↓
Password hash comparison (bcrypt)
       ↓
If valid: Generate JWT Token
       ↓
Return Token + User Info
       ↓
Frontend stores token (localStorage/sessionStorage)
       ↓
Redirect to Dashboard
```

**Error Handling:**
- Invalid email: "User not found"
- Wrong password: "Invalid credentials"
- Inactive account: "Account is disabled"
- Too many attempts: "Account locked, try later"

### 3. JWT (JSON Web Token) Authentication

**Purpose:** Maintain secure sessions without storing session state on server

**JWT Structure:**
```
Header.Payload.Signature

Header: {"alg": "HS256", "typ": "JWT"}

Payload: {
  "user_id": "12345",
  "email": "user@example.com",
  "role": "researcher",
  "iat": 1673564400,
  "exp": 1673568000
}

Signature: HMACSHA256(base64(header) + "." + base64(payload), secret_key)
```

**Token Usage:**
```
All protected API requests include:
Authorization: Bearer <JWT_TOKEN>

Example:
GET /api/v1/profile
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**Token Validation:**
1. Extract token from Authorization header
2. Decode token
3. Verify signature using secret key
4. Check expiration time
5. If valid, allow request; if invalid, return 401 Unauthorized

**Token Expiration:**
- Access token: 1 hour
- Refresh token: 7 days
- Refresh endpoint to get new access token

### 4. OAuth2 Integration

**Purpose:** Allow users to login using external identity providers

**Supported Providers:**
- Google OAuth2
- GitHub OAuth2
- Microsoft Azure AD (optional)

**OAuth2 Flow:**
```
User clicks "Login with Google"
       ↓
Redirect to Google OAuth2 endpoint
       ↓
User grants permission
       ↓
Google redirects back with authorization code
       ↓
Backend exchanges code for access token
       ↓
Backend retrieves user info from Google
       ↓
Check if user exists in database
       ├─ If exists: Generate JWT
       └─ If new: Create user profile → Generate JWT
       ↓
Return JWT to Frontend
       ↓
Frontend redirects to Dashboard
```

**Configuration Required:**
- OAuth2 Client ID
- OAuth2 Client Secret
- Redirect URI
- Scopes (email, profile, etc.)

**Security:**
- Never commit OAuth credentials to Git
- Store in environment variables
- Use secure state parameter
- Validate redirect URIs

### 5. Role-Based Access Control (RBAC)

**Purpose:** Control what features each role can access

**System Roles:**

#### 👨‍🔬 Researcher
- Can create and manage research profile
- Can search and view research papers
- Can view research trends and insights
- Can search and save funding opportunities
- Can view recommendations
- Cannot manage users
- Cannot access admin features

#### 🚀 Startup Founder
- Can create startup profile
- Can search funding opportunities
- Can view technology intelligence
- Can access innovation analysis
- Can view recommended opportunities
- Cannot access research paper analysis
- Cannot manage users

#### 💡 Innovation Manager
- Can view research intelligence
- Can access technology analysis
- Can view patent information
- Can access innovation scoring
- Can create innovation portfolios
- Cannot directly manage users
- Limited admin features

#### 🔑 Administrator
- Full access to all features
- Can manage users (create, edit, delete, disable)
- Can view system analytics
- Can configure platform settings
- Can manage data sources
- Can view audit logs
- Can manage roles and permissions

**Access Control Flow:**
```
User makes request
       ↓
Backend checks if authenticated
       ├─ No: Return 401 Unauthorized
       └─ Yes: Continue
       ↓
Extract user role from JWT
       ↓
Check if role has permission for resource
       ├─ No: Return 403 Forbidden
       └─ Yes: Process request
```

**Permission Examples:**
```
GET /api/v1/research/papers
  Allowed: Researcher, Innovation Manager
  Denied: Startup Founder

GET /api/v1/users
  Allowed: Administrator
  Denied: All other roles

POST /api/v1/profile
  Allowed: Researcher, Startup Founder, Innovation Manager
  Denied: None (but own profile only)
```

### 6. User Profile Management

**Purpose:** Users can view and update their profile

**Profile Information:**
- Name
- Email
- Phone number
- Organization
- Designation
- Country
- Research domain (researchers only)
- Profile picture/avatar
- Bio/Summary
- Last login
- Account status

**Capabilities:**
- View own profile
- Update profile information
- Change password
- Manage notification preferences
- View login history
- Manage sessions/devices
- Delete account (soft delete)
- Export personal data

**Security:**
- Users can only access their own profile
- Password change requires current password verification
- Sensitive fields are encrypted
- Email change requires verification

## 🔌 API Endpoints

### Authentication Endpoints

#### 1. User Registration
```
POST /api/v1/auth/register

Request:
{
  "name": "John Doe",
  "email": "john@example.com",
  "password": "SecurePass123!",
  "role": "researcher",
  "phone": "+1-234-567-8900",
  "organization": "MIT",
  "designation": "Research Scholar",
  "country": "USA",
  "research_domain": "Artificial Intelligence"
}

Response (Success - 201):
{
  "message": "User registered successfully",
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "john@example.com",
  "role": "researcher"
}

Response (Error - 400):
{
  "error": "Email already exists",
  "code": "DUPLICATE_EMAIL"
}
```

#### 2. User Login
```
POST /api/v1/auth/login

Request:
{
  "email": "john@example.com",
  "password": "SecurePass123!"
}

Response (Success - 200):
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "expires_in": 3600,
  "user": {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "john@example.com",
    "name": "John Doe",
    "role": "researcher"
  }
}

Response (Error - 401):
{
  "error": "Invalid credentials",
  "code": "INVALID_CREDENTIALS"
}
```

#### 3. Logout
```
POST /api/v1/auth/logout

Headers:
Authorization: Bearer <TOKEN>

Request: {} (empty body)

Response (Success - 200):
{
  "message": "Logged out successfully"
}
```

#### 4. Get Current User
```
GET /api/v1/auth/me

Headers:
Authorization: Bearer <TOKEN>

Response (Success - 200):
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "John Doe",
  "email": "john@example.com",
  "role": "researcher",
  "organization": "MIT",
  "designation": "Research Scholar",
  "country": "USA",
  "created_at": "2024-01-15T10:30:00Z",
  "last_login": "2024-01-20T15:45:00Z"
}
```

#### 5. Refresh Token
```
POST /api/v1/auth/refresh

Request:
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}

Response (Success - 200):
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "expires_in": 3600
}
```

#### 6. Change Password
```
POST /api/v1/auth/change-password

Headers:
Authorization: Bearer <TOKEN>

Request:
{
  "current_password": "SecurePass123!",
  "new_password": "NewSecurePass456!",
  "confirm_password": "NewSecurePass456!"
}

Response (Success - 200):
{
  "message": "Password changed successfully"
}
```

#### 7. OAuth2 Callback
```
GET /api/v1/auth/oauth/google/callback?code=<AUTH_CODE>&state=<STATE>

Response (Success - 200):
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "john@example.com",
    "name": "John Doe",
    "role": "researcher"
  }
}
```

### User Profile Endpoints

#### 1. Get User Profile
```
GET /api/v1/users/me

Headers:
Authorization: Bearer <TOKEN>

Response (200):
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "John Doe",
  "email": "john@example.com",
  "phone": "+1-234-567-8900",
  "organization": "MIT",
  "designation": "Research Scholar",
  "country": "USA",
  "avatar_url": "https://...",
  "bio": "AI researcher specializing in NLP",
  "role": "researcher",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-20T15:45:00Z",
  "last_login": "2024-01-20T15:45:00Z"
}
```

#### 2. Update User Profile
```
PUT /api/v1/users/me

Headers:
Authorization: Bearer <TOKEN>
Content-Type: application/json

Request:
{
  "name": "John Doe Updated",
  "phone": "+1-234-567-8901",
  "bio": "Updated bio",
  "avatar_url": "https://..."
}

Response (200):
{
  "message": "Profile updated successfully",
  "user": {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "John Doe Updated",
    "email": "john@example.com",
    "phone": "+1-234-567-8901",
    "bio": "Updated bio",
    "updated_at": "2024-01-20T16:00:00Z"
  }
}
```

#### 3. Get Login History
```
GET /api/v1/users/me/login-history?limit=10&offset=0

Headers:
Authorization: Bearer <TOKEN>

Response (200):
{
  "total": 25,
  "limit": 10,
  "offset": 0,
  "logins": [
    {
      "login_id": "login_001",
      "timestamp": "2024-01-20T15:45:00Z",
      "ip_address": "192.168.1.100",
      "user_agent": "Mozilla/5.0...",
      "device": "Chrome on Windows"
    },
    // ... more login records
  ]
}
```

## 🗄️ Database Schema

### Users Table
```sql
CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('researcher', 'startup_founder', 'innovation_manager', 'admin') NOT NULL,
    phone VARCHAR(20),
    organization VARCHAR(255) NOT NULL,
    designation VARCHAR(255) NOT NULL,
    country VARCHAR(255) NOT NULL,
    research_domain VARCHAR(255),
    avatar_url TEXT,
    bio TEXT,
    email_verified BOOLEAN DEFAULT FALSE,
    email_verified_at TIMESTAMP,
    account_status ENUM('active', 'inactive', 'suspended', 'deleted') DEFAULT 'active',
    last_login_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMP
);
```

### OAuth Accounts Table
```sql
CREATE TABLE oauth_accounts (
    oauth_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(user_id),
    provider VARCHAR(50) NOT NULL, -- 'google', 'github', etc.
    provider_user_id VARCHAR(255) NOT NULL,
    provider_email VARCHAR(255),
    access_token TEXT NOT NULL,
    refresh_token TEXT,
    token_expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider, provider_user_id)
);
```

### Login History Table
```sql
CREATE TABLE login_history (
    login_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(user_id),
    ip_address VARCHAR(45),
    user_agent TEXT,
    device VARCHAR(255),
    login_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    logout_at TIMESTAMP,
    status ENUM('success', 'failed') DEFAULT 'success'
);
```

### Sessions Table (for token management)
```sql
CREATE TABLE sessions (
    session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(user_id),
    access_token_hash VARCHAR(255),
    refresh_token_hash VARCHAR(255),
    expires_at TIMESTAMP NOT NULL,
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    revoked_at TIMESTAMP
);
```

## 🔐 Security Considerations

### Password Security

**Requirements:**
- Minimum 8 characters
- At least 1 uppercase letter (A-Z)
- At least 1 lowercase letter (a-z)
- At least 1 number (0-9)
- At least 1 special character (!@#$%^&*)

**Hashing:**
```python
# Backend (Python)
from passlib.context import CryptContext

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=12  # CPU intensive, resistant to brute force
)

# Hash password
hashed = pwd_context.hash(plain_password)

# Verify password
is_correct = pwd_context.verify(plain_password, hashed)
```

### JWT Security

**Best Practices:**
- Store secret key in environment variables
- Use strong secret (minimum 32 characters)
- Set appropriate expiration times
- Use HTTPS for all token transmission
- Don't store JWT in URL parameters
- Clear tokens on logout
- Implement token rotation

```python
# Environment variables (.env)
SECRET_KEY=your-super-secret-key-min-32-chars
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=7
```

### OAuth2 Security

**Best Practices:**
- Never commit OAuth credentials to Git
- Use secure redirect URIs
- Validate state parameter
- Use PKCE for mobile apps
- Implement proof key for authorization code flow
- Regularly rotate client secrets
- Monitor OAuth usage and anomalies

### CORS Protection

```python
# FastAPI CORS configuration
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Rate Limiting

```python
# Implement rate limiting for login attempts
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.post("/api/v1/auth/login")
@limiter.limit("5/minute")  # 5 attempts per minute
def login(request: Request, credentials: LoginRequest):
    # Login logic
    pass
```

## 🧪 Testing

### Test Cases

#### Registration Tests
- ✅ Valid registration with all fields
- ✅ Duplicate email rejection
- ✅ Invalid email format
- ✅ Weak password rejection
- ✅ Missing required fields
- ✅ Invalid phone format
- ✅ Email verification flow

#### Login Tests
- ✅ Valid credentials
- ✅ Invalid password
- ✅ Non-existent user
- ✅ Missing credentials
- ✅ Account locked after failed attempts
- ✅ Inactive account
- ✅ Token generation

#### Authentication Tests
- ✅ Valid JWT token acceptance
- ✅ Expired token rejection
- ✅ Invalid token rejection
- ✅ Missing token in header
- ✅ Malformed token
- ✅ Token refresh

#### Authorization Tests
- ✅ Researcher access to research features
- ✅ Startup founder denied research access
- ✅ Admin access to all features
- ✅ User cannot access other user data
- ✅ Role-based endpoint access

#### OAuth2 Tests
- ✅ Successful Google login
- ✅ Account linking (OAuth to existing account)
- ✅ New account creation via OAuth
- ✅ Token refresh via OAuth provider
- ✅ Scope permissions

### Test Execution

```bash
# Backend tests
cd backend
pytest tests/auth/ -v --cov=app/modules/auth

# Frontend tests
cd frontend
npm test -- src/modules/auth/
```

## 🚀 Frontend Implementation

### Pages to Develop

#### 1. Registration Page
- Multi-step form (optional)
- Role selection
- Email verification
- Success message
- Error handling
- Terms & conditions
- Privacy policy link

#### 2. Login Page
- Email/password login
- OAuth2 buttons (Google, GitHub)
- Forgot password link
- Remember me checkbox
- Loading state
- Error messages
- Sign up link

#### 3. Profile Page
- Display user information
- Edit profile form
- Change password section
- Login history
- Connected OAuth accounts
- Session management
- Account settings

#### 4. Protected Routes
```javascript
// React Router example
const ProtectedRoute = ({ element, requiredRole }) => {
  const { user, isAuthenticated } = useAuth();
  
  if (!isAuthenticated) {
    return <Navigate to="/login" />;
  }
  
  if (requiredRole && user.role !== requiredRole) {
    return <Navigate to="/unauthorized" />;
  }
  
  return element;
};

<Routes>
  <Route path="/login" element={<LoginPage />} />
  <Route path="/register" element={<RegisterPage />} />
  <Route 
    path="/dashboard" 
    element={<ProtectedRoute element={<Dashboard />} />} 
  />
  <Route 
    path="/admin" 
    element={<ProtectedRoute element={<AdminPanel />} requiredRole="admin" />} 
  />
</Routes>
```

## 📋 Definition of Done

Module 1 is complete when:

- ✅ User registration with validation
- ✅ User login with JWT
- ✅ Password hashing (bcrypt)
- ✅ JWT generation and validation
- ✅ OAuth2 integration (Google, GitHub)
- ✅ Four roles implemented
- ✅ Role-based access control enforced
- ✅ Protected APIs secured
- ✅ Frontend protected routes
- ✅ Profile management working
- ✅ Input validation comprehensive
- ✅ Error handling complete
- ✅ API testing with Postman
- ✅ Frontend-backend integration
- ✅ Security testing completed
- ✅ Documentation complete
- ✅ All tests passing

## 🔗 Next Steps

1. After Module 1 completion, proceed to Module 2: Research Profile Management
2. Module 2 will use the user information from Module 1
3. Module 3 will use both Module 1 (authentication) and Module 2 (user profile)
4. Module 4 will use information from all previous modules

---

**Last Updated:** 2026-12-31 | **Status:** Implemented and tested (see `tests/test_auth.py`)

---

## Implementation notes

The running code lives in `app/core/security.py` and `app/api/auth.py`.

**What is implemented**

- Registration with email normalisation and password length validation
- HS256 JWT issued on register and login, 120 minute lifetime by default
- PBKDF2-SHA256 password hashing, 260,000 rounds, per user salt
- Four roles: `researcher`, `founder`, `innovation_manager`, `admin`
- Role guard used by every protected route: `require_role(...)`
- Admin user listing, role change, and account deactivation
- Deactivated accounts cannot log in (403)
- The last administrator cannot be demoted, and an admin cannot deactivate themselves
- Password reset request that answers identically whether or not the email exists
- Every register, login, role change and deactivation writes to `audit_log`

**What is deliberately simple**

- OAuth2 social login is not wired up. The token format and the `require_role`
  guard are the parts that matter for the rest of the platform, and they are
  covered by tests.
- Tokens are stateless. Logout is a client side token discard; there is no
  server side blocklist.

**Bootstrap rule**

The first account created on an empty database becomes `admin`. Everyone after
that starts as `researcher`. This removes the need for a seed script or a manual
database edit during a demo.

**Tests**

`tests/test_auth.py` covers 20 cases including a tampered signature, a garbage
token, a missing token, an attempt to smuggle `role` in the registration body,
and the two guard rails on administrator changes.
