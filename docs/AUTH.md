# Authentication and access control

Written for future AI sessions. Code checks permissions, never role names. The only role-to-permission map is `workspace/permissions.py`.

## Model
- `Workspace` > `Membership(user, workspace, role, department, status)`. One user has one membership. A solo user is a workspace with one Owner.
- Sign-up always creates a NEW workspace with the signer as Owner. Nobody self-joins. `account_type` is `solo` (name, `username`, password) or `organization` (adds required organization name, `company_slug` and role, optional `website` and `expected_size`); stored on `Workspace.kind/website/expected_size` and the owner's `Membership.designation`.
- Join only by invite (`Invite`, single use, hashed, 72 h, fixed role) or an admin-created account (temporary password, `User.must_change_password`).
- Every workspace row has `workspace`; `views.ws(Model)` and `policies.document_queryset(actor)` filter by it FIRST, then `AccessScope` applies.
- Audit: one SHA-256 chain per workspace (`AuditEvent.workspace`); `workspace_id=None` is the platform chain.

## Roles (rank) and permissions
| Role | Rank | Permissions |
|---|---|---|
| owner | 100 | `*` (exactly one, protected) |
| admin | 80 | documents.view_all/upload/manage, rooms.create/post/view_all, chat.use, departments.manage, users.invite, users.manage, roles.edit, audit.view, announcements.manage |
| manager | 60 | documents.upload, rooms.create/post, chat.use, users.invite_scoped, users.manage_scoped |
| member | 40 | documents.upload, rooms.post, chat.use |
| viewer | 20 | chat.use |

`audit.view` is delegable to any role. Custom roles: rank below the creator's, permissions a subset of the creator's. System roles cannot be edited.

## Rules (`workspace/access.py`)
- Nobody assigns, invites into or edits a role at or above their own rank. The Owner role cannot be granted.
- Managing a member needs rank above the target, and `users.manage`, or `users.manage_scoped` with the target in a managed department or reporting line.
- The Owner cannot be demoted, deactivated or removed. Nobody manages themselves. Deactivate, never delete.
- Reporting lines and managed departments: `users.manage` only.
- People-level records (attendance, timelines) follow `workspace/hierarchy.py`: self and everyone below.

## Sessions (`workspace/authn.py`)
- Cookies `dt_access` (signed, 15 min, ends on password change) and `dt_refresh` (14 d, path `/api/workspace/auth/`), HttpOnly, SameSite=Lax, Secure when `DEBUG=0`.
- Refresh tokens are stored hashed and rotate on use. Reusing a rotated token revokes its whole family.
- CSRF: every unsafe request needs `X-Requested-With: docutrust`. CORS allows credentials only for configured origins.
- Sign-in names: everyone signs in as `username@company.vercel.app` (`workspace/identity.py`). The company part is the workspace `slug`, unique across the platform and chosen at sign-up (defaults from the organization name). Solo accounts use `username@solo.vercel.app`. Invites and admin-created accounts take a `username` and get the workspace's domain. The name is stored in `User.username` and `User.email`; real email addresses and verification come later. Login accepts `name@company` with or without `.vercel.app`.
- Login: same 401 for wrong username or password; 5 failures per email and IP, 40 per IP, in 15 min, then 429 (Django cache).
- Passwords: Django hashers, min 10 chars, common-password check. Reset tokens: hashed, single use, 1 h.
- Deactivation is checked on every request, so it takes effect at once.

## Endpoints (`/api/workspace/`)
- Public: `auth/signup`, `auth/login`, `auth/logout`, `auth/refresh`, `auth/forgot`, `auth/reset`, `auth/accept-invite`.
- Signed in: `auth/me`, `auth/change-password` (the only calls allowed while the password is temporary).
- `invites/` GET, POST; `invites/<id>/revoke/`.
- `members/` GET, POST (create account, returns `temp_password` once); `members/<id>/` PATCH; `members/<id>/deactivate|reactivate/`.
- Also `roles/`, `departments/`, `audit/`, `documents/`, `chats/`, `rooms/`: all workspace-scoped, each with a permission check.
- The invite URL and temporary password appear only in their creation response.

## Tables
`Workspace`, `Membership`, `WorkspaceRole`, `Invite`, `RefreshToken`, `PasswordResetToken`, `AuditEvent`; `accounts.User` (+ `must_change_password`).

## Environment
`OWNER_EMAIL`, `OWNER_PASSWORD` (create_owner), `DOCUTRUST_SITE_URL` (links in mail), `DOCUTRUST_EMAIL_BACKEND` (default console), `DOCUTRUST_CORS_ALLOWED_ORIGINS`, `DJANGO_SECRET_KEY` (required when `DJANGO_DEBUG=0`).

## Commands
- `python manage.py create_owner`: protected workspace "DocuTrust" and its Owner. Idempotent. Never prints or stores the password.
- `python manage.py auth_selftest`: PASS/FAIL table on data tagged `zz_test_`, deleted in a `finally`. It sends mail to an in-memory backend, so nothing is delivered.
- Test cleanup uses `provisioning.purge_workspace`; audit rows go with their workspace only there.

## Known gaps
- Old pytest files in `tests/` still assume demo personas.
- Unknown-username login failures write one workspace-less audit row (email hash only).
- No email verification on sign-up; no 2FA; no per-workspace rate limit.
