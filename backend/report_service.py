import json
import httpx
from datetime import datetime
from typing import Optional, List, Dict
from sqlmodel import Session, select
from .models import InterviewSession, InterviewQuestion, UserResponse, PerformanceReport

def get_grade_for_score(score: float) -> str:
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    elif score >= 60:
        return "D"
    else:
        return "F"

def get_final_recommendation(score: float) -> str:
    if score >= 78:
        return "Interview Ready"
    elif score >= 65:
        return "Needs Improvement"
    else:
        return "Requires Significant Practice"

async def generate_performance_report(
    session_id: int,
    api_key: Optional[str],
    violations_log_str: Optional[str],
    readiness_score_val: Optional[float],
    db: Session,
    multiple_voice_violations: int = 0,
    device_violations: int = 0,
    integrity_score: float = 100.0,
    violations_details_log: str = "[]"
) -> PerformanceReport:
    """
    Compiles detailed interview metrics, voice analytics, and facial analytics.
    Fills AI recommendations using Gemini (Online) or heuristic fallbacks (Offline).
    """
    # Fetch session and related records
    session = db.get(InterviewSession, session_id)
    if not session:
        raise ValueError(f"Session with ID {session_id} not found.")

    responses = db.exec(
        select(UserResponse).where(UserResponse.session_id == session_id)
    ).all()
    
    questions = db.exec(
        select(InterviewQuestion).where(InterviewQuestion.session_id == session_id)
    ).all()

    # Calculate statistics
    q_asked = len(questions)
    q_answered = len(responses)
    
    total_duration = sum(r.duration_seconds for r in responses)
    avg_response_time = (total_duration / q_answered) if q_answered > 0 else 0.0
    
    avg_wpm = (sum(r.speaking_speed_wpm for r in responses) / q_answered) if q_answered > 0 else 0.0
    
    # Analyze filler words
    from .analyzer import analyze_filler_words
    total_fillers = 0
    for r in responses:
        fillers = analyze_filler_words(r.transcript)
        total_fillers += sum(fillers.values())

    # Parse violations
    violations_count = 0
    violations_list = []
    if violations_log_str:
        try:
            violations_list = json.loads(violations_log_str)
            violations_count = len(violations_list)
        except Exception:
            pass

    # Basic score averages from database
    base_overall = (sum(r.score for r in responses) / q_answered) if q_answered > 0 else 60.0
    base_tech = (sum(r.technical_score for r in responses) / q_answered) if q_answered > 0 else 60.0
    base_comm = (sum(r.communication_score for r in responses) / q_answered) if q_answered > 0 else 60.0
    base_grammar = (sum(r.grammar_score for r in responses) / q_answered) if q_answered > 0 else 60.0
    base_comp = (sum(r.completeness_score for r in responses) / q_answered) if q_answered > 0 else 60.0

    readiness_score = readiness_score_val if readiness_score_val is not None else 85.0
    grade = get_grade_for_score(base_overall)
    final_rec = get_final_recommendation(base_overall)

    # Confidence Trend tracker
    confidence_trend_list = []
    for r in responses:
        # Infer a confidence metric per response from communication/expression
        conf = r.communication_score
        if r.expression_label in ["Confident", "Smiling", "Focused"]:
            conf = min(100.0, conf + 5.0)
        elif r.expression_label in ["Nervous", "Anxious"]:
            conf = max(40.0, conf - 10.0)
        confidence_trend_list.append(round(conf, 1))

    # Fallback / Initial variables
    report_data = {
        "overall_score": round(base_overall, 1),
        "grade": grade,
        "readiness_score": readiness_score,
        "final_recommendation": final_rec,
        
        "tech_knowledge_score": round(base_tech, 1),
        "problem_solving_score": round(base_tech * 0.95, 1),
        "domain_knowledge_score": round(base_tech * 1.02, 1),
        
        "speaking_clarity_score": round(base_comm, 1),
        "fluency_score": round(base_grammar, 1),
        "speaking_pace_analysis": f"Average speaking rate of {round(avg_wpm, 1)} WPM. Standard professional range is 110-150 WPM.",
        "vocabulary_quality": "Good domain-specific terminology usage.",
        
        "confidence_score": 75.0,
        "eye_contact_score": 80.0,
        "attention_score": 85.0,
        "engagement_score": 78.0,
        "professionalism_score": 85.0,
        
        "technical_strengths": "Demonstrated a good baseline technical awareness and domain concept understanding.",
        "communication_strengths": "Capable of expressing core algorithms and logic paths clearly.",
        "behavioral_strengths": "Maintained a composed and attentive stance during the session.",
        
        "weak_technical_areas": "Some responses lacked architectural depth or scale analysis.",
        "communication_issues": f"Used {total_fillers} filler words during responses. Speak with pauses instead of filler cues.",
        "confidence_issues": "Webcam snapshots showed minor nervous cues during tough questions.",
        "behavioral_issues": "Fidgeted slightly, posture could be more upright and confident.",
        
        "learning_roadmap": "1. Solidify core data structures & algorithms.\n2. Deep dive into system design and scaling patterns.\n3. Complete practice mockup interviews weekly.",
        "practice_suggestions": "Try answering questions while holding a silent pause for 2 seconds to formulate structured points.",
        "improvement_tips": "Speak slightly slower, maintain eye level camera setup, and avoid vocal fillers.",
        "recommended_resources": "- Designing Data-Intensive Applications by Martin Kleppmann\n- Cracking the Coding Interview book\n- Google Developer Design Patterns roadmap"
    }

    # If API Key is configured, fetch full report content from Gemini
    if api_key:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
        
        qa_transcript = ""
        for idx, r in enumerate(responses):
            q_text = next((q.question_text for q in questions if q.id == r.question_id), "Unknown question")
            qa_transcript += (
                f"Question {idx+1}: {q_text}\n"
                f"Transcript: {r.transcript}\n"
                f"Duration: {r.duration_seconds}s | WPM: {r.speaking_speed_wpm}\n"
                f"Qualitative cues: {r.expression_label} - {r.expression_detail}\n\n"
            )

        prompt = (
            "You are the Lead Technical Interview Evaluator. We have compiled metrics on a candidate's mock interview.\n"
            "Analyze the transcript and generate a detailed Performance Report.\n\n"
            f"Job Role: {session.job_role}\n"
            f"Experience Level: {session.experience_level}\n"
            f"Readiness score from setup: {readiness_score}/100\n\n"
            "INTERVIEW TRANSCRIPT & FEEDBACK:\n"
            f"{qa_transcript}\n\n"
            "STATISTICS & VOICE ANALYTICS:\n"
            f"- Total Duration: {total_duration} seconds\n"
            f"- Questions Asked: {q_asked} | Answered: {q_answered}\n"
            f"- Average Speaking Speed: {avg_wpm} WPM\n"
            f"- Total Filler Words Detected: {total_fillers}\n"
            f"- Posture violations (multiple faces): {violations_count} times ({violations_log_str})\n\n"
            "Provide your evaluation strictly as a JSON object with the following keys. Fill values objectively:\n"
            "- \"grade\": string (\"A\", \"B\", \"C\", \"D\", or \"F\" based on response quality)\n"
            "- \"final_recommendation\": string (\"Interview Ready\", \"Needs Improvement\", or \"Requires Significant Practice\")\n"
            "- \"tech_knowledge_score\": float (0-100)\n"
            "- \"problem_solving_score\": float (0-100)\n"
            "- \"domain_knowledge_score\": float (0-100)\n"
            "- \"speaking_clarity_score\": float (0-100)\n"
            "- \"fluency_score\": float (0-100)\n"
            "- \"speaking_pace_analysis\": string (brief summary of speaking speed and pace stability)\n"
            "- \"vocabulary_quality\": string (brief assessment of vocabulary depth and domain terminology)\n"
            "- \"confidence_score\": float (0-100, based on visual cues and speech flow)\n"
            "- \"eye_contact_score\": float (0-100, based on snapshots and focus)\n"
            "- \"attention_score\": float (0-100)\n"
            "- \"engagement_score\": float (0-100)\n"
            "- \"professionalism_score\": float (0-100)\n"
            "- \"technical_strengths\": string (detailed summary of technical strengths)\n"
            "- \"communication_strengths\": string (detailed summary of communication strengths)\n"
            "- \"behavioral_strengths\": string (detailed summary of behavioral strengths)\n"
            "- \"weak_technical_areas\": string (main technical gaps observed)\n"
            "- \"communication_issues\": string (main verbal flaws, fillers, or speed issues)\n"
            "- \"confidence_issues\": string (nervous cues, speed fluctuations, eye drift)\n"
            "- \"behavioral_issues\": string (posture, camera position, visual framing adjustments)\n"
            "- \"learning_roadmap\": string (structured learning steps, bulleted)\n"
            "- \"practice_suggestions\": string (bulleted practice recommendations)\n"
            "- \"improvement_tips\": string (bulleted tips for interview day)\n"
            "- \"recommended_resources\": string (bulleted resources, books, courses, links)\n\n"
            "Ensure the output is valid JSON, containing only the JSON structure. Do not wrap in markdown quotes."
        )

        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "responseMimeType": "application/json"
            }
        }

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                res = await client.post(url, json=payload)
                res.raise_for_status()
                data = res.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                ai_result = json.loads(text)
                
                # Update report data fields safely
                for k in report_data.keys():
                    if k in ai_result:
                        report_data[k] = ai_result[k]
        except Exception as e:
            print(f"Error calling Gemini for performance report: {e}. Falling back to heuristics.")

    # Calculate integrity assessment
    integrity_assessment = "REVIEW REQUIRED" if (integrity_score < 85 or device_violations > 0 or multiple_voice_violations > 0 or violations_count > 1) else "PASS"

    # Create PerformanceReport database model
    report_record = PerformanceReport(
        session_id=session_id,
        overall_score=report_data["overall_score"],
        grade=report_data["grade"],
        readiness_score=report_data["readiness_score"],
        final_recommendation=report_data["final_recommendation"],
        
        tech_knowledge_score=report_data["tech_knowledge_score"],
        problem_solving_score=report_data["problem_solving_score"],
        domain_knowledge_score=report_data["domain_knowledge_score"],
        
        speaking_clarity_score=report_data["speaking_clarity_score"],
        fluency_score=report_data["fluency_score"],
        speaking_pace_analysis=report_data["speaking_pace_analysis"],
        vocabulary_quality=report_data["vocabulary_quality"],
        filler_word_count=total_fillers,
        
        confidence_score=report_data["confidence_score"],
        eye_contact_score=report_data["eye_contact_score"],
        attention_score=report_data["attention_score"],
        engagement_score=report_data["engagement_score"],
        professionalism_score=report_data["professionalism_score"],
        
        technical_strengths=report_data["technical_strengths"],
        communication_strengths=report_data["communication_strengths"],
        behavioral_strengths=report_data["behavioral_strengths"],
        
        weak_technical_areas=report_data["weak_technical_areas"],
        communication_issues=report_data["communication_issues"],
        confidence_issues=report_data["confidence_issues"],
        behavioral_issues=report_data["behavioral_issues"],
        
        learning_roadmap=report_data["learning_roadmap"],
        practice_suggestions=report_data["practice_suggestions"],
        improvement_tips=report_data["improvement_tips"],
        recommended_resources=report_data["recommended_resources"],
        
        total_duration_seconds=total_duration,
        questions_asked=q_asked,
        questions_answered=q_answered,
        average_response_time=round(avg_response_time, 1),
        
        average_eye_contact=report_data["eye_contact_score"],
        average_confidence=report_data["confidence_score"],
        attention_consistency=report_data["attention_score"],
        multiple_face_violations=violations_count,
        violations_log=json.dumps(violations_list),
        
        average_speaking_speed=round(avg_wpm, 1),
        confidence_trend=json.dumps(confidence_trend_list),

        # Security Integrity fields
        multiple_voice_violations=multiple_voice_violations,
        device_violations=device_violations,
        integrity_score=integrity_score,
        integrity_assessment=integrity_assessment,
        violations_details_log=violations_details_log
    )

    db.add(report_record)
    db.commit()
    db.refresh(report_record)
    return report_record
