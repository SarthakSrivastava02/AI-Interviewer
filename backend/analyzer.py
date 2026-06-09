import json
import httpx
import base64
from typing import Optional, Dict, List

# Common filler words to detect in transcripts
FILLER_WORDS = ["um", "uh", "like", "basically", "actually", "you know", "sort of", "kind of"]

def calculate_speaking_speed(word_count: int, duration_seconds: float) -> float:
    """Calculates words per minute (WPM)."""
    if duration_seconds <= 0:
        return 0.0
    minutes = duration_seconds / 60.0
    return round(word_count / minutes, 1)

def get_speaking_speed_feedback(wpm: float) -> str:
    """Returns feedback regarding speaking rate."""
    if wpm == 0:
        return "No speech detected."
    elif wpm < 90:
        return f"Your speaking rate is slow ({wpm} WPM). Try to speak a bit faster and with more confidence."
    elif wpm > 160:
        return f"Your speaking rate is fast ({wpm} WPM). Try to slow down, enunciate clearly, and use pauses for emphasis."
    else:
        return f"Great pace! Your speaking rate of {wpm} WPM is within the ideal professional range (110-150 WPM)."

def analyze_filler_words(text: str) -> Dict[str, int]:
    """Counts occurrence of filler words in the transcript."""
    lower_text = text.lower()
    counts = {}
    for word in FILLER_WORDS:
        count = lower_text.count(word)
        if count > 0:
            counts[word] = count
    return counts

def analyze_response_offline(
    question_text: str,
    transcript: str,
    duration_seconds: float,
    job_role: str,
    face_image_bytes: Optional[bytes] = None
) -> Dict[str, any]:
    """
    Grades responses offline using basic NLP heuristics:
    - Text length
    - Keyword presence relevant to the job role
    - Filler word count deductions
    """
    words = transcript.strip().split()
    word_count = len(words)
    
    if word_count == 0:
        return {
            "score": 0.0,
            "technical_score": 0.0,
            "communication_score": 0.0,
            "grammar_score": 0.0,
            "completeness_score": 0.0,
            "feedback": "No answer was recorded. Please check your microphone and try again.",
            "grammar_corrections": None
        }

    # Speaking Speed & Fillers
    wpm = calculate_speaking_speed(word_count, duration_seconds)
    fillers = analyze_filler_words(transcript)
    total_fillers = sum(fillers.values())

    # Heuristic scoring out of 100
    # 1. Completeness base: length of response
    completeness_score = min(100.0, (word_count / 120.0) * 100.0) # Ideal response has ~120 words
    
    # 2. Grammar base: start high, subtract for heavy filler usage
    grammar_score = max(50.0, 100.0 - (total_fillers * 5.0))
    
    # 3. Communication score: speed checks + filler checks
    speed_penalty = 0.0
    if wpm < 90 or wpm > 160:
        speed_penalty = 15.0
    communication_score = max(40.0, 100.0 - (total_fillers * 4.0) - speed_penalty)

    # 4. Technical score: look for keyword presence based on role/question
    keywords_found = []
    technical_keywords = ["design", "architecture", "scale", "performance", "testing", "algorithm", 
                          "database", "cache", "security", "thread", "process", "cloud", "rest", "api",
                          "model", "data", "regression", "neural", "feature", "learning", "network", "fiber"]
    
    for kw in technical_keywords:
        if kw in transcript.lower():
            keywords_found.append(kw)
            
    keyword_bonus = min(40.0, len(keywords_found) * 8.0)
    # Base technical score on length + keywords
    technical_score = min(100.0, (completeness_score * 0.6) + keyword_bonus)

    # Average overall score
    overall_score = round((technical_score + communication_score + grammar_score + completeness_score) / 4, 1)

    # Compile feedback
    speed_feed = get_speaking_speed_feedback(wpm)
    filler_feed = f" You used {total_fillers} filler words ({', '.join([f'{k}:{v}' for k,v in fillers.items()])})." if total_fillers > 0 else " Excellent job avoiding filler words!"
    
    feedback = (
        f"Offline Evaluation Mode:\n"
        f"- {speed_feed}\n"
        f"- Answer length: {word_count} words.{filler_feed}\n"
        f"- Technical detail: Graded based on keyword matches ({', '.join(keywords_found) if keywords_found else 'none found'})."
    )

    grammar_corrections = None
    if total_fillers > 3:
        grammar_corrections = "Tip: Try pausing silently instead of saying filler words like " + ", ".join(fillers.keys())

    return {
        "score": overall_score,
        "technical_score": round(technical_score, 1),
        "communication_score": round(communication_score, 1),
        "grammar_score": round(grammar_score, 1),
        "completeness_score": round(completeness_score, 1),
        "expression_label": "Neutral",
        "expression_detail": "Offline Evaluation Mode: Webcam frame analysis is deactivated. Activate AI Online Engine to analyze facial expressions.",
        "feedback": feedback,
        "grammar_corrections": grammar_corrections
    }

