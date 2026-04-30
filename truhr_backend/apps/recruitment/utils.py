"""
Recruitment PDF utilities using WeasyPrint.
"""
import logging
from datetime import date

from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def generate_offer_letter_pdf(offer_letter) -> bytes:
    """
    Render an OfferLetter instance to a PDF byte string using WeasyPrint.

    Args:
        offer_letter: An OfferLetter model instance with all related fields populated.

    Returns:
        bytes: The rendered PDF content.
    """
    try:
        from weasyprint import HTML  # type: ignore[import]
    except ImportError:
        logger.error("WeasyPrint is not installed. Run: pip install weasyprint")
        raise

    org = offer_letter.organization
    candidate_name = offer_letter.application.candidate_name
    candidate_first_name = candidate_name.split()[0] if candidate_name else candidate_name

    context = {
        "org_name": org.name,
        "org_logo_url": org.logo_url or "",
        "org_primary_color": org.primary_color or "#4F46E5",
        "primary_color": org.primary_color or "#4F46E5",
        "org_address": getattr(org, "address_line1", "") or "",
        "issue_date": date.today().strftime("%d %B %Y"),
        "candidate_name": candidate_name,
        "candidate_first_name": candidate_first_name,
        "job_title": offer_letter.job_title,
        "position_title": offer_letter.position_title or "",
        "start_date": (
            offer_letter.start_date.strftime("%d %B %Y")
            if offer_letter.start_date
            else ""
        ),
        "expiry_date": (
            offer_letter.expiry_date.strftime("%d %B %Y")
            if offer_letter.expiry_date
            else ""
        ),
        "salary": f"{float(offer_letter.salary):,.2f}",
        "currency": offer_letter.currency,
        "benefits": offer_letter.benefits or "",
        "custom_terms": offer_letter.custom_terms or "",
        "approved_by_name": offer_letter.approved_by_name or "",
    }

    html_string = render_to_string(
        "recruitment/offer_letter_pdf.html", context
    )
    pdf_bytes = HTML(string=html_string).write_pdf()
    return pdf_bytes
