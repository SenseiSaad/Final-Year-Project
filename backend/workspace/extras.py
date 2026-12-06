"""Forms and letters, attendance, and the account workspace (profile and data export)."""

import io
import json
from datetime import date, datetime, timedelta

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone

from . import forms, providers, router, strikes
from .audit import append_audit
from .hierarchy import is_full_access, visible_member_ids
from .models import AIMessage, AIThread, AttendanceRecord, FormTemplate, Membership, Note, WorkspaceDocument


def draft_in_thread(actor, thread, question, template, provider, model):
    """Answer a chat request for a form or letter with a finished draft (no document search)."""
    text, used_model, _language = forms.generate(actor.persona, template, {}, provider, model, details=question, actor=actor)
    if used_model:
        # Record where the wording was done, not "auto"
        shown = router.decide(actor.persona.workspace, "form_draft", question, provider, model)
        provider, model = shown.provider, shown.model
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

    def custom_json(record):
        return {"id": f"custom:{record.pk}", "name": record.name, "group": record.group, "body": record.body}

    def letterhead_json(workspace):
        return {"name": workspace.letterhead_name, "address": workspace.letterhead_address, "footer": workspace.letterhead_footer}

    @api("GET")
    def form_templates(request, actor):
        workspace = actor.persona.workspace
        return {
            "templates": forms.public_templates(workspace), "profile": forms.profile_facts(actor.persona),
            "groups": [g for g in forms.GROUP_ORDER if g != "Company" or workspace.form_templates.exists()],
            "letterhead": letterhead_json(workspace), "can_manage": actor.can("templates.manage"),
        }

    def template_values(payload):
        name = text_field(payload, "name", "Name", max_length=80)
        group = text_field(payload, "group", "Group", max_length=20, required=False, default="Company") or "Company"
        text = text_field(payload, "body", "Wording", max_length=6000)
        if len(text) < 20:
            raise ApiError("Write the full wording of the template.")
        try:
            forms.validate_custom_body(text)
        except ValueError as exc:
            raise ApiError(str(exc)) from None
        return name, group, text

    @api("POST", perm="templates.manage")
    def form_custom(request, actor):
        name, group, text = template_values(body(request))
        workspace = actor.persona.workspace
        if workspace.form_templates.count() >= 50:
            raise ApiError("A workspace can have at most 50 company templates.")
        record = FormTemplate.objects.create(workspace=workspace, name=name, group=group, body=text, created_by=actor.persona)
        append_audit(actor, "form.template_create", "form_template", record.pk, {"name": name})
        return {"template": custom_json(record)}, 201

    @api("PATCH", "DELETE", perm="templates.manage")
    def form_custom_detail(request, actor, template_id):
        record = fetch(FormTemplate, template_id, "Template")
        if request.method == "DELETE":
            append_audit(actor, "form.template_delete", "form_template", record.pk, {"name": record.name})
            record.delete()
            return {"ok": True}
        record.name, record.group, record.body = template_values(body(request))
        record.save()
        append_audit(actor, "form.template_update", "form_template", record.pk, {"name": record.name})
        return {"template": custom_json(record)}

    @api("PATCH", perm="templates.manage")
    def form_letterhead(request, actor):
        payload = body(request)
        workspace = actor.persona.workspace
        workspace.letterhead_name = text_field(payload, "name", "Company name", max_length=120, required=False)
        workspace.letterhead_address = text_field(payload, "address", "Address and contact line", max_length=200, required=False)
        workspace.letterhead_footer = text_field(payload, "footer", "Footer", max_length=200, required=False)
        workspace.save(update_fields=["letterhead_name", "letterhead_address", "letterhead_footer"])
        append_audit(actor, "form.letterhead_update", "workspace", workspace.pk, {})
        return {"letterhead": letterhead_json(workspace)}

    @api("POST")
    def form_generate(request, actor):
        from . import abuse

        abuse.limit(actor, "draft")
        payload = body(request)
        workspace = actor.persona.workspace
        template_id = str(payload.get("template") or "")
        if template_id.startswith("custom:"):
            template = forms.custom_template(fetch(FormTemplate, template_id.split(":", 1)[1], "Template"))
        else:
            template = forms.BY_ID.get(template_id)
        if template is None:
            raise ApiError("Choose a form or letter type.")
        values = payload.get("values") or {}
        if not isinstance(values, dict):
            raise ApiError("Values must be an object.")
        values = {str(k)[:40]: str(v)[:1500] for k, v in values.items()}
        missing = forms.missing_required(template, values)
        if missing:
            raise ApiError("Fill in: " + ", ".join(missing) + ".")
        language = "ur" if payload.get("language") == "ur" else "en"
        try:
            provider, model = router.normalize(payload.get("provider"), payload.get("model"))
        except ValueError as exc:
            raise ApiError(str(exc)) from None
        text, used_model, language_used = forms.generate(actor.persona, template, values, provider, model, actor=actor, language=language)
        append_audit(actor, "form.generate", "form", "", {"template": template["id"], "ai": used_model, "language": language_used})
        return {
            "title": template["name"], "text": text, "ai": used_model, "kind": template["kind"],
            "language": language_used, "language_note": "Roman Urdu was not possible right now, so this is the English version." if language == "ur" and language_used == "en" else "",
            "blanks": forms.blank_count(text),
            "blank_fields": [label for key, label, _req, _hint in template["fields"] if not values.get(key, "").strip()],
            "letterhead": forms.letterhead(workspace, template),
        }

    @api("POST")
    def form_docx(request, actor):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Pt

        payload = body(request)
        text = text_field(payload, "text", "Text", max_length=20000)
        document = Document()
        style = document.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(11)
        head = forms.letterhead(actor.persona.workspace, {"kind": "letter"}) if payload.get("letterhead") else {"name": "", "address": "", "footer": ""}
        if head["name"]:
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run(head["name"])
            run.bold, run.font.size = True, Pt(16)
        if head["address"]:
            paragraph = document.add_paragraph(head["address"])
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if head["name"] or head["address"]:
            document.add_paragraph("_" * 70).alignment = WD_ALIGN_PARAGRAPH.CENTER
        for line in text.split("\n"):
            document.add_paragraph(line)
        if head["footer"]:
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.add_run(head["footer"]).font.size = Pt(9)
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

    @api("GET", org=True)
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
        subject = Membership.objects.get(pk=member_id)
        month_key = first.strftime("%Y-%m")
        return {
            "today": today.isoformat(), "month": month_key, "member_id": member_id,
            "mine_today": record_json(mine_today) if mine_today else None,
            "records": [record_json(r) for r in records], "people": people,
            "summary": {
                "absent_days": [d.isoformat() for d in strikes.absent_days(subject, month_key, today)],
                "strikes": subject.strikes, "strikes_to_freeze": strikes.STRIKES_TO_FREEZE,
                "absences_per_strike": strikes.ABSENCES_PER_STRIKE, "status": subject.status,
            },
            "can_evaluate": actor.can("users.manage"),
        }

    @api("POST", org=True)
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

    @api("POST", perm="users.manage", org=True)
    def attendance_evaluate(request, actor):
        """Run the monthly check: three or more absences add a strike, three strikes freeze the account."""
        payload = body(request) if request.body else {}
        month = payload.get("month") or timezone.localdate().strftime("%Y-%m")
        try:
            strikes.month_bounds(str(month))
        except (ValueError, TypeError):
            raise ApiError("Month must look like 2026-11.") from None
        results = strikes.evaluate_month(actor, str(month))
        return {"month": month, "results": results}

    @api("GET", perm="users.manage", org=True)
    def attendance_qr(request, actor):
        """A QR code for the workplace wall. Opening it signed in checks the person in."""
        import qrcode
        from django.conf import settings

        url = f"{getattr(settings, 'SITE_URL', 'http://127.0.0.1:3100').rstrip('/')}/workspace/attendance?checkin=1"
        buffer = io.BytesIO()
        qrcode.make(url, box_size=8, border=2).save(buffer, format="PNG")
        response = HttpResponse(buffer.getvalue(), content_type="image/png")
        response["Cache-Control"] = "no-store"
        return response

    return {
        "attendance_evaluate": attendance_evaluate, "attendance_qr": attendance_qr,
        "form_templates": form_templates, "form_generate": form_generate, "form_docx": form_docx,
        "form_custom": form_custom, "form_custom_detail": form_custom_detail, "form_letterhead": form_letterhead,
        "attendance": attendance, "attendance_check": attendance_check,
        "account": account, "account_export": account_export,
    }
