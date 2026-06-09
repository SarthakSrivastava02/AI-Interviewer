import os
from typing import Optional, List
from fastapi import FastAPI, Depends, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from .database import create_db_and_tables, get_session, engine
from .models import InterviewSession, InterviewQuestion, UserResponse, PrepStudyPlan, PerformanceReport
from .report_service import generate_performance_report
from .pdf_generator import build_pdf_report
from fastapi import Response
from .resume_parser import parse_resume
from .interviewer import generate_question
from .analyzer import (
    analyze_response_offline,
    analyze_response_gemini,
    generate_session_summary
)
from .prep import generate_study_plan, analyze_skill_gap
import json

app = FastAPI(title="AI Interview Assistant API")

# Configure CORS so local frontend can talk to backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Number of questions in a standard session
QUESTIONS_PER_SESSION = 5

def get_target_category(index: int) -> str:
    """Returns the question category based on index."""
    if index <= 3:
        return "Technical"
    elif index == 4:
        return "Behavioral"
    else:
        return "HR"

@app.on_event("startup")
def on_startup():
    create_db_and_tables()
    # Apply database migrations for UserResponse (webcam expression columns)
    from sqlalchemy import text
    with Session(engine) as session:
        try:
            session.execute(text("ALTER TABLE userresponse ADD COLUMN expression_label VARCHAR"))
            session.execute(text("ALTER TABLE userresponse ADD COLUMN expression_detail VARCHAR"))
            session.commit()
            print("Successfully migrated userresponse schema with facial expression columns.")
        except Exception:
            # Columns likely already exist
            pass

@app.post("/api/start-session")
async def start_session(
    job_role: str = Form(...),
    experience_level: str = Form(...),
    session_type: str = Form(...),
    api_key: Optional[str] = Form(None),
    resume: Optional[UploadFile] = File(None),
    db: Session = Depends(get_session)
):
    # 1. Parse resume if uploaded
    resume_text = None
    resume_name = None
    if resume:
        resume_name = resume.filename
        try:
            file_bytes = await resume.read()
            resume_text = parse_resume(resume.filename, file_bytes)
        except Exception as e:
            print(f"Error parsing uploaded resume: {e}")
            # Keep moving, just without resume text

    # 2. Create the interview session
    session_record = InterviewSession(
        job_role=job_role,
        experience_level=experience_level,
        session_type=session_type,
        resume_name=resume_name,
        resume_text=resume_text
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)

    # 3. Generate the first question (Q1)
    category = get_target_category(1)
    q_data = await generate_question(
        job_role=job_role,
        experience_level=experience_level,
        category=category,
        question_index=1,
        previous_questions=[],
        resume_text=resume_text,
        api_key=api_key
    )

    q_record = InterviewQuestion(
        session_id=session_record.id,
        question_index=1,
        question_text=q_data["question_text"],
        category=q_data["category"],
        expected_answer=q_data.get("expected_answer")
    )
    db.add(q_record)
    db.commit()
    db.refresh(q_record)

    return {
        "session_id": session_record.id,
        "first_question": {
            "id": q_record.id,
            "question_index": q_record.question_index,
            "question_text": q_record.question_text,
            "category": q_record.category
        }
    }

