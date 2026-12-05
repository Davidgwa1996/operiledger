import hashlib
import io

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.files.uploadhandler import FileUploadHandler, StopUpload
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.accounts.access import can, require
from apps.expenses.models import Claim, Expense
from apps.ledger.models import StockReceipt
from apps.ledger.posting import ZERO, PostingError, day, execute, identifier
from apps.ledger.views import api

from .models import Evidence
from .services import by_id

MAX_INPUT = 2 * 1024 * 1024
BUSINESS_QUOTA = 128 * 1024 * 1024


class EvidenceUploadLimit(FileUploadHandler):
    """Bound uploaded bytes during multipart parsing, before any temporary file can grow."""
    def new_file(self, *args, **kwargs):
        super().new_file(*args, **kwargs)
        self.received = 0

    def receive_data_chunk(self, raw_data, start):
        self.received += len(raw_data)
        if self.received > MAX_INPUT:
            raise StopUpload()
        return raw_data

    def file_complete(self, file_size):
        return None


def clean_image(raw):
    try:
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG")) as image:
            if image.width * image.height > 6_000_000 or getattr(image, "n_frames", 1) != 1:
                raise PostingError("Choose a single image of at most six megapixels.", 413)
            image.verify()
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG")) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((1920, 1920))
            out = io.BytesIO()
            image.save(out, "JPEG", quality=83)
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise PostingError("Choose a valid JPEG or PNG image.") from error
    if out.tell() > MAX_INPUT:
        raise PostingError("Re-encoded image exceeds the file limit.", 413)
    return out.getvalue()


def parent_record(member, investigation_id=None, claim_id=None, expense_id=None, receipt_id=None):
    if sum(bool(pk) for pk in (investigation_id, claim_id, expense_id, receipt_id)) != 1:
        raise PostingError("Select exactly one evidence source.")
    if expense_id or receipt_id:
        model, name, permission, pk = ((Expense, "expense", "expenses", expense_id) if expense_id
                                       else (StockReceipt, "receipt", "inventory", receipt_id))
        if not can(member, permission):
            raise PostingError("Evidence unavailable.", 404)
        parent = model.objects.filter(business=member.business, pk=identifier(pk, name)).first()
        if parent is None:
            raise PostingError("Evidence unavailable.", 404)
        return {name: parent}
    if investigation_id:
        return {"investigation": by_id(member, investigation_id)}
    claims = Claim.objects.filter(business=member.business)
    if not can(member, "approve_expenses"):
        claims = claims.filter(actor=member)
    claim = claims.filter(id=identifier(claim_id, "claim")).first()
    if claim is None:
        raise PostingError("Claim unavailable.", 404)
    if not can(member, "approve_expenses") and claim.business_date != day(member.business):
        link = getattr(claim, "existing_link", None)
        expense = getattr(claim, "expense", None) or (link.expense if link else None)
        employee_liability = expense and (expense.funding == "reimbursement" or (link and link.employee_liability))
        decision = claim.decisions.order_by("-created_at", "-id").first()
        settled = expense and (not employee_liability or
                               (expense.reimbursements.aggregate(total=Sum("amount"))["total"] or ZERO) >= expense.amount)
        if settled or (decision and decision.status == "rejected"):
            raise PostingError("Claim unavailable.", 404)
    return {"claim": claim}


@api(["POST"])
def upload(request):
    member = require(request)
    if request.content_type != "multipart/form-data":
        raise PostingError("Choose a JPEG or PNG image using the evidence form.", 415)
    if set(request.POST) - {"investigation_id", "claim_id", "expense_id", "receipt_id", "csrfmiddlewaretoken"} or set(request.FILES) != {"file"}:
        raise PostingError("Upload one supported evidence image.")
    parent_ids = {"investigation_id": request.POST.get("investigation_id"), "claim_id": request.POST.get("claim_id")}
    # Preserve idempotency digests for uploads made before purchase and expense attachments.
    parent_ids.update({key: request.POST[key] for key in ("expense_id", "receipt_id") if key in request.POST})
    parent_record(member, **parent_ids)
    uploaded = request.FILES["file"]
    if not 0 < uploaded.size <= MAX_INPUT:
        raise PostingError("Upload an image of at most 2 MiB.", 413)
    raw = uploaded.read(MAX_INPUT + 1)
    image = clean_image(raw)
    digest = hashlib.sha256(raw).hexdigest()

    def persist(context, payload):
        ciphertext = Fernet(settings.FIELD_ENCRYPTION_KEY).encrypt(image)
        used = Evidence.objects.filter(business=member.business).aggregate(total=Sum("stored_bytes"))["total"] or 0
        if used + len(ciphertext) > BUSINESS_QUOTA:
            raise PostingError("This business has reached its evidence storage quota.", 409)
        current_parent = parent_record(member, **parent_ids)
        return Evidence.objects.create(**context, **current_parent, stored_bytes=len(ciphertext), ciphertext=ciphertext,
                                       sha256=hashlib.sha256(image).hexdigest()).id

    pk, new = execute(member, request.headers.get("Idempotency-Key"), "evidence", {**parent_ids, "digest": digest}, persist)
    return JsonResponse({"id": str(pk)}, status=201 if new else 200)


@api(["GET"])
def download(request, evidence_id):
    member = require(request)
    row = Evidence.objects.filter(business=member.business, id=evidence_id).defer("ciphertext").first()
    if row is None:
        raise PostingError("Evidence unavailable.", 404)
    parent_record(member, investigation_id=row.investigation_id, claim_id=row.claim_id,
                  expense_id=row.expense_id, receipt_id=row.receipt_id)
    data = Fernet(settings.FIELD_ENCRYPTION_KEY).decrypt(bytes(row.ciphertext))
    response = HttpResponse(data, content_type="image/jpeg")
    response["Content-Disposition"] = f'attachment; filename="evidence-{row.id}.jpg"'
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
