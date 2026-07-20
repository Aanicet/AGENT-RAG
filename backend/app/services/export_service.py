from datetime import datetime
from io import BytesIO

from docx import Document as DocxDocument
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.models.chat import Conversation, MessageRole


def _role_label(role: MessageRole) -> str:
    return "Utilisateur" if role == MessageRole.USER else "Assistant"


def build_markdown(conversation: Conversation) -> str:
    lines = [f"# {conversation.title}", "", f"*Modèle : {conversation.model}*", ""]
    for message in conversation.messages:
        lines.append(f"## {_role_label(message.role)} — {message.created_at:%Y-%m-%d %H:%M}")
        lines.append("")
        lines.append(message.content)
        lines.append("")
        if message.sources:
            lines.append("**Sources :**")
            for source in message.sources:
                page = f", page {source['page']}" if source.get("page") else ""
                lines.append(f"- {source['filename']}{page} (pertinence : {source['relevance_score']:.2f})")
            lines.append("")
    return "\n".join(lines)


def build_docx(conversation: Conversation) -> BytesIO:
    doc = DocxDocument()
    doc.add_heading(conversation.title, level=1)
    meta = doc.add_paragraph()
    meta.add_run(f"Modèle : {conversation.model}").italic = True

    for message in conversation.messages:
        heading = doc.add_heading(f"{_role_label(message.role)} — {message.created_at:%Y-%m-%d %H:%M}", level=2)
        for run in heading.runs:
            run.font.size = Pt(13)
        doc.add_paragraph(message.content)
        if message.sources:
            sources_para = doc.add_paragraph()
            sources_para.add_run("Sources :").bold = True
            for source in message.sources:
                page = f", page {source['page']}" if source.get("page") else ""
                doc.add_paragraph(
                    f"{source['filename']}{page} (pertinence : {source['relevance_score']:.2f})", style="List Bullet"
                )

    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def build_pdf(conversation: Conversation) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm)
    styles = getSampleStyleSheet()
    role_style = ParagraphStyle("RoleHeading", parent=styles["Heading2"], spaceBefore=12)
    source_style = ParagraphStyle("Source", parent=styles["Normal"], leftIndent=14, textColor="#555555")

    story = [Paragraph(conversation.title, styles["Title"]), Paragraph(f"Modèle : {conversation.model}", styles["Italic"]), Spacer(1, 12)]

    for message in conversation.messages:
        story.append(Paragraph(f"{_role_label(message.role)} — {message.created_at:%Y-%m-%d %H:%M}", role_style))
        content = message.content.replace("\n", "<br/>")
        story.append(Paragraph(content, styles["Normal"]))
        if message.sources:
            story.append(Spacer(1, 4))
            story.append(Paragraph("Sources :", styles["Normal"]))
            for source in message.sources:
                page = f", page {source['page']}" if source.get("page") else ""
                story.append(
                    Paragraph(
                        f"{source['filename']}{page} (pertinence : {source['relevance_score']:.2f})", source_style
                    )
                )
        story.append(Spacer(1, 8))

    doc.build(story)
    buffer.seek(0)
    return buffer


def export_filename(conversation: Conversation, extension: str) -> str:
    safe_title = "".join(c for c in conversation.title if c.isalnum() or c in (" ", "-", "_")).strip()[:60] or "conversation"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{safe_title}_{timestamp}.{extension}"
