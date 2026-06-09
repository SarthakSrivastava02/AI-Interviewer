import json
import random
import httpx
from typing import Optional, List, Dict

# Predefined high-quality question bank for Offline Fallback Mode
DEFAULT_QUESTIONS: Dict[str, Dict[str, Dict[str, List[str]]]] = {
    "software engineering": {
        "junior": {
            "technical": [
                "What is the difference between a process and a thread? How do they handle memory?",
                "Can you explain what a hash collision is and how hash tables resolve it?",
                "What is the difference between SQL and NoSQL databases? When would you use which?",
                "Explain the concept of RESTful API and the primary HTTP methods (GET, POST, PUT, DELETE).",
                "What is Git, and what is the difference between 'git merge' and 'git rebase'?"
            ],
            "behavioral": [
                "Describe a time when you had to work in a team to solve a difficult programming challenge.",
                "How do you handle a situation where you realize you cannot meet a deadline you agreed to?",
                "Tell me about a project you worked on recently that you are proud of. What went well?"
            ],
            "hr": [
                "Why do you want to join our company as a software engineer?",
                "Where do you see yourself in 3 to 5 years in terms of technical growth?",
                "What are your greatest strengths and weaknesses as a developer?"
            ]
        },
        "mid": {
            "technical": [
                "Explain the SOLID design principles. Pick one and explain how it improves code quality.",
                "How does memory management and garbage collection work in a language like Java, Python, or JavaScript?",
                "What are design patterns? Explain the difference between Singleton, Factory, and Observer patterns.",
                "Explain the difference between optimistic and pessimistic locking in database transactions.",
                "How do you design a system to handle high read traffic? Talk about caching strategies."
            ],
            "behavioral": [
                "Tell me about a time you had a technical disagreement with a team member. How did you resolve it?",
                "Describe a situation where you had to quickly learn a new technology or framework to complete a project.",
                "Share an instance where you took the initiative to improve an existing codebase or process."
            ],
            "hr": [
                "What is your ideal work environment? Do you prefer collaborating closely or working independently?",
                "Why are you looking to leave your current role, and what are you hoping to find in this new position?",
                "How do you prioritize multiple tasks and handle pressure when under tight deadlines?"
            ]
        },
        "senior": {
            "technical": [
                "Design a system like Twitter/X. Focus on how you would handle the scale of timeline generation.",
                "Explain the CAP theorem. In a highly distributed database system, when would you prioritize consistency over availability?",
                "Describe how you would design and implement a secure microservices architecture with authentication (JWT, OAuth2).",
                "How do you identify, diagnose, and resolve a memory leak or database deadlock in a production environment?",
                "Explain the concept of Event Sourcing and CQRS. What are the benefits and trade-offs compared to CRUD?"
            ],
            "behavioral": [
                "Describe a time when a critical bug occurred in production. How did you coordinate the response and fix it?",
                "Tell me about a time when you mentored a junior engineer. What was your approach, and what was the outcome?",
                "How do you balance technical debt against delivering new features under pressure from product management?"
            ],
            "hr": [
                "What is your philosophy on leading engineering teams and building a positive engineering culture?",
                "How do you align business goals with technical architecture decisions?",
                "What factors make a software engineering project successful, and how do you ensure those factors are met?"
            ]
        }
    },
    "data science": {
        "junior": {
            "technical": [
                "What is the difference between supervised and unsupervised learning? Give examples of both.",
                "Explain the difference between L1 (Lasso) and L2 (Ridge) regularization. How do they affect model weights?",
                "What is overfitting, and how do you detect and prevent it in a machine learning model?",
                "Explain how a Random Forest classifier works. What is bagging?",
                "How do you handle missing values or imbalanced data in a dataset before model training?"
            ],
            "behavioral": [
                "Tell me about a time you had to explain a complex statistical model or data insight to a non-technical audience.",
                "Describe a project where you spent a lot of time cleaning and preparing data. What challenges did you face?",
                "How do you stay updated with the latest trends and papers in machine learning and data science?"
            ],
            "hr": [
                "What inspired you to pursue a career in Data Science?",
                "What kind of data science projects excite you the most, and why?",
                "How do you handle constructive feedback on your model performance or methodology?"
            ]
        },
        "mid": {
            "technical": [
                "Explain the bias-variance trade-off. How does model complexity influence this trade-off?",
                "What is the difference between Gradient Boosting and Random Forest? Explain XGBoost's specific improvements.",
                "Explain how backpropagation works in artificial neural networks. What is the role of activation functions?",
                "Describe the metrics you would use to evaluate an imbalanced binary classification model (Precision, Recall, F1, ROC-AUC).",
                "What is A/B testing? How do you calculate sample size and check statistical significance?"
            ],
            "behavioral": [
                "Tell me about a time a machine learning model failed to deliver the expected business results. What did you learn?",
                "Describe a situation where you had to push back on a business request because the data did not support it.",
                "Explain a time when you had to collaborate with data engineers and software engineers to deploy a model to production."
            ],
            "hr": [
                "How do you deal with ambiguity when working with a new dataset that lacks clear documentation?",
                "What are your expectations from a data science team lead or manager?",
                "How do you balance building a complex, highly accurate model versus a simple, explainable model?"
            ]
        },
        "senior": {
            "technical": [
                "How would you design a recommendation system for an e-commerce platform with millions of users and items?",
                "Explain the Transformer architecture. How does self-attention work, and how does it compare to LSTM/RNNs?",
                "Describe your strategy for scaling model training and inference on massive datasets (e.g., using Spark, distributed training, GPUs).",
                "How do you handle concept drift and model monitoring in a production environment? What metrics do you track?",
                "Explain the mathematical foundation and use cases of Gaussian Processes or Bayesian Optimization."
            ],
            "behavioral": [
                "Tell me about a time you led a data science project from conception to deployment. What business value did it create?",
                "How do you handle disagreement between your analytical findings and a senior executive's intuition?",
                "Describe a time you had to make a critical decision with incomplete or noisy data. What was your process?"
            ],
            "hr": [
                "How do you approach building a data-driven culture across an entire organization?",
                "What is your strategy for recruiting, mentoring, and retaining top data science talent?",
                "How do you align machine learning research initiatives with short-term business deliverables?"
            ]
        }
    },
    "telecom": {
        "junior": {
            "technical": [
                "What is the difference between circuit switching and packet switching? Where are they used?",
                "Explain the OSI 7-layer model. What are the key duties of the Transport layer versus the Network layer?",
                "What is the difference between IPv4 and IPv6? Why is the transition to IPv6 necessary?",
                "Explain the concepts of modulation and demodulation. Why do we need carrier waves?",
                "What are TCP and UDP? When is UDP preferred over TCP in telecommunications?"
            ],
            "behavioral": [
                "Describe a time you had to troubleshoot a network connection issue. What was your process?",
                "Tell me about a group project where you had to coordinate configuration changes with others.",
                "How do you prioritize task management when working on multiple network issues simultaneously?"
            ],
            "hr": [
                "Why are you interested in working in the telecommunications sector?",
                "Where do you see the future of telecommunications going in the next 5 years?",
                "What are your career goals regarding network certifications or specializations?"
            ]
        },
        "mid": {
            "technical": [
                "Explain the key differences between 4G LTE and 5G architectures. What is network slicing?",
                "How does Orthogonal Frequency Division Multiplexing (OFDM) work, and why is it used in modern wireless networks?",
                "Explain the concept of optical fiber communication. What are attenuation, dispersion, and WDM?",
                "Describe how routing protocols like OSPF and BGP differ in terms of convergence, scaling, and application.",
                "How does handover (handoff) work in cellular networks? Explain soft handover vs. hard handover."
            ],
            "behavioral": [
                "Describe a time when you had to troubleshoot a critical network outage under high pressure. How did you handle it?",
                "Tell me about a time you had to explain a complex network design proposal to a non-technical manager.",
                "Explain a situation where you had to configure a network device with very little documentation."
            ],
            "hr": [
                "How do you balance maintaining network stability with deploying upgrade changes?",
                "What is your approach to handling customer-facing technical support escalation calls?",
                "Why do you want to join our specific network engineering team?"
            ]
        },
        "senior": {
            "technical": [
                "Design a highly available core network architecture for a mobile operator. Address redundancy and load balancing.",
                "Explain Software Defined Networking (SDN) and Network Functions Virtualization (NFV). How do they change telecom deployment?",
                "Describe the radio interface protocols in 5G NR (PHY, MAC, RLC, PDCP). How does beamforming work at the physical layer?",
                "How do you design a network QOS framework to prioritize real-time VoIP and video streaming over standard web traffic?",
                "Explain the security vulnerabilities in SS7/Diameter signaling protocols and how modern networks mitigate them."
            ],
            "behavioral": [
                "Tell me about a major network migration project you planned and led. How did you minimize service downtime?",
                "Describe a time you had to make a tough architectural decision that involved budget vs. performance trade-offs.",
                "How do you foster collaboration between network operations, engineering, and security teams?"
            ],
            "hr": [
                "What is your strategy for leading telecom infrastructure digital transformation initiatives?",
                "How do you manage relationships with vendors and carriers to ensure service level agreement (SLA) compliance?",
                "What is your vision for 6G networks and the integration of AI in network self-optimization?"
            ]
        }
    },
    "electronics": {
        "junior": {
            "technical": [
                "What is the difference between analog and digital signals? Give examples of circuits that process each.",
                "Explain Ohm's Law and Kirchhoff's Laws (KCL, KVL). How do you apply them to analyze a simple circuit?",
                "What is an Operational Amplifier (Op-Amp)? Describe the basic inverting and non-inverting amplifier configurations.",
                "Explain the difference between a microcontroller and a microprocessor. When would you use each?",
                "What are decoupling capacitors, and why are they placed close to IC power pins?"
            ],
            "behavioral": [
                "Describe a time when a circuit you built on a breadboard did not work. How did you debug it?",
                "Tell me about a hardware project you worked on. What component choices did you make, and why?",
                "How do you ensure safety standards when working with high voltage or sensitive electronic components?"
            ],
            "hr": [
                "Why do you want to work as an hardware/electronics engineer?",
                "What field of electronics (e.g., analog, digital, embedded, RF) interests you the most, and why?",
                "How do you handle technical challenges that require hands-on lab experimentation?"
            ]
        },
        "mid": {
            "technical": [
                "Explain the difference between BJT and MOSFET transistors. How do they differ in terms of control and input impedance?",
                "Describe the process of designing a multilayer PCB. What are the key considerations for signal integrity and EMI?",
                "Explain how SPI, I2C, and UART protocols work. Compare them in terms of speed, line count, and topology.",
                "What is a buck-boost converter? Explain its operating principle and how it regulates output voltage.",
                "Describe the difference between synchronous and asynchronous sequential circuits. What is setup and hold time?"
            ],
            "behavioral": [
                "Tell me about a time you found a design flaw late in the PCB prototyping stage. How did you address it?",
                "Describe a project where you had to collaborate closely with mechanical or software engineers.",
                "Explain how you handled a situation where a key component in your design went out of stock or was discontinued."
            ],
            "hr": [
                "How do you balance design perfection with manufacturing cost and timelines?",
                "What is your process for reviewing and double-checking circuit schematics to prevent mistakes?",
                "Why are you interested in our company's product line (e.g., consumer electronics, automotive, IoT)?"
            ]
        },
        "senior": {
            "technical": [
                "Explain how you design an embedded system for ultra-low power consumption (nano-amps sleep currents).",
                "Describe signal integrity challenges in high-speed digital designs (e.g., DDR4, PCIe). How do you design impedance matching?",
                "How do you design a robust electromagnetic compatibility (EMC) filter for an automotive electronics product?",
                "Explain the architecture of an FPGA. How does routing work, and how do you optimize timing closure in RTL code?",
                "Design a analog front-end for a highly noisy sensor signal. Address filtering, amplification, and ADC resolution."
            ],
            "behavioral": [
                "Tell me about a time you led a product through formal regulatory compliance testing (FCC, CE, UL). What hurdles did you face?",
                "Describe a major hardware architecture design you led. What were the key trade-offs and how did you resolve them?",
                "How do you manage engineering resources and timeline estimations for complex hardware validation cycles?"
            ],
            "hr": [
                "What is your philosophy on design for manufacturability (DFM) and design for test (DFT)?",
                "How do you keep your hardware engineering team motivated when product cycles take months or years?",
                "What do you believe is the next big wave in semiconductor or hardware systems engineering?"
            ]
        }
    }
}

