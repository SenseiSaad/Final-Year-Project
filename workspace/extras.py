"""Forms and letters, attendance, and the account workspace (profile and data export)."""

import io
import json
from datetime import date, datetime, timedelta

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone

from . import forms, providers
from .audit import append_audit
from .hierarchy import is_full_access, visible_member_ids
from .models import AIMessage, AIThread, AttendanceRecord, Membership, Note, WorkspaceDocument


def draft_in_thread(actor, thread, question, template, provider, model):
    """Answer a chat request for a form or letter with a finished draft (no document search)."""
    text, used_model = forms.generate(actor.persona, template, {}, provider, model, details=question)
    with transaction.atomic():
        first = not thread.messages.exists()
        user_message = AIMessage.objects.create(thread=thread, kind=AIMessage.Kind.USER, content=question)
        reply = AIMessage.objects.create(
            thread=thread, kind=AIMessage.Kind.ASSISTANT, content=text, status=AIMessage.Status.ANSWERED,
            draft_title=template["name"], provider=provider if used_model else "", model=model if used_model else "",
        )
        thread.provider, thread.model = provider, model
        if first:
            thread.title = " ".join(question.split())[:80]
        thread.save()
        append_audit(actor, "form.draft", "chat", thread.pk, {"template": template["id"], "ai": used_model})
    return user_message, reply


