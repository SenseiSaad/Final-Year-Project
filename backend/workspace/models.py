"""Persistent models for DocuTrust workspaces.

Every row that holds workspace data carries a ``workspace`` foreign key, and every
query filters by it first. People belong to a workspace through a ``Membership``.
"""

import hashlib
import json
import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, models, transaction
from django.utils import timezone


COMPANY_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0, O, 1, I or L, so a code is easy to read out


def new_company_code():
    import secrets

    while True:
        code = "DT-" + "".join(secrets.choice(COMPANY_CODE_ALPHABET) for _ in range(6))
        if not Workspace.objects.filter(company_code=code).exists():
            return code


class Workspace(models.Model):
    name = models.CharField(max_length=120)
    # A protected workspace cannot be deleted, and its Owner cannot be demoted, through the API.
    is_protected = models.BooleanField(default=False)
    # How the account was opened: one person on their own, or a company with a team
    kind = models.CharField(max_length=12, choices=[("solo", "Solo"), ("organization", "Organization")], default="organization")
    # The company part of everyone's sign-in name (username@<slug>.vercel.app). Solo accounts have none.
    slug = models.SlugField(max_length=30, unique=True, null=True, blank=True)
    website = models.URLField(blank=True)
    expected_size = models.PositiveIntegerField(null=True, blank=True)
    # Per-workspace limit overrides; empty means the platform default (see usage.py)
    plan = models.CharField(max_length=20, default="free", choices=[
        ("free", "Free (PKR 0)"), ("solo_pro", "Solo Pro (PKR 1,499/month)"),
        ("team", "Team (PKR 7,999/month)"), ("business", "Business (PKR 24,999/month)"),
    ])
    limit_documents = models.PositiveIntegerField(null=True, blank=True)
    limit_storage_mb = models.PositiveIntegerField(null=True, blank=True)
    limit_questions_per_day = models.PositiveIntegerField(null=True, blank=True)
    # AI settings chosen by an admin: the default model, and whether cloud models may be used at all
    ai_provider = models.CharField(max_length=20, blank=True)
    ai_model = models.CharField(max_length=120, blank=True)
    allow_cloud = models.BooleanField(default=True)
    # Model routing (see router.py): the trade-off to favour, and the tasks the Owner lets use a cloud model.
    # Tasks that read stored documents can never be listed here.
    # The code other companies use to share a document with this one (see shares.py)
    company_code = models.CharField(max_length=12, unique=True, null=True, blank=True, editable=False)
    # Header and footer printed on letters and downloads
    letterhead_name = models.CharField(max_length=120, blank=True)
    letterhead_address = models.CharField(max_length=200, blank=True)
    letterhead_footer = models.CharField(max_length=200, blank=True)
    ai_priority = models.CharField(max_length=10, default="balanced")
    cloud_tasks = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.company_code:
            self.company_code = new_company_code()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Department(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=100)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )
    description = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["workspace", "name"], name="dept_name_per_workspace")]

    def clean(self):
        super().clean()
        ancestor = self.parent
        while ancestor is not None:
            if self.pk and ancestor.pk == self.pk:
                raise ValidationError({"parent": "A department cannot be its own ancestor."})
            ancestor = ancestor.parent

    def __str__(self):
        return self.name


class WorkspaceRole(models.Model):
    """A role in one workspace: a rank plus a list of permission keys."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="roles")
    code = models.SlugField(max_length=40)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=500, blank=True)
    permissions = models.JSONField(default=list, blank=True)
    # Nobody can grant or change a role at or above their own rank.
    rank = models.PositiveSmallIntegerField(default=40)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-rank", "name", "code"]
        constraints = [models.UniqueConstraint(fields=["workspace", "code"], name="role_code_per_workspace")]

    def has_permission(self, permission):
        from .permissions import role_allows

        return role_allows(self.permissions, permission)

    def __str__(self):
        return self.name


class Membership(models.Model):
    """A person in a workspace: one login account, one role, one department."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        DEACTIVATED = "deactivated", "Deactivated"
        FROZEN = "frozen", "Frozen after three strikes"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="memberships")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membership")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    # One strike per month with three or more absences; three strikes freeze the account until an admin restores it
    strikes = models.PositiveSmallIntegerField(default=0)
    username = models.SlugField(max_length=80)
    display_name = models.CharField(max_length=120)
    role = models.ForeignKey(WorkspaceRole, on_delete=models.PROTECT, related_name="personas")
    department = models.ForeignKey(
        Department, null=True, blank=True, on_delete=models.PROTECT, related_name="personas"
    )
    reports_to = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="direct_reports"
    )
    # Explicit management scope: department membership alone never grants
    # access to other departments' content.
    managed_departments = models.ManyToManyField(
        Department, blank=True, related_name="managers"
    )
    # Profile details used to fill forms and letters
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    designation = models.CharField(max_length=120, blank=True)
    employee_id = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_name", "username"]
        constraints = [models.UniqueConstraint(fields=["workspace", "username"], name="username_per_workspace")]

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    def clean(self):
        super().clean()
        seen = set()
        manager = self.reports_to
        while manager is not None:
            if self.pk and manager.pk == self.pk:
                raise ValidationError({"reports_to": "Reporting lines cannot form a loop."})
            if manager.pk in seen:
                break
            seen.add(manager.pk)
            manager = manager.reports_to

    def __str__(self):
        return f"{self.display_name} ({self.role.name})"