# Add a default mapping to handle lowercase / alternate strings
DEFAULT_QUESTIONS["software engineer"] = DEFAULT_QUESTIONS["software engineering"]
DEFAULT_QUESTIONS["data scientist"] = DEFAULT_QUESTIONS["data science"]
DEFAULT_QUESTIONS["telecom engineer"] = DEFAULT_QUESTIONS["telecom"]
DEFAULT_QUESTIONS["electronics engineer"] = DEFAULT_QUESTIONS["electronics"]

async def generate_question(
    job_role: str,
    experience_level: str,
    category: str,
    question_index: int,
    previous_questions: List[str],
    resume_text: Optional[str] = None,
    api_key: Optional[str] = None,
    last_response: Optional[str] = None
) -> Dict[str, str]:
    """
    Generates a question based on role, level, category, and context.
    If an API key is provided, calls the Gemini API to adapt the question to the candidate.
    Otherwise, falls back to the static question bank.
    """
    role_key = job_role.lower().strip()
    level_key = experience_level.lower().strip()
    cat_key = category.lower().strip()

    # Normalize role keys
    if "software" in role_key:
        role_key = "software engineering"
    elif "data" in role_key:
        role_key = "data science"
    elif "telecom" in role_key:
        role_key = "telecom"
    elif "electronics" in role_key:
        role_key = "electronics"
    else:
        role_key = "software engineering"  # Default fallback

    # Normalize level keys
    if "junior" in level_key or "entry" in level_key:
        level_key = "junior"
    elif "senior" in level_key or "lead" in level_key:
        level_key = "senior"
    else:
        level_key = "mid"

    # Normalize category keys
    if "tech" in cat_key:
        cat_key = "technical"
    elif "behav" in cat_key:
        cat_key = "behavioral"
    else:
        cat_key = "hr"

    if api_key:
        try:
            return await generate_question_gemini(
                api_key=api_key,
                job_role=job_role,
                experience_level=experience_level,
                category=cat_key,
                question_index=question_index,
                previous_questions=previous_questions,
                resume_text=resume_text,
                last_response=last_response
            )
        except Exception as e:
            print(f"Error calling Gemini, falling back to static bank: {e}")
            # fall through to offline generation

    return generate_question_offline(role_key, level_key, cat_key, previous_questions)

