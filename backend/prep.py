import json
import httpx
from typing import Optional, Dict, List

# Static placeholder study plans for offline mode
STATIC_STUDY_PLANS = {
    "software engineering": {
        "schedule": [
            {
                "period": "Phase 1: Foundations (Days 1-3)",
                "topics": ["Data Structures (Arrays, Linked Lists, Trees, Hash Tables)", "Algorithms (Sorting, Binary Search, Big-O Analysis)"],
                "resources": ["LeetCode Easy/Medium", "GeeksforGeeks Data Structures", "Cracking the Coding Interview - Chapters 1-4"]
            },
            {
                "period": "Phase 2: Core Concepts (Days 4-7)",
                "topics": ["Object-Oriented Programming & SOLID Principles", "System Design Basics (Caching, Load Balancing, SQL vs NoSQL)"],
                "resources": ["Refactoring Guru (SOLID)", "System Design Primer (GitHub)", "Grokking the System Design Interview"]
            },
            {
                "period": "Phase 3: Deep Dive & Practice (Days 8-12)",
                "topics": ["Threading, Concurrency & Database Transactions", "Language-specific Internals (Garbage Collection, Memory model)"],
                "resources": ["Concurrency guides", "Official language docs", "Mock interview coding practices"]
            },
            {
                "period": "Phase 4: Behavioral & HR Prep (Days 13-14)",
                "topics": ["STAR Method response structuring", "Reviewing project experiences and conflict resolution stories"],
                "resources": ["STAR method worksheets", "Common behavioral question banks"]
            }
        ],
        "recommendations": [
            "Practice explaining your code aloud while writing it (crucial for technical rounds).",
            "Pick 2 major projects from your resume and prepare 3 different stories for each (success, challenge, teamwork)."
        ]
    },
    "data science": {
        "schedule": [
            {
                "period": "Phase 1: Math & Stats (Days 1-4)",
                "topics": ["Probability & Statistics (Hypothesis Testing, A/B Testing)", "Linear Algebra & Calculus foundations"],
                "resources": ["Khan Academy Statistics", "Penn State STAT 500 online notes"]
            },
            {
                "period": "Phase 2: ML Models (Days 5-8)",
                "topics": ["Supervised vs Unsupervised models", "Loss functions, Regularization (Lasso/Ridge), Hyperparameter tuning"],
                "resources": ["Introduction to Statistical Learning (ISLR)", "Scikit-Learn documentation guides"]
            },
            {
                "period": "Phase 3: Practical ML Engineering (Days 9-11)",
                "topics": ["Feature engineering, handling missing values, imbalanced datasets", "Model evaluation metrics (ROC-AUC, Precision-Recall)"],
                "resources": ["Kaggle Learn courses", "Machine Learning Design Patterns"]
            },
            {
                "period": "Phase 4: Deep Learning & SQL (Days 12-14)",
                "topics": ["SQL window functions and aggregates", "Neural networks & Transformer foundations"],
                "resources": ["SQLZoo / LeetCode SQL", "DeepLearning.AI courses"]
            }
        ],
        "recommendations": [
            "Be prepared to explain the mathematical assumptions behind linear regression and support vector machines.",
            "Study how to run and size A/B tests, as these are highly tested in product analytics roles."
        ]
    }
}

async def generate_study_plan(
    job_role: str,
    experience_level: str,
    timeline: str,
    resume_text: Optional[str] = None,
    api_key: Optional[str] = None
) -> Dict[str, any]:
    """Generates a study plan. Calls Gemini API if api_key is available, otherwise local static."""
    if api_key:
        try:
            return await generate_study_plan_gemini(api_key, job_role, experience_level, timeline, resume_text)
        except Exception as e:
            print(f"Error generating study plan on Gemini: {e}. Falling back to static.")

    # Offline static plan fallback
    role_key = job_role.lower()
    plan_key = "software engineering"
    if "data" in role_key:
        plan_key = "data science"
        
    static_plan = STATIC_STUDY_PLANS.get(plan_key, STATIC_STUDY_PLANS["software engineering"])
    
    # Custom feedback if resume is present
    recommendations = list(static_plan["recommendations"])
    if resume_text:
        recommendations.append("Based on your uploaded resume: Focus on clarifying the scale, database configurations, and testing architectures mentioned in your project descriptions.")

    return {
        "study_schedule": static_plan["schedule"],
        "recommendations": recommendations,
        "skill_gaps": None
    }

