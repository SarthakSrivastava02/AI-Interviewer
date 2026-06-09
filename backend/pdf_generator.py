import json
from io import BytesIO
from typing import List, Dict, Any
from datetime import datetime

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from .models import InterviewSession, PerformanceReport

def build_pdf_report(report: PerformanceReport, session: InterviewSession, qa_list: List[Dict[str, Any]]) -> bytes:
    """
    Builds a beautifully styled PDF report of the candidate's performance
    using ReportLab flowables, tables, and styles.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Custom color palette (matching the glassmorphism frontend dark theme but print-friendly)
    PRIMARY_COLOR = colors.HexColor("#0d101a")  # Deep Navy
    SECONDARY_COLOR = colors.HexColor("#1e2333")  # Mid Navy
    TEXT_COLOR = colors.HexColor("#2a2f3d")  # Dark Charcoal
    ACCENT_CYAN = colors.HexColor("#0072b2")  # Cyber Blue
    ACCENT_PURPLE = colors.HexColor("#6b21a8")  # Purple
    ACCENT_GOLD = colors.HexColor("#b45309")  # Amber/Gold
    LIGHT_GRAY = colors.HexColor("#f3f4f6")
    BORDER_COLOR = colors.HexColor("#e5e7eb")
    
    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        textColor=PRIMARY_COLOR,
        leading=28,
        spaceAfter=6
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=12,
        textColor=colors.HexColor("#6b7280"),
        leading=16,
        spaceAfter=15
    )
    
    h1_style = ParagraphStyle(
        'Header1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=16,
        textColor=PRIMARY_COLOR,
        leading=20,
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Header2',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        textColor=SECONDARY_COLOR,
        leading=16,
        spaceBefore=10,
        spaceAfter=6,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        textColor=TEXT_COLOR,
        leading=14,
        spaceAfter=6
    )

    body_bold = ParagraphStyle(
        'BodyBold',
        parent=body_style,
        fontName='Helvetica-Bold'
    )
    
    bullet_style = ParagraphStyle(
        'Bullet',
        parent=body_style,
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=4
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        textColor=colors.white,
        leading=12
    )

    table_body_style = ParagraphStyle(
        'TableBody',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=TEXT_COLOR,
        leading=12
    )

    badge_style = ParagraphStyle(
        'Badge',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=11,
        textColor=colors.white,
        alignment=TA_CENTER,
        leading=14
    )

    story = []
    
    # --- HEADER SECTION ---
    story.append(Paragraph("Mock Interview Performance Report", title_style))
    created_date = session.created_at.strftime("%B %d, %Y at %I:%M %p")
    story.append(Paragraph(f"Candidate Evaluation Roadmap  |  Date: {created_date}", subtitle_style))
    story.append(Spacer(1, 10))
    
    # --- METADATA TABLE ---
    meta_data = [
        [Paragraph("Target Role", body_bold), Paragraph(session.job_role, body_style),
         Paragraph("Experience Level", body_bold), Paragraph(session.experience_level, body_style)],
        [Paragraph("Interview Type", body_bold), Paragraph(session.session_type, body_style),
         Paragraph("Overall Grade", body_bold), Paragraph(f"<b>{report.grade}</b>", body_style)]
    ]
    meta_table = Table(meta_data, colWidths=[100, 160, 110, 160])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), LIGHT_GRAY),
        ('BOX', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('PADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 15))
    
    # --- OVERALL SCORES CARD TABLE ---
    score_headers = [
        Paragraph("Overall Score", table_header_style),
        Paragraph("Readiness Score", table_header_style),
        Paragraph("Recommendation", table_header_style)
    ]
    
    score_cells = [
        Paragraph(f"<font size=24 color='#0072b2'><b>{int(report.overall_score)}</b></font><font size=12 color='#6b7280'>/100</font>", ParagraphStyle('C1', parent=styles['Normal'], alignment=TA_CENTER, leading=26)),
        Paragraph(f"<font size=24 color='#6b21a8'><b>{int(report.readiness_score)}</b></font><font size=12 color='#6b7280'>/100</font>", ParagraphStyle('C2', parent=styles['Normal'], alignment=TA_CENTER, leading=26)),
        Paragraph(f"<font size=14 color='#b45309'><b>{report.final_recommendation}</b></font>", ParagraphStyle('C3', parent=styles['Normal'], alignment=TA_CENTER, leading=18))
    ]
    
    scores_data = [score_headers, score_cells]
    scores_table = Table(scores_data, colWidths=[175, 175, 182])
    scores_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), SECONDARY_COLOR),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('PADDING', (0,0), (-1,-1), 12),
        ('BOTTOMPADDING', (0,1), (-1,1), 16),
        ('TOPPADDING', (0,1), (-1,1), 16),
    ]))
    story.append(scores_table)
    story.append(Spacer(1, 20))
    
    # --- DETAILED METRICS BREAKDOWN ---
    story.append(Paragraph("Performance Dimension Breakdown", h1_style))
    
    metrics_data = [
        [Paragraph("Category", table_header_style), Paragraph("Evaluated Dimension", table_header_style), Paragraph("Score", table_header_style)],
        
        # Technical Evaluation
        [Paragraph("<b>Technical</b>", table_body_style), Paragraph("Technical Knowledge Concept Depth", table_body_style), Paragraph(f"<b>{int(report.tech_knowledge_score)}/100</b>", table_body_style)],
        [Paragraph("", table_body_style), Paragraph("Problem-Solving & Structural Logic", table_body_style), Paragraph(f"<b>{int(report.problem_solving_score)}/100</b>", table_body_style)],
        [Paragraph("", table_body_style), Paragraph("Domain-Specific Competence", table_body_style), Paragraph(f"<b>{int(report.domain_knowledge_score)}/100</b>", table_body_style)],
        
        # Communication Analysis
        [Paragraph("<b>Communication</b>", table_body_style), Paragraph("Speaking Clarity & Enunciation", table_body_style), Paragraph(f"<b>{int(report.speaking_clarity_score)}/100</b>", table_body_style)],
        [Paragraph("", table_body_style), Paragraph("Fluency & Speech Flow", table_body_style), Paragraph(f"<b>{int(report.fluency_score)}/100</b>", table_body_style)],
        
        # Face & Behavioral Analysis
        [Paragraph("<b>Behavioral</b>", table_body_style), Paragraph("Apparent Confidence", table_body_style), Paragraph(f"<b>{int(report.confidence_score)}/100</b>", table_body_style)],
        [Paragraph("", table_body_style), Paragraph("Eye Contact Maintenance", table_body_style), Paragraph(f"<b>{int(report.eye_contact_score)}/100</b>", table_body_style)],
        [Paragraph("", table_body_style), Paragraph("Attention Level Consistency", table_body_style), Paragraph(f"<b>{int(report.attention_score)}/100</b>", table_body_style)],
        [Paragraph("", table_body_style), Paragraph("Active Stance Engagement", table_body_style), Paragraph(f"<b>{int(report.engagement_score)}/100</b>", table_body_style)],
        [Paragraph("", table_body_style), Paragraph("Professionalism & Posture Cues", table_body_style), Paragraph(f"<b>{int(report.professionalism_score)}/100</b>", table_body_style)]
    ]
    
    metrics_table = Table(metrics_data, colWidths=[120, 310, 102])
    metrics_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), PRIMARY_COLOR),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('TOPPADDING', (0,0), (-1,0), 6),
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('SPAN', (0,1), (0,3)), # Span Technical
        ('SPAN', (0,4), (0,5)), # Span Communication
        ('SPAN', (0,6), (0,10)), # Span Behavioral
        ('PADDING', (0,1), (-1,-1), 6),
        ('BACKGROUND', (0,1), (0,3), colors.HexColor("#eff6ff")), # light blue tint
        ('BACKGROUND', (0,4), (0,5), colors.HexColor("#f0fdf4")), # light green tint
        ('BACKGROUND', (0,6), (0,10), colors.HexColor("#faf5ff")), # light purple tint
    ]))
    story.append(metrics_table)
    story.append(Spacer(1, 20))
    
    # --- STATISTICS CARD GRID ---
    story.append(Paragraph("Voice & Video Analytics Summary", h2_style))
    
    # Parse violations log if any
    violations_log = []
    if report.violations_log:
        try:
            violations_log = json.loads(report.violations_log)
        except Exception:
            pass
            
    stats_data = [
        [Paragraph("<b>Voice Analytics</b>", body_bold), Paragraph("", body_style),
         Paragraph("<b>Visual Analytics</b>", body_bold), Paragraph("", body_style)],
        [Paragraph("Avg Speaking Speed", body_style), Paragraph(f"{report.average_speaking_speed} WPM", body_style),
         Paragraph("Avg Eye Contact %", body_style), Paragraph(f"{int(report.average_eye_contact)}%", body_style)],
        [Paragraph("Total Filler Words", body_style), Paragraph(f"{report.filler_word_count} occurrences", body_style),
         Paragraph("Attention Consistency", body_style), Paragraph(f"{int(report.attention_consistency)}%", body_style)],
        [Paragraph("Total Interview Time", body_style), Paragraph(f"{int(report.total_duration_seconds)}s", body_style),
         Paragraph("Postural Violations", body_style), Paragraph(f"{report.multiple_face_violations} times", body_style)],
        [Paragraph("Average Response Time", body_style), Paragraph(f"{report.average_response_time}s", body_style),
         Paragraph("Violations Timestamp Log", body_style), Paragraph(f"{', '.join(violations_log) if violations_log else 'No violations logged'}", body_style)]
    ]
    stats_table = Table(stats_data, colWidths=[130, 130, 130, 142])
    stats_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('PADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,0), (1,0), LIGHT_GRAY),
        ('BACKGROUND', (2,0), (3,0), LIGHT_GRAY),
        ('SPAN', (0,0), (1,0)),
        ('SPAN', (2,0), (3,0)),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(stats_table)
    story.append(Spacer(1, 15))

    # --- SECURITY INTEGRITY SECTION ---
    story.append(Paragraph("Security & Integrity Evaluation", h2_style))
    
    face_violations = getattr(report, "multiple_face_violations", 0) or 0
    voice_violations = getattr(report, "multiple_voice_violations", 0) or 0
    device_violations = getattr(report, "device_violations", 0) or 0
    
    face_compliance = max(0.0, 100.0 - face_violations * 15.0)
    voice_compliance = max(0.0, 100.0 - voice_violations * 15.0)
    device_compliance = max(0.0, 100.0 - device_violations * 15.0)
    
    integrity_assessment = getattr(report, "integrity_assessment", "PASS") or "PASS"
    integrity_score = getattr(report, "integrity_score", 100.0) or 100.0
    
    # Format violations details log if any
    sec_violations_log = []
    if getattr(report, "violations_details_log", None):
        try:
            log_entries = json.loads(report.violations_details_log)
            for entry in log_entries:
                sec_violations_log.append(f"{entry.get('type', 'Violation')} at {entry.get('time', '--')} ({entry.get('details', '')})")
        except Exception:
            pass
            
    sec_violations_str = ", ".join(sec_violations_log) if sec_violations_log else "No security incidents recorded."
    
    security_data = [
        [Paragraph("<b>Integrity Assessment</b>", body_bold), Paragraph(f"<b>{integrity_assessment}</b>", body_style),
         Paragraph("<b>Security Score</b>", body_bold), Paragraph(f"<b>{int(integrity_score)}/100</b>", body_style)],
        [Paragraph("Face Compliance", body_style), Paragraph(f"{int(face_compliance)}%", body_style),
         Paragraph("Face Violations", body_style), Paragraph(f"{face_violations} occurrences", body_style)],
        [Paragraph("Voice Compliance", body_style), Paragraph(f"{int(voice_compliance)}%", body_style),
         Paragraph("Voice Violations", body_style), Paragraph(f"{voice_violations} occurrences", body_style)],
        [Paragraph("Device Compliance", body_style), Paragraph(f"{int(device_compliance)}%", body_style),
         Paragraph("Device Violations", body_style), Paragraph(f"{device_violations} occurrences", body_style)],
        [Paragraph("Detailed Violation Log", body_style), Paragraph(sec_violations_str, body_style),
         Paragraph("", body_style), Paragraph("", body_style)]
    ]
    
    security_table = Table(security_data, colWidths=[130, 130, 130, 142])
    security_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('PADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,0), (1,0), LIGHT_GRAY),
        ('BACKGROUND', (2,0), (3,0), LIGHT_GRAY),
        ('SPAN', (0,0), (1,0)),
        ('SPAN', (2,0), (3,0)),
        ('SPAN', (1,4), (3,4)),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    
    if integrity_assessment == "PASS":
        security_table.setStyle(TableStyle([('TEXTCOLOR', (1,0), (1,0), colors.HexColor("#16a34a"))]))
    else:
        security_table.setStyle(TableStyle([('TEXTCOLOR', (1,0), (1,0), colors.HexColor("#dc2626"))]))
        
    story.append(security_table)
    story.append(Spacer(1, 15))
    
    # Page Break for qualitative insights
    story.append(PageBreak())
    
    # --- QUALITATIVE ASSESSMENTS: STRENGTHS & WEAKNESSES ---
    story.append(Paragraph("Qualitative Interview Assessment", h1_style))
    
    # We construct a table with two columns: Strengths vs Areas for Improvement
    strengths_html = (
        f"<b>Technical:</b> {report.technical_strengths}<br/><br/>"
        f"<b>Communication:</b> {report.communication_strengths}<br/><br/>"
        f"<b>Behavioral:</b> {report.behavioral_strengths}"
    )
    weaknesses_html = (
        f"<b>Technical Gaps:</b> {report.weak_technical_areas}<br/><br/>"
        f"<b>Speech Cues/Fillers:</b> {report.communication_issues}<br/><br/>"
        f"<b>Confidence Indicators:</b> {report.confidence_issues}<br/><br/>"
        f"<b>Visual Framing Issues:</b> {report.behavioral_issues}"
    )
    
    qual_headers = [Paragraph("Key Strengths & Assets", table_header_style), Paragraph("Key Areas for Improvement", table_header_style)]
    qual_cells = [Paragraph(strengths_html, body_style), Paragraph(weaknesses_html, body_style)]
    
    qual_table = Table([qual_headers, qual_cells], colWidths=[266, 266])
    qual_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,0), colors.HexColor("#16a34a")), # Green Header
        ('BACKGROUND', (1,0), (1,0), colors.HexColor("#dc2626")), # Red Header
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('PADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(qual_table)
    story.append(Spacer(1, 20))
    
    # --- PERSONALIZED RECOMMENDATIONS ---
    story.append(Paragraph("Personalized Preparation Roadmap", h1_style))
    
    roadmap_html = (
        f"<b>Target Learning Roadmap:</b><br/>{report.learning_roadmap.replace(chr(10), '<br/>')}<br/><br/>"
        f"<b>Practice Drills Suggestions:</b><br/>{report.practice_suggestions.replace(chr(10), '<br/>')}<br/><br/>"
        f"<b>Interview Day Execution Tips:</b><br/>{report.improvement_tips.replace(chr(10), '<br/>')}<br/><br/>"
        f"<b>Recommended Study Resources:</b><br/>{report.recommended_resources.replace(chr(10), '<br/>')}"
    )
    
    roadmap_table = Table([[Paragraph(roadmap_html, body_style)]], colWidths=[532])
    roadmap_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#fef3c7")), # Amber tint
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#f59e0b")),
        ('PADDING', (0,0), (-1,-1), 12),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    story.append(roadmap_table)
    story.append(Spacer(1, 20))
    
    # Page Break for Question Logs
    story.append(PageBreak())
    
    # --- QUESTION BY QUESTION LOGS ---
    story.append(Paragraph("Question-by-Question Transcript Log", h1_style))
    
    for idx, item in enumerate(qa_list):
        q_idx = item.get("question_index", idx + 1)
        q_title = f"Question {q_idx} - Category: {item.get('category', 'Technical')}"
        
        q_text = item.get("question_text", "")
        ans_text = item.get("transcript", "")
        feedback_text = item.get("feedback", "")
        corrections_text = item.get("grammar_corrections", "")
        
        score_val = item.get("score", 0)
        label_val = item.get("expression_label", "Neutral")
        
        log_content = (
            f"<b>Question Prompt:</b><br/>{q_text}<br/><br/>"
            f"<b>Candidate Transcript:</b><br/><i>\"{ans_text}\"</i><br/><br/>"
            f"<b>Speech Metrics:</b> Duration {item.get('duration_seconds', 0)}s | speed {item.get('speaking_speed_wpm', 0)} WPM | score {score_val}%<br/>"
            f"<b>Face Expression:</b> {label_val} - {item.get('expression_detail', '')}<br/><br/>"
            f"<b>Evaluation Assessment:</b><br/>{feedback_text.replace(chr(10), '<br/>')}"
        )
        if corrections_text:
            log_content += f"<br/><br/><b>Fluency Corrections:</b><br/>{corrections_text}"
            
        q_headers = [Paragraph(q_title, table_header_style), Paragraph(f"Dimension Score: {score_val}%", table_header_style)]
        q_cells = [Paragraph(log_content, body_style), ""]
        
        q_log_table = Table([q_headers, q_cells], colWidths=[382, 150])
        q_log_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), SECONDARY_COLOR),
            ('SPAN', (0,1), (1,1)),
            ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
            ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
            ('PADDING', (0,0), (-1,-1), 8),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ]))
        
        story.append(KeepTogether([
            q_log_table,
            Spacer(1, 15)
        ]))

    # Build the document
    doc.build(story)
    
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