@app.post("/api/submit-answer")
async def submit_answer(
    session_id: int = Form(...),
    question_id: int = Form(...),
    transcript: str = Form(...),
    duration_seconds: float = Form(...),
    api_key: Optional[str] = Form(None),
    face_frame: Optional[UploadFile] = File(None),
    db: Session = Depends(get_session)
):
    # 1. Fetch current session and question
    session_record = db.get(InterviewSession, session_id)
    question_record = db.get(InterviewQuestion, question_id)

    if not session_record or not question_record:
        raise HTTPException(status_code=404, detail="Session or Question not found")

    # Read camera frame if available
    image_bytes = None
    if face_frame:
        try:
            image_bytes = await face_frame.read()
        except Exception as e:
            print(f"Error reading uploaded face frame: {e}")

    # 2. Analyze the user response
    if api_key:
        try:
            analysis = await analyze_response_gemini(
                api_key=api_key,
                question_text=question_record.question_text,
                transcript=transcript,
                duration_seconds=duration_seconds,
                job_role=session_record.job_role,
                face_image_bytes=image_bytes
            )
        except Exception as e:
            print(f"Gemini evaluation error: {e}. Falling back to offline grading.")
            analysis = analyze_response_offline(
                question_text=question_record.question_text,
                transcript=transcript,
                duration_seconds=duration_seconds,
                job_role=session_record.job_role
            )
    else:
        analysis = analyze_response_offline(
            question_text=question_record.question_text,
            transcript=transcript,
            duration_seconds=duration_seconds,
            job_role=session_record.job_role
        )

    # 3. Save response record
    response_record = UserResponse(
        session_id=session_id,
        question_id=question_id,
        transcript=transcript,
        duration_seconds=duration_seconds,
        speaking_speed_wpm=round((len(transcript.split()) / (duration_seconds / 60)) if duration_seconds > 0 else 0, 1),
        score=analysis["score"],
        technical_score=analysis["technical_score"],
        communication_score=analysis["communication_score"],
        grammar_score=analysis["grammar_score"],
        completeness_score=analysis["completeness_score"],
        expression_label=analysis.get("expression_label"),
        expression_detail=analysis.get("expression_detail"),
        feedback=analysis["feedback"],
        grammar_corrections=analysis.get("grammar_corrections")
    )
    db.add(response_record)
    db.commit()

    # 4. Generate next question if appropriate
    next_index = question_record.question_index + 1
    next_question = None

    if next_index <= QUESTIONS_PER_SESSION:
        # Collect previously asked questions to avoid duplication
        prev_questions_records = db.exec(
            select(InterviewQuestion)
            .where(InterviewQuestion.session_id == session_id)
            .order_by(InterviewQuestion.question_index)
        ).all()
        prev_questions = [q.question_text for q in prev_questions_records]

        next_category = get_target_category(next_index)
        next_q_data = await generate_question(
            job_role=session_record.job_role,
            experience_level=session_record.experience_level,
            category=next_category,
            question_index=next_index,
            previous_questions=prev_questions,
            resume_text=session_record.resume_text,
            api_key=api_key,
            last_response=transcript
        )

        next_q_record = InterviewQuestion(
            session_id=session_id,
            question_index=next_index,
            question_text=next_q_data["question_text"],
            category=next_q_data["category"],
            expected_answer=next_q_data.get("expected_answer")
        )
        db.add(next_q_record)
        db.commit()
        db.refresh(next_q_record)

        next_question = {
            "id": next_q_record.id,
            "question_index": next_q_record.question_index,
            "question_text": next_q_record.question_text,
            "category": next_q_record.category
        }

    return {
        "saved_response_id": response_record.id,
        "score_details": {
            "score": response_record.score,
            "feedback": response_record.feedback
        },
        "next_question": next_question
    }

@app.post("/api/end-session")
async def end_session(
    session_id: int = Form(...),
    api_key: Optional[str] = Form(None),
    violations_log: Optional[str] = Form(None),
    readiness_score: Optional[float] = Form(None),
    multiple_voice_violations: Optional[int] = Form(None),
    device_violations: Optional[int] = Form(None),
    integrity_score: Optional[float] = Form(None),
    violations_details_log: Optional[str] = Form(None),
    db: Session = Depends(get_session)
):
    session_record = db.get(InterviewSession, session_id)
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    # Fetch all responses and questions
    responses = db.exec(
        select(UserResponse).where(UserResponse.session_id == session_id)
    ).all()
    
    questions = db.exec(
        select(InterviewQuestion).where(InterviewQuestion.session_id == session_id)
    ).all()

    if not responses:
        raise HTTPException(status_code=400, detail="No answers submitted for this session")

    # 1. Calculate aggregated scores
    avg_overall = sum(r.score for r in responses) / len(responses)
    avg_tech = sum(r.technical_score for r in responses) / len(responses)
    avg_comm = sum(r.communication_score for r in responses) / len(responses)
    avg_grammar = sum(r.grammar_score for r in responses) / len(responses)
    avg_comp = sum(r.completeness_score for r in responses) / len(responses)

    # 2. Build QA mapping for session summary
    qa_list = []
    # Map questions by their IDs for alignment
    q_map = {q.id: q.question_text for q in questions}
    for r in responses:
        qa_list.append({
            "question": q_map.get(r.question_id, "Unknown Question"),
            "answer": r.transcript,
            "feedback": r.feedback
        })

    # 3. Generate summary
    summary = await generate_session_summary(
        api_key=api_key,
        job_role=session_record.job_role,
        experience_level=session_record.experience_level,
        questions_and_answers=qa_list
    )

    # 4. Update session
    session_record.overall_score = round(avg_overall, 1)
    session_record.technical_score = round(avg_tech, 1)
    session_record.communication_score = round(avg_comm, 1)
    session_record.grammar_score = round(avg_grammar, 1)
    session_record.completeness_score = round(avg_comp, 1)
    session_record.general_feedback = summary

    db.add(session_record)
    db.commit()
    db.refresh(session_record)

    # 5. Compile and save detailed PerformanceReport
    try:
        await generate_performance_report(
            session_id=session_id,
            api_key=api_key,
            violations_log_str=violations_log,
            readiness_score_val=readiness_score,
            db=db,
            multiple_voice_violations=multiple_voice_violations or 0,
            device_violations=device_violations or 0,
            integrity_score=integrity_score if integrity_score is not None else 100.0,
            violations_details_log=violations_details_log or "[]"
        )
        print(f"Generated performance report for session {session_id}.")
    except Exception as e:
        print(f"Error compiling performance report: {e}")

    return {
        "session_id": session_id,
        "overall_score": session_record.overall_score,
        "general_feedback": session_record.general_feedback
    }