def generate_question_offline(
    role_key: str,
    level_key: str,
    cat_key: str,
    previous_questions: List[str]
) -> Dict[str, str]:
    """Selects an unused question from the predefined bank, or a random fallback."""
    questions_pool = DEFAULT_QUESTIONS.get(role_key, DEFAULT_QUESTIONS["software engineering"])\
                                     .get(level_key, {})\
                                     .get(cat_key, [])
    
    if not questions_pool:
        questions_pool = DEFAULT_QUESTIONS["software engineering"]["mid"]["technical"]

    # Filter out questions that have already been asked
    unused_questions = [q for q in questions_pool if q not in previous_questions]

    if unused_questions:
        selected = random.choice(unused_questions)
    else:
        # If all asked, just pick any random one
        selected = random.choice(questions_pool)

    return {
        "question_text": selected,
        "category": cat_key.capitalize(),
        "expected_answer": "This is offline mode. Evaluator will grade based on keyword presence, completeness, and structure."
    }

async def generate_question_gemini(
    api_key: str,
    job_role: str,
    experience_level: str,
    category: str,
    question_index: int,
    previous_questions: List[str],
    resume_text: Optional[str] = None,
    last_response: Optional[str] = None
) -> Dict[str, str]:
    """Generates a dynamic question using Gemini 1.5 Flash."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
    
    # Construct the instruction prompt
    system_instruction = (
        "You are an expert technical recruiter and AI interviewer. Your task is to generate the next interview question "
        "for a candidate. You must return your response STRICTLY as a JSON object with two keys: "
        "'question_text' (string) and 'category' (string: Technical, Behavioral, or HR). Do not wrap the JSON in Markdown ticks or add extra text."
    )
    
    context = (
        f"Job Role: {job_role}\n"
        f"Experience Level: {experience_level}\n"
        f"Target Category: {category.capitalize()}\n"
        f"Question Index: {question_index}\n"
    )
    
    if previous_questions:
        context += "Previously asked questions (do not repeat these or ask things too similar):\n"
        for idx, q in enumerate(previous_questions):
            context += f"- {q}\n"
            
    if resume_text:
        context += f"\nCandidate's Resume Text (ask questions related to their projects, skills, or experience if appropriate):\n{resume_text[:2000]}\n"
        
    if last_response and question_index > 1:
        context += (
            f"\nCandidate's response to the last question was: \"{last_response}\".\n"
            "If appropriate, make this next question an adaptive follow-up probing their depth on that response, "
            "otherwise continue to a new topic within the target category.\n"
        )
        
    prompt = (
        f"{system_instruction}\n\n"
        "CONTEXT:\n"
        f"{context}\n\n"
        "Generate a highly realistic, challenging, and professional interview question suitable for the role. "
        "Ensure the output is JSON in this format:\n"
        "{\n"
        "  \"question_text\": \"The generated question goes here...\",\n"
        "  \"category\": \"Technical\" (or \"Behavioral\" or \"HR\")\n"
        "}"
    )

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "responseMimeType": "application/json"
        }
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        
        # Extract the JSON text from the response
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
        
        return {
            "question_text": result.get("question_text", "Could you describe your experience with high-scale system designs?"),
            "category": result.get("category", category.capitalize()),
            "expected_answer": "Evaluated dynamically using Gemini API."
        }