def register(api, ApiError, body, text_field, fetch):
    """Build the views with the shared helpers from views.py (avoids a circular import)."""

    @api("GET")
    def form_templates(request, actor):
        return {"templates": forms.public_templates(), "profile": forms.profile_facts(actor.persona)}

    @api("POST")
    def form_generate(request, actor):
        payload = body(request)
        template = forms.BY_ID.get(payload.get("template"))
        if template is None:
            raise ApiError("Choose a form or letter type.")
        values = payload.get("values") or {}
        if not isinstance(values, dict):
            raise ApiError("Values must be an object.")
        values = {str(k)[:40]: str(v)[:1500] for k, v in values.items()}
        missing = forms.missing_required(template, values)
        if missing:
            raise ApiError("Fill in: " + ", ".join(missing) + ".")
        try:
            provider, model, _info = providers.resolve_selection(payload.get("provider"), payload.get("model"))
        except ValueError as exc:
            raise ApiError(str(exc)) from None
        text, used_model = forms.generate(actor.persona, template, values, provider, model)
        append_audit(actor, "form.generate", "form", "", {"template": template["id"], "ai": used_model})
        return {"title": template["name"], "text": text, "ai": used_model}

    @api("POST")
    def form_docx(request, actor):
        from docx import Document
        from docx.shared import Pt

        payload = body(request)
        text = text_field(payload, "text", "Text", max_length=20000)
        document = Document()
        style = document.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(11)
        for line in text.split("\n"):
            document.add_paragraph(line)
        buffer = io.BytesIO()
        document.save(buffer)
        response = HttpResponse(buffer.getvalue(), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        response["Content-Disposition"] = 'attachment; filename="draft.docx"'
        return response

    # ---------------------------------------------------------------- attendance

    def record_json(record):
        return {
            "id": record.pk, "member_id": record.member_id, "day": record.day.isoformat(),
            "check_in": record.check_in.isoformat(), "check_out": record.check_out.isoformat() if record.check_out else None,
            "note": record.note,
        }

    @api("GET")
    def attendance(request, actor):
        today = timezone.localdate()
        try:
            year, month = map(int, (request.GET.get("month") or today.strftime("%Y-%m")).split("-"))
            first = date(year, month, 1)
        except (ValueError, TypeError):
            raise ApiError("Month must look like 2026-12.") from None
        last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        allowed = visible_member_ids(actor)
        target = request.GET.get("member")
        member_id = actor.persona.pk
        if target:
            if not target.isdigit() or int(target) not in allowed:
                raise ApiError("You can only see attendance for yourself and the people below you.", 403)
            member_id = int(target)
        records = AttendanceRecord.objects.filter(member_id=member_id, day__range=(first, last))
        mine_today = AttendanceRecord.objects.filter(member=actor.persona, day=today).first()
        people = []
        if allowed - {actor.persona.pk}:
            present = {r.member_id: r for r in AttendanceRecord.objects.filter(day=today, member_id__in=allowed)}
            for m in Membership.objects.filter(pk__in=allowed, status="active", workspace_id=actor.workspace_id).select_related("role").order_by("display_name"):
                rec = present.get(m.pk)
                people.append({
                    "id": m.pk, "display_name": m.display_name, "role": m.role.name,
                    "today": None if rec is None else record_json(rec),
                })
        return {
            "today": today.isoformat(), "month": first.strftime("%Y-%m"), "member_id": member_id,
            "mine_today": record_json(mine_today) if mine_today else None,
            "records": [record_json(r) for r in records], "people": people,
        }

    @api("POST")
    def attendance_check(request, actor, action):
        if action not in ("in", "out"):
            raise ApiError("Unknown attendance action.", 404)
        now = timezone.now()
        today = timezone.localdate()
        record = AttendanceRecord.objects.filter(member=actor.persona, day=today).first()
        if action == "in":
            if record:
                raise ApiError("You have already checked in today.", 409)
            note = ""
            if request.body and request.content_type == "application/json":
                note = str(body(request).get("note", ""))[:200]
            record = AttendanceRecord.objects.create(member=actor.persona, day=today, check_in=now, note=note)
            append_audit(actor, "attendance.check_in", "attendance", record.pk)
        else:
            if not record:
                raise ApiError("Check in first.", 409)
            if record.check_out:
                raise ApiError("You have already checked out today.", 409)
            record.check_out = now
            record.save(update_fields=["check_out"])
            append_audit(actor, "attendance.check_out", "attendance", record.pk)
        return {"record": record_json(record)}

    # ------------------------------------------------------------------- account

    def account_json(persona):
        return {
            "username": persona.username, "display_name": persona.display_name, "role": persona.role.name,
            "department": persona.department.name if persona.department else "",
            "email": persona.email, "phone": persona.phone, "designation": persona.designation,
            "employee_id": persona.employee_id, "address": persona.address,
            "reports_to": persona.reports_to.display_name if persona.reports_to else "",
            "joined": persona.created_at.date().isoformat(),
        }

    @api("GET", "PATCH")
    def account(request, actor):
        persona = actor.persona
        if request.method == "PATCH":
            payload = body(request)
            limits = {"display_name": 120, "phone": 40, "designation": 120, "employee_id": 40, "address": 300}
            changed = []
            for key, limit in limits.items():
                if key in payload:
                    value = text_field(payload, key, key.replace("_", " ").capitalize(), max_length=limit, required=key == "display_name")
                    setattr(persona, key, value)
                    changed.append(key)
            if "email" in payload:
                email = str(payload["email"]).strip()
                if email and ("@" not in email or len(email) > 254):
                    raise ApiError("Enter a valid email address.")
                persona.email = email
                changed.append("email")
            persona.save()
            append_audit(actor, "account.update", "member", persona.pk, {"fields": changed})
        return {"account": account_json(persona)}

    @api("GET")
    def account_export(request, actor):
        persona = actor.persona
        data = {
            "exported_at": timezone.now().isoformat(),
            "profile": account_json(persona),
            "notes": [{"title": n.title, "body": n.body, "pinned": n.pinned, "updated_at": n.updated_at.isoformat()} for n in Note.objects.filter(owner=persona)],
            "chats": [
                {
                    "title": t.title, "created_at": t.created_at.isoformat(),
                    "messages": [{"role": m.kind, "content": m.content, "citations": [c.get("title") for c in m.citations], "at": m.created_at.isoformat()} for m in t.messages.all()],
                }
                for t in AIThread.objects.filter(owner=persona)
            ],
            "documents": [
                {"title": d.title, "uploaded_at": d.created_at.isoformat(), "size_bytes": d.size_bytes}
                for d in WorkspaceDocument.objects.filter(owner=persona)
            ],
            "attendance": [record_json(r) for r in AttendanceRecord.objects.filter(member=persona)],
        }
        append_audit(actor, "account.export", "member", persona.pk)
        response = HttpResponse(json.dumps(data, indent=2, ensure_ascii=False), content_type="application/json")
        response["Content-Disposition"] = f'attachment; filename="docutrust-{persona.username}-export.json"'
        return response

    return {
        "form_templates": form_templates, "form_generate": form_generate, "form_docx": form_docx,
        "attendance": attendance, "attendance_check": attendance_check,
        "account": account, "account_export": account_export,
    }