@app.get("/api/sessions")
def get_sessions(db: Session = Depends(get_session)):
    """Returns all previous completed sessions."""
    statement = (
        select(InterviewSession)
        .where(InterviewSession.overall_score != None)
        .order_by(InterviewSession.created_at.desc())
    )
    results = db.exec(statement).all()
    return results

@app.get("/api/report/{session_id}")
async def get_report(session_id: int, db: Session = Depends(get_session)):
    """Retrieves full interview QA, breakdown metrics, and performance report."""
    session_record = db.get(InterviewSession, session_id)
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    questions_records = db.exec(
        select(InterviewQuestion)
        .where(InterviewQuestion.session_id == session_id)
        .order_by(InterviewQuestion.question_index)
    ).all()

    report_items = []
    for q in questions_records:
        resp = q.response
        report_items.append({
            "question_index": q.question_index,
            "question_text": q.question_text,
            "category": q.category,
            "transcript": resp.transcript if resp else "No answer recorded.",
            "duration_seconds": resp.duration_seconds if resp else 0,
            "speaking_speed_wpm": resp.speaking_speed_wpm if resp else 0,
            "score": resp.score if resp else 0,
            "technical_score": resp.technical_score if resp else 0,
            "communication_score": resp.communication_score if resp else 0,
            "grammar_score": resp.grammar_score if resp else 0,
            "completeness_score": resp.completeness_score if resp else 0,
            "expression_label": resp.expression_label if resp else None,
            "expression_detail": resp.expression_detail if resp else None,
            "feedback": resp.feedback if resp else "No feedback.",
            "grammar_corrections": resp.grammar_corrections if resp else None
        })

    # Fetch saved performance report record
    report_record = db.exec(
        select(PerformanceReport).where(PerformanceReport.session_id == session_id)
    ).first()

    if not report_record:
        # Auto-generate report if missing but user responses exist
        responses = db.exec(
            select(UserResponse).where(UserResponse.session_id == session_id)
        ).all()
        if responses:
            try:
                report_record = await generate_performance_report(
                    session_id=session_id,
                    api_key=None,
                    violations_log_str=None,
                    readiness_score_val=session_record.overall_score or 100.0,
                    db=db
                )
                print(f"Auto-generated missing performance report for session {session_id}.")
            except Exception as e:
                print(f"Auto-generation of performance report failed for session {session_id}: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to auto-generate report: {str(e)}")
        else:
            raise HTTPException(status_code=400, detail="Cannot view report: No answers recorded in this session. Complete at least one question first.")

    return {
        "session": {
            "id": session_record.id,
            "created_at": session_record.created_at,
            "job_role": session_record.job_role,
            "experience_level": session_record.experience_level,
            "session_type": session_record.session_type,
            "resume_name": session_record.resume_name,
            "overall_score": session_record.overall_score,
            "technical_score": session_record.technical_score,
            "communication_score": session_record.communication_score,
            "grammar_score": session_record.grammar_score,
            "completeness_score": session_record.completeness_score,
            "general_feedback": session_record.general_feedback
        },
        "qa": report_items,
        "report": report_record
    }