def workspace_document_path(instance, filename):
    # User-controlled filenames never reach storage paths.
    suffix = Path(filename).suffix.lower()
    return f"workspace/documents/{uuid.uuid4().hex}{suffix}"


class WorkspaceDocument(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="documents")

    class AccessMode(models.TextChoices):
        RBAC = "rbac", "Role-based policy"
        SCOPE = "scope", "Admin-defined scope"

    title = models.CharField(max_length=200)
    original_filename = models.CharField(max_length=255)
    file = models.FileField(upload_to=workspace_document_path)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    owner = models.ForeignKey(
        Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents"
    )
    owner_label = models.CharField(max_length=120)
    department = models.ForeignKey(
        Department, null=True, blank=True, on_delete=models.PROTECT, related_name="documents"
    )
    access_mode = models.CharField(max_length=20, choices=AccessMode.choices, default=AccessMode.RBAC)
    role_grants = models.ManyToManyField(WorkspaceRole, blank=True, related_name="document_grants")
    department_grants = models.ManyToManyField(Department, blank=True, related_name="document_grants")
    persona_grants = models.ManyToManyField(Membership, blank=True, related_name="document_grants")
    # What the passages were built with; a different value means the document needs re-indexing
    version_number = models.PositiveSmallIntegerField(default=1)
    index_signature = models.CharField(max_length=120, blank=True)
    indexed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title


class DocumentChunk(models.Model):
    document = models.ForeignKey(WorkspaceDocument, on_delete=models.CASCADE, related_name="chunks")
    index = models.PositiveIntegerField()
    text = models.TextField()
    page_number = models.PositiveIntegerField(null=True, blank=True)
    # float32 vector from the embedding model, when one is configured (see retrieval.py)
    embedding = models.BinaryField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["document_id", "index"]
        constraints = [
            models.UniqueConstraint(fields=["document", "index"], name="workspace_chunk_doc_index_uniq")
        ]


class AIThread(models.Model):
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="threads")
    owner = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="ai_threads")
    title = models.CharField(max_length=200, default="New chat")
    provider = models.CharField(max_length=30, blank=True)
    model = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]


class AIMessage(models.Model):
    class Kind(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    class Status(models.TextChoices):
        ANSWERED = "answered", "Answered"
        REFUSED = "refused", "No permitted source"

    thread = models.ForeignKey(AIThread, on_delete=models.CASCADE, related_name="messages")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    content = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, blank=True)
    citations = models.JSONField(default=list, blank=True)
    # Set when the reply is a drafted form, letter or email (its template name)
    draft_title = models.CharField(max_length=80, blank=True)
    provider = models.CharField(max_length=30, blank=True)
    model = models.CharField(max_length=120, blank=True)
    # How long the answer took from question to finished reply, and the person's verdict: 1 helpful, -1 not helpful
    response_ms = models.PositiveIntegerField(null=True, blank=True)
    first_token_ms = models.PositiveIntegerField(null=True, blank=True)
    rating = models.SmallIntegerField(null=True, blank=True)
    rated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class TeamRoom(models.Model):
    class Scope(models.TextChoices):
        WORKSPACE = "workspace", "Everyone"
        DEPARTMENT = "department", "One department"
        MEMBERS = "members", "Selected members"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="rooms")
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=300, blank=True)
    scope = models.CharField(max_length=12, choices=Scope.choices, default=Scope.WORKSPACE)
    department = models.ForeignKey(
        Department, null=True, blank=True, on_delete=models.PROTECT, related_name="team_rooms"
    )
    members = models.ManyToManyField(Membership, blank=True, related_name="member_rooms")
    is_general = models.BooleanField(default=False)
    # When on, the meeting assistant reads this room and books meetings the people agree on (rules only, no model, nothing leaves the server)
    meeting_assistant = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_rooms"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_general", "name"]
        constraints = [models.UniqueConstraint(fields=["workspace", "name"], name="room_name_per_workspace")]

    def __str__(self):
        return self.name


