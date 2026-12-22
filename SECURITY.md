# StockMaster Security Architecture

## Authentication & Password Policy

- **Bcrypt Hashing**: Passwords are hashed locally with `bcrypt` (12 rounds). Plaintext passwords are never stored or logged.
- **Complexity Rules**: Minimum 8 characters, requiring uppercase, lowercase, digit, and special character.
- **JWT Tokens**: Signed locally with `HS256` (`PyJWT`). Access tokens expire in 60 minutes; refresh tokens expire in 7 days.
- **Account Lockout**: 5 consecutive failed login attempts lock the account for 15 minutes (`MAX_FAILED_LOGIN_ATTEMPTS=5`).

## Role-Based Access Control (RBAC)

8 enterprise roles with 43 granular permissions (`module:action`):
- `super_admin` (full system + backup/restore)
- `administrator`
- `inventory_manager`
- `warehouse_manager`
- `purchase_manager`
- `sales_manager`
- `accountant`
- `employee`

## Audit & Transport Hardening

- Every login attempt (success and failure) is recorded in `login_history`.
- All critical mutations are recorded in the immutable `audit_logs` table.
- Security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store`) are enforced on every API response.
- Local `SlidingWindowRateLimiter` protects endpoints from abuse without external dependencies.