@app.get("/api/report/{session_id}/pdf")
async def get_report_pdf(session_id: int, db: Session = Depends(get_session)):
    """Generates and returns a beautifully structured PDF document for the session Evaluation."""
    session_record = db.get(InterviewSession, session_id)
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")
        
    report_record = db.exec(
        select(PerformanceReport).where(PerformanceReport.session_id == session_id)
    ).first()
    
    if not report_record:
        # Auto-generate report if missing but user responses exist
        responses = db.exec(
            select(UserResponse).where(UserResponse.session_id == session_id)
        ).all()
        if responses:
            try:
                report_record = await generate_performance_report(
                    session_id=session_id,
                    api_key=None,
                    violations_log_str=None,
                    readiness_score_val=session_record.overall_score or 100.0,
                    db=db
                )
                print(f"Auto-generated missing performance report for PDF: session {session_id}.")
            except Exception as e:
                print(f"Auto-generation of performance report for PDF failed: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to auto-generate performance report: {e}")
        else:
            raise HTTPException(status_code=404, detail="Performance report not found and no answers recorded.")
        
    questions_records = db.exec(
        select(InterviewQuestion)
        .where(InterviewQuestion.session_id == session_id)
        .order_by(InterviewQuestion.question_index)
    ).all()
    
    qa_list = []
    for q in questions_records:
        resp = q.response
        qa_list.append({
            "question_index": q.question_index,
            "question_text": q.question_text,
            "category": q.category,
            "transcript": resp.transcript if resp else "No answer recorded.",
            "duration_seconds": resp.duration_seconds if resp else 0,
            "speaking_speed_wpm": resp.speaking_speed_wpm if resp else 0,
            "score": resp.score if resp else 0,
            "expression_label": resp.expression_label if resp else "Neutral",
            "expression_detail": resp.expression_detail if resp else "",
            "feedback": resp.feedback if resp else "No feedback.",
            "grammar_corrections": resp.grammar_corrections if resp else None
        })
        
    try:
        pdf_bytes = build_pdf_report(report_record, session_record, qa_list)
    except Exception as e:
        print(f"Error compiling PDF Report: {e}")
        raise HTTPException(status_code=500, detail="Failed to compile PDF Report.")
        
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=report_{session_id}.pdf"
        }
    )

# --- AI PREP ASSISTANT ENDPOINTS ---

@app.post("/api/generate-study-plan")
async def generate_prep_study_plan(
    job_role: str = Form(...),
    experience_level: str = Form(...),
    timeline: str = Form(...),
    resume_text: Optional[str] = Form(None),
    api_key: Optional[str] = Form(None),
    db: Session = Depends(get_session)
):
    plan_data = await generate_study_plan(
        job_role=job_role,
        experience_level=experience_level,
        timeline=timeline,
        resume_text=resume_text,
        api_key=api_key
    )

    plan_record = PrepStudyPlan(
        job_role=job_role,
        experience_level=experience_level,
        timeline=timeline,
        skill_gaps=None,
        study_schedule=json.dumps(plan_data.get("study_schedule", [])),
        recommendations=json.dumps(plan_data.get("recommendations", []))
    )
    db.add(plan_record)
    db.commit()
    db.refresh(plan_record)

    return {
        "id": plan_record.id,
        "created_at": plan_record.created_at,
        "job_role": plan_record.job_role,
        "experience_level": plan_record.experience_level,
        "timeline": plan_record.timeline,
        "study_schedule": plan_data.get("study_schedule", []),
        "recommendations": plan_data.get("recommendations", [])
    }

@app.post("/api/analyze-skill-gap")
async def analyze_prep_skill_gap(
    resume_text: str = Form(...),
    job_description: str = Form(...),
    api_key: Optional[str] = Form(None)
):
    analysis_data = await analyze_skill_gap(
        resume_text=resume_text,
        job_description=job_description,
        api_key=api_key
    )
    return analysis_data

@app.get("/api/prep-plans")
def get_prep_plans(db: Session = Depends(get_session)):
    """Returns all previous generated study plans."""
    statement = select(PrepStudyPlan).order_by(PrepStudyPlan.created_at.desc())
    results = db.exec(statement).all()
    
    # Parse back the serialized JSON for frontend ease
    parsed_results = []
    for plan in results:
        parsed_results.append({
            "id": plan.id,
            "created_at": plan.created_at,
            "job_role": plan.job_role,
            "experience_level": plan.experience_level,
            "timeline": plan.timeline,
            "study_schedule": json.loads(plan.study_schedule) if plan.study_schedule else [],
            "recommendations": json.loads(plan.recommendations) if plan.recommendations else []
        })
    return parsed_results

@app.post("/api/parse-resume")
async def parse_resume_only(resume: UploadFile = File(...)):
    try:
        file_bytes = await resume.read()
        text = parse_resume(resume.filename, file_bytes)
        return {"text": text}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/log-client-error")
async def log_client_error(
    message: str = Form(...),
    filename: str = Form(...),
    lineno: int = Form(...),
    colno: int = Form(...)
):
    print(f"==================================================")
    print(f"🛑 CLIENT RUNTIME ERROR: {message}")
    print(f"   at {filename}:{lineno}:{colno}")
    print(f"==================================================")
    return {"status": "ok"}

# Serve the frontend statically
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")