class TeamMessage(models.Model):
    room = models.ForeignKey(TeamRoom, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="team_messages"
    )
    sender_label = models.CharField(max_length=120)
    content = models.TextField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    edited_by_label = models.CharField(max_length=120, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by_label = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["created_at", "id"]


class RoomRead(models.Model):
    """How far someone has read in a room, so the list can show what is new."""

    room = models.ForeignKey(TeamRoom, on_delete=models.CASCADE, related_name="reads")
    member = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="room_reads")
    last_read_id = models.BigIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["room", "member"], name="one_read_row_per_person")]


class RoomTyping(models.Model):
    """Who is typing in a room right now: one row per person and room, refreshed while they type."""

    room = models.ForeignKey(TeamRoom, on_delete=models.CASCADE, related_name="typing")
    member = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="typing")
    updated_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["room", "member"], name="one_typing_row_per_person")]


GENESIS_HASH = "0" * 64


def audit_digest(event):
    """SHA-256 over a canonical encoding of one entry, linked to its predecessor."""
    payload = {
        "workspace_id": event.workspace_id,
        "sequence": event.sequence,
        "timestamp": event.timestamp.isoformat(),
        "actor_id": event.actor_id,
        "actor_label": event.actor_label,
        "actor_role": event.actor_role,
        "actor_department": event.actor_department,
        "event_type": event.event_type,
        "object_type": event.object_type,
        "object_id": event.object_id,
        "details": event.details,
        "previous_hash": event.previous_hash,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ImmutableAuditQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("Audit events are immutable.")

    def delete(self):
        raise TypeError("Audit events are immutable.")

    def bulk_update(self, *args, **kwargs):
        raise TypeError("Audit events are immutable.")


AUDIT_LOCK_KEY = 20260101  # arbitrary application id for pg_advisory_xact_lock(int, int)


def lock_audit_chain(workspace_id):
    """Serialise writers of one workspace's audit chain. Must run inside a transaction."""
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cursor:
        # The transaction-level lock is released on commit, so it also works through PgBouncer (Neon's pooler)
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [AUDIT_LOCK_KEY, int(workspace_id or 0) % 2147483647])


class AuditEvent(models.Model):
    """Append-only audit record linked by a SHA-256 hash chain.

    The chain detects edits made after the fact. It is not anchored outside the
    database, so someone with full database access could still rewrite it.
    """

    # Each workspace has its own chain; ``None`` is the platform chain (sign-up, system events).
    workspace = models.ForeignKey(Workspace, null=True, blank=True, on_delete=models.CASCADE, related_name="audit_events")
    sequence = models.PositiveBigIntegerField()
    timestamp = models.DateTimeField(default=timezone.now, editable=False)
    actor = models.ForeignKey(
        Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_events"
    )
    actor_label = models.CharField(max_length=120)
    actor_role = models.CharField(max_length=80)
    actor_department = models.CharField(max_length=100, blank=True)
    event_type = models.CharField(max_length=100)
    object_type = models.CharField(max_length=80, blank=True)
    object_id = models.CharField(max_length=100, blank=True)
    details = models.JSONField(default=dict, blank=True)
    previous_hash = models.CharField(max_length=64, default=GENESIS_HASH, editable=False)
    event_hash = models.CharField(max_length=64, editable=False)

    objects = ImmutableAuditQuerySet.as_manager()

    class Meta:
        ordering = ["sequence"]
        indexes = [models.Index(fields=["actor", "sequence"], name="workspace_audit_actor_seq_idx")]
        constraints = [models.UniqueConstraint(fields=["workspace", "sequence"], name="audit_seq_per_workspace")]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise TypeError("Audit events are immutable.")
        # SQLite runs transactions in IMMEDIATE mode (see settings); Postgres takes a per-chain advisory lock.
        # Either way two writers cannot be handed the same sequence number.
        with transaction.atomic():
            lock_audit_chain(self.workspace_id)
            previous = type(self).objects.filter(workspace_id=self.workspace_id).order_by("-sequence").first()
            self.sequence = (previous.sequence + 1) if previous else 1
            self.timestamp = timezone.now()
            self.previous_hash = previous.event_hash if previous else GENESIS_HASH
            self.event_hash = audit_digest(self)
            return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Audit events are immutable.")

    def __str__(self):
        return f"{self.sequence}: {self.event_type} ({self.event_hash[:12]})"


class Note(models.Model):
    """A private scratch note. Only its owner can read it."""

    owner = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="notes")
    title = models.CharField(max_length=160, blank=True)
    body = models.TextField(max_length=20000, blank=True)
    pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-pinned", "-updated_at", "-id"]

    def __str__(self):
        return self.title or "Untitled note"