async def analyze_response_gemini(
    api_key: str,
    question_text: str,
    transcript: str,
    duration_seconds: float,
    job_role: str,
    face_image_bytes: Optional[bytes] = None
) -> Dict[str, any]:
    """Analyzes and scores a single response using the Gemini API."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
    
    words = transcript.strip().split()
    word_count = len(words)
    wpm = calculate_speaking_speed(word_count, duration_seconds)
    fillers = analyze_filler_words(transcript)
    total_fillers = sum(fillers.values())
    
    speed_feedback = get_speaking_speed_feedback(wpm)

    prompt = (
        "You are an expert technical interviewer. Evaluate the candidate's response to the given question.\n"
        "You are also provided with an image frame captured from their webcam during the response. Analyze their facial expressions, "
        "eye contact, and body language to assess engagement, confidence, or nervousness.\n\n"
        "QUESTION:\n"
        f"\"{question_text}\"\n\n"
        "CANDIDATE RESPONSE TRANSCRIPT:\n"
        f"\"{transcript}\"\n\n"
        "METRICS COMPILED BY CLIENT:\n"
        f"- Word Count: {word_count} words\n"
        f"- Speaking Pace: {wpm} WPM ({speed_feedback})\n"
        f"- Filler Word Count: {total_fillers} fillers ({json.dumps(fillers)})\n\n"
        "Provide your evaluation strictly as a JSON object with the following keys:\n"
        "- \"technical_score\": float (0-100, grading depth, correctness, and structure)\n"
        "- \"communication_score\": float (0-100, grading fluency, speed feedback, and filler usage)\n"
        "- \"grammar_score\": float (0-100, grading vocabulary and sentence structure)\n"
        "- \"completeness_score\": float (0-100, grading if all parts of the question were answered)\n"
        "- \"expression_label\": string (brief classification of their facial expression, e.g. \"Confident\", \"Smiling\", \"Focused\", \"Nervous\", \"Anxious\", \"Neutral\")\n"
        "- \"expression_detail\": string (1-2 sentences of body language critique based on their camera image frame, evaluating eye contact and posture)\n"
        "- \"feedback\": string (1-2 paragraphs of constructive criticism, highlighting strengths and specific areas to improve)\n"
        "- \"grammar_corrections\": string or null (specific examples of poor phrasing from transcript, or grammatical corrections, or null if fine)\n\n"
        "Ensure the output is valid JSON. Do not wrap in markdown tags."
    )

    parts = [{"text": prompt}]
    
    # If image frame is uploaded, attach it as inline data for multimodal processing
    if face_image_bytes:
        b64_image = base64.b64encode(face_image_bytes).decode("utf-8")
        parts.append({
            "inlineData": {
                "mimeType": "image/jpeg",
                "data": b64_image
            }
        })

    payload = {
        "contents": [{
            "parts": parts
        }],
        "generationConfig": {
            "responseMimeType": "application/json"
        }
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
        
        # Calculate overall score
        t_score = result.get("technical_score", 70.0)
        c_score = result.get("communication_score", 70.0)
        g_score = result.get("grammar_score", 70.0)
        comp_score = result.get("completeness_score", 70.0)
        overall_score = round((t_score + c_score + g_score + comp_score) / 4, 1)
        
        # Extract expressions
        expr_label = result.get("expression_label", "Focused")
        expr_detail = result.get("expression_detail", "Good visual connection.")
        
        # Merge metrics into feedback
        combined_feedback = f"Pace: {speed_feedback}\n\nBody Language: {expr_detail}\n\n" + result.get("feedback", "")

        return {
            "score": overall_score,
            "technical_score": t_score,
            "communication_score": c_score,
            "grammar_score": g_score,
            "completeness_score": comp_score,
            "expression_label": expr_label,
            "expression_detail": expr_detail,
            "feedback": combined_feedback,
            "grammar_corrections": result.get("grammar_corrections")
        }

async def generate_session_summary(
    api_key: Optional[str],
    job_role: str,
    experience_level: str,
    questions_and_answers: List[Dict[str, str]]
) -> str:
    """Generates an overall feedback summary for the entire interview session."""
    if not api_key:
        return "Interview session completed. Review the individual question scores and constructive feedback in your report below."

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"

    session_data = ""
    for idx, qa in enumerate(questions_and_answers):
        session_data += (
            f"Question {idx+1}: {qa['question']}\n"
            f"Answer {idx+1}: {qa['answer']}\n"
            f"Feedback {idx+1}: {qa['feedback']}\n\n"
        )

    prompt = (
        "You are the Lead Recruiter. Summarize this candidate's performance based on the following interview transcript and feedback.\n\n"
        f"Role: {job_role}\n"
        f"Level: {experience_level}\n\n"
        "INTERVIEW QUESTIONS AND ANSWERS:\n"
        f"{session_data}\n"
        "Provide a high-level summary (3-4 bullet points) covering:\n"
        "1. Overall impression & suitability for the role.\n"
        "2. Key technical strengths demonstrated.\n"
        "3. Principal communication or technical areas that need improvement.\n"
        "4. Recommendations/resources for preparation."
    )

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"Error generating session summary: {e}")
        return "Could not generate dynamic summary. Review details of each question response."