async def generate_study_plan_gemini(
    api_key: str,
    job_role: str,
    experience_level: str,
    timeline: str,
    resume_text: Optional[str] = None
) -> Dict[str, any]:
    """Calls Gemini to generate a tailored preparation study plan."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"

    prompt = (
        "You are an expert career coach. Generate a customized preparation study plan for an interview candidate.\n\n"
        f"Target Job Role: {job_role}\n"
        f"Experience Level: {experience_level}\n"
        f"Timeline Available: {timeline}\n"
    )

    if resume_text:
        prompt += f"\nCandidate's Resume Text:\n{resume_text[:2000]}\n"

    prompt += (
        "\nProvide your plan strictly as a JSON object with the following keys:\n"
        "- \"study_schedule\": a list of objects, each with:\n"
        "    - \"period\": string (e.g. \"Days 1-2\", \"Week 1\")\n"
        "    - \"topics\": list of strings (specific subjects to study)\n"
        "    - \"resources\": list of strings (suggested platforms, books, or URLs)\n"
        "- \"recommendations\": list of strings (actionable advice tailored to their resume projects/skills)\n\n"
        "Make sure the schedule splits the timeline evenly and provides concrete resources. Do not use Markdown wrappers."
    )

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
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
        return json.loads(text)

async def analyze_skill_gap(
    resume_text: str,
    job_description: str,
    api_key: Optional[str] = None
) -> Dict[str, any]:
    """Compares candidate resume against job description to outline matched, missing, and recommendations."""
    if not resume_text:
        return {
            "matched_skills": [],
            "missing_skills": ["Please upload a resume in the Configuration tab first to run this analysis."],
            "recommendations": "No resume found. Upload a resume to enable skill-gap comparisons."
        }

    if api_key:
        try:
            return await analyze_skill_gap_gemini(api_key, resume_text, job_description)
        except Exception as e:
            print(f"Error on skill gap analysis Gemini: {e}")

    # Offline keyword heuristic analyzer
    resume_lower = resume_text.lower()
    jd_lower = job_description.lower()
    
    # Common tech keywords
    tech_keywords = [
        "python", "javascript", "react", "fastapi", "sql", "nosql", "docker", "aws", "kubernetes",
        "java", "c++", "c#", "golang", "microservices", "testing", "ci/cd", "machine learning",
        "statistics", "nlp", "pandas", "numpy", "pytorch", "tensorflow", "git", "linux"
    ]
    
    matched = []
    missing = []
    
    for kw in tech_keywords:
        in_jd = kw in jd_lower
        in_resume = kw in resume_lower
        
        if in_jd and in_resume:
            matched.append(kw.capitalize())
        elif in_jd and not in_resume:
            missing.append(kw.capitalize())

    # Default if nothing matches
    if not matched and not missing:
        missing.append("General role keywords (Check JD details)")

    feedback = (
        "Offline Heuristic Matching:\n"
        "We matched common tech keywords. Be sure to highlight missing skills in your projects or cover letters if you possess them."
    )

    return {
        "matched_skills": matched,
        "missing_skills": missing,
        "recommendations": feedback
    }

async def analyze_skill_gap_gemini(
    api_key: str,
    resume_text: str,
    job_description: str
) -> Dict[str, any]:
    """Uses Gemini API to perform a deep semantic skill-gap comparison."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"

    prompt = (
        "You are an expert HR sourcer. Compare the candidate's resume against the target Job Description to highlight skill gaps.\n\n"
        "CANDIDATE RESUME:\n"
        f"{resume_text[:2000]}\n\n"
        "TARGET JOB DESCRIPTION:\n"
        f"{job_description[:2000]}\n\n"
        "Return your assessment strictly as a JSON object with three keys:\n"
        "- \"matched_skills\": list of strings (skills found in both resume and JD)\n"
        "- \"missing_skills\": list of strings (critical skills, frameworks, or experience requested in the JD but not found in the resume)\n"
        "- \"recommendations\": string (1-2 paragraphs of actionable suggestions on how to bridge the gap or present transferable skills)\n\n"
        "Ensure the output is clean JSON. Do not wrap in markdown tags."
    )

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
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
        return json.loads(text)
