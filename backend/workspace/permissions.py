"""The one place that maps roles to permissions. Code checks permissions, never role names."""

PERMISSIONS = [
    ("documents.view_all", "View every document", "Read, search and cite any document in the workspace."),
    ("documents.upload", "Upload documents", "Add documents to the library."),
    ("documents.manage", "Manage documents", "Upload to any department and change access or delete any document."),
    ("rooms.create", "Create team rooms", "Add rooms and control their scope and members."),
    ("rooms.post", "Post in rooms", "Write messages in rooms the person can open."),
    ("rooms.view_all", "View every room", "Open all rooms, including department and member-only rooms."),
    ("chat.use", "Use AI chat", "Ask questions of the documents they can open."),
    ("departments.manage", "Manage departments", "Create, rename, nest and remove departments."),
    ("users.invite", "Invite people", "Invite people into any department."),
    ("users.invite_scoped", "Invite into own departments", "Invite people into departments they manage."),
    ("users.manage", "Manage members", "Create accounts, change roles, departments and status for anyone below their rank."),
    ("users.manage_scoped", "Manage own team", "Manage members of the departments they manage and their reports."),
    ("roles.edit", "Edit roles", "Create roles and change their permissions."),
    ("audit.view", "View audit log", "Open the audit log, person timelines and integrity checks."),
    ("usage.view", "View usage and limits", "Open the usage page: questions, storage, documents and workspace limits."),
    ("ai.settings", "Manage AI settings", "Choose the default model and whether cloud models may be used."),
    ("workspace.manage", "Manage the workspace", "Edit the organization details and delete the workspace. Held only by the Owner."),
    ("announcements.manage", "Manage announcements", "Post, pin and remove workspace announcements."),
    ("templates.manage", "Manage letter templates", "Save the company's own letter wording and set the letterhead."),
]
ALL_KEYS = {key for key, _label, _desc in PERMISSIONS}
# Permissions that may be granted to any role (delegation) but never implied by rank.
DELEGABLE = {"audit.view", "usage.view", "ai.settings"}

OWNER = "owner"

# code: (name, rank, description, permissions)
ROLE_DEFS = {
    "owner": ("Owner", 100, "Created the workspace. Exactly one; cannot be demoted or removed.", ["*"]),
    "admin": (
        "Admin", 80, "Runs the workspace day to day.",
        [
            "documents.view_all", "documents.upload", "documents.manage", "rooms.create", "rooms.post",
            "rooms.view_all", "chat.use", "departments.manage", "users.invite", "users.manage",
            "roles.edit", "audit.view", "usage.view", "ai.settings", "announcements.manage", "templates.manage",
        ],
    ),
    "manager": (
        "Manager", 60, "Leads the departments assigned to them and the people who report to them.",
        ["documents.upload", "rooms.create", "rooms.post", "chat.use", "users.invite_scoped", "users.manage_scoped"],
    ),
    "member": ("Member", 40, "Standard member.", ["documents.upload", "rooms.post", "chat.use"]),
    "viewer": ("Viewer", 20, "Read-only: can ask questions and read, cannot upload or post.", ["chat.use"]),
}


def role_allows(permissions, key):
    perms = permissions or []
    return "*" in perms or key in perms