class Announcement(models.Model):
    """A workspace-wide notice posted by someone allowed to manage announcements."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="announcements")

    class Level(models.TextChoices):
        INFO = "info", "Notice"
        IMPORTANT = "important", "Important"

    title = models.CharField(max_length=160)
    body = models.TextField(max_length=4000, blank=True)
    level = models.CharField(max_length=12, choices=Level.choices, default=Level.INFO)
    pinned = models.BooleanField(default=False)
    author = models.ForeignKey(
        Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="announcements"
    )
    author_label = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pinned", "-created_at", "-id"]

    def __str__(self):
        return self.title


class AttendanceRecord(models.Model):
    """One check-in and optional check-out per member per day."""

    member = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="attendance")
    day = models.DateField()
    check_in = models.DateTimeField()
    check_out = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-day", "-id"]
        constraints = [models.UniqueConstraint(fields=["member", "day"], name="one_attendance_per_day")]


class Invite(models.Model):
    """A single-use invitation with a fixed role. Only the token's hash is stored."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="invites")
    email = models.EmailField()
    role = models.ForeignKey(WorkspaceRole, on_delete=models.PROTECT, related_name="invites")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.SET_NULL, related_name="invites")
    token_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(Membership, null=True, on_delete=models.SET_NULL, related_name="invites_sent")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def state(self):
        if self.used_at:
            return "used"
        if self.revoked_at:
            return "revoked"
        return "expired" if self.expires_at <= timezone.now() else "pending"


class RefreshToken(models.Model):
    """A rotating refresh token. Reusing a rotated token revokes its whole family."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="refresh_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    family = models.CharField(max_length=32, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)


class PasswordResetToken(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reset_tokens")
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)



class Meeting(models.Model):
    """A meeting someone asked for in chat. calendar_status says whether a real calendar event exists."""

    class Calendar(models.TextChoices):
        CREATED = "created", "Added to Google Calendar"
        SIMULATED = "simulated", "Recorded only"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="meetings")
    created_by = models.ForeignKey(Membership, null=True, on_delete=models.SET_NULL, related_name="meetings")
    title = models.CharField(max_length=160)
    starts_at = models.DateTimeField()
    duration_min = models.PositiveSmallIntegerField(default=30)
    participants = models.JSONField(default=list, blank=True)
    reason = models.CharField(max_length=500, blank=True)
    calendar_status = models.CharField(max_length=12, choices=Calendar.choices, default=Calendar.SIMULATED)
    calendar_link = models.URLField(blank=True, max_length=500)
    calendar_event_id = models.CharField(max_length=200, blank=True)
    room = models.ForeignKey("TeamRoom", null=True, blank=True, on_delete=models.SET_NULL, related_name="meetings")
    source = models.CharField(max_length=8, default="chat")
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]


class AttendanceEvaluation(models.Model):
    """One monthly check of one member, so running the evaluation twice never adds a second strike."""

    member = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="attendance_evaluations")
    month = models.CharField(max_length=7)
    absences = models.PositiveSmallIntegerField()
    strike_added = models.BooleanField(default=False)
    froze_account = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["member", "month"], name="one_evaluation_per_member_month")]


class DocumentVersion(models.Model):
    """An earlier file of a document. The current file lives on the document itself."""

    document = models.ForeignKey(WorkspaceDocument, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveSmallIntegerField()
    file = models.FileField(upload_to=workspace_document_path)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64, blank=True)
    created_by_label = models.CharField(max_length=120, blank=True)
    note = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField()

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["document", "number"], name="one_version_number_per_document")]


class DocumentShare(models.Model):
    """One document shared, read-only, with one person who belongs to a different workspace.

    The share points at that person's account, not at an email address, so a later sign-up with the same address
    cannot inherit it. Revoking or expiring it removes access straight away."""

    document = models.ForeignKey(WorkspaceDocument, on_delete=models.CASCADE, related_name="shares")
    recipient = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="received_shares")
    shared_by = models.ForeignKey(Membership, null=True, on_delete=models.SET_NULL, related_name="shares_made")
    shared_by_label = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class StoredFile(models.Model):
    """A file kept in the database (see dbstorage.py). Only used when no disk or bucket is configured for uploads."""

    name = models.CharField(max_length=500, unique=True)
    content = models.BinaryField()
    size = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class FormTemplate(models.Model):
    """A letter or form written once by the company, with {blanks} that members fill in."""

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="form_templates")
    name = models.CharField(max_length=80)
    group = models.CharField(max_length=20, default="Company")
    body = models.TextField(max_length=6000)
    created_by = models.ForeignKey(Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="form_templates")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name
