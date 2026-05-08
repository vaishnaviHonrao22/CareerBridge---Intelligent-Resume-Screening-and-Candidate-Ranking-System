import requests
import re
import json
import PyPDF2
import docx
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# API CONFIGURATION
CV_PARSER_PRO_API_URL = "https://api.cvparserpro.com/v1/parse"
CV_PARSER_PRO_API_KEY = os.getenv("GEMINI_API_KEY") # Shared key for demo

# AI CONFIGURATION (Loaded from .env)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Skills Dictionary with Synonyms
SKILLS_DICT = {
    "python": ["python", "py", "django", "flask", "pandas", "numpy"],
    "javascript": ["javascript", "js", "react", "node", "vue", "angular"],
    "java": ["java", "spring", "hibernate"],
    "sql": ["sql", "mysql", "postgresql", "sqlite", "oracle", "database"],
    "aws": ["aws", "amazon web services", "s3", "ec2", "lambda"],
    "machine learning": [
        "ml",
        "machine learning",
        "scikit-learn",
        "tensorflow",
        "pytorch",
    ],
    "html/css": ["html", "css", "bootstrap", "tailwind", "sass"],
    "c++": ["c++", "cpp"],
}


# =============================================
# 🤖 GEMINI AI HELPER FUNCTIONS
# =============================================
def _call_groq(prompt):
    """Call Groq Cloud API for ultra-fast inference."""
    if GROQ_API_KEY == "YOUR_GROQ_API_KEY_HERE":
        return None
    
    try:
        from groq import Groq
        client = Groq(api_key=GROQ_API_KEY)
        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama3-8b-8192", # Free tier model
        )
        return chat_completion.choices[0].message.content
    except Exception as e:
        print(f"Groq API Error: {e}")
        return None


def _call_ai(prompt):
    """Universal AI helper with multi-engine fallback (Groq -> Gemini)."""
    
    # 🚀 Priority 1: Groq (Ultra Fast)
    groq_resp = _call_groq(prompt)
    if groq_resp:
        return groq_resp
        
    # 🏠 Priority 2: Gemini (Robust)
    try:
        import google.generativeai as genai
        if GEMINI_API_KEY != "YOUR_GEMINI_API_KEY_HERE":
            genai.configure(api_key=GEMINI_API_KEY)
            models_to_try = ["gemini-flash-latest", "gemini-pro-latest", "gemini-pro"]
            
            for model_name in models_to_try:
                try:
                    model = genai.GenerativeModel(model_name)
                    response = model.generate_content(prompt)
                    if response and response.text:
                        return response.text
                except Exception:
                    continue
    except Exception as e:
        print(f"Gemini AI Config Error: {e}")
        
    return None


def ai_calculate_ats_score(resume_text):
    """Use Gemini AI to analyze resume and return ATS score + issues."""
    prompt = f"""You are a strict, professional ATS (Applicant Tracking System) resume analyzer.
Analyze the following resume text and provide a RIGOROUS ATS compatibility score.

Be STRICT and CRITICAL. Most average resumes should score between 30-60.
Only truly exceptional, well-formatted resumes with metrics, action verbs, and clear sections should score above 75.

Evaluate based on:
1. Section Headers (Experience, Education, Skills present?) - 15 points max
2. Action Verbs (developed, managed, led, optimized, etc.) - 20 points max
3. Quantifiable Metrics (%, $, numbers showing impact) - 20 points max
4. Skill Keywords density (at least 8-10 relevant skills) - 15 points max
5. Formatting (bullet points, clean layout, no tables) - 15 points max
6. Spelling & Grammar quality - 15 points max

RESUME TEXT:
\"\"\"
{resume_text[:3000]}
\"\"\"

Respond ONLY in this exact JSON format, nothing else:
{{"score": <integer 0-100>, "issues": ["issue 1", "issue 2", "issue 3"]}}
"""
    response = _call_ai(prompt)
    if response:
        try:
            cleaned = response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]
            data = json.loads(cleaned.strip())
            return int(data.get("score", 50)), data.get("issues", [])
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            print(f"Gemini parse error: {e}")
    return None, None


def ai_enhance_experience(experience_text, skills_list):
    """Use Gemini AI to rewrite experience bullets professionally."""
    skills_str = ", ".join(skills_list[:10]) if skills_list else "general skills"
    prompt = f"""You are a professional resume writer. Rewrite the following experience text into 6-8 powerful, ATS-optimized bullet points.

Rules:
- Each bullet MUST start with a strong action verb (Developed, Spearheaded, Optimized, Engineered, etc.)
- Include quantifiable metrics where possible (%, numbers, dollar amounts)
- Keep each bullet to 1-2 lines maximum
- DO NOT invent fake data - enhance what exists
- Relevant skills context: {skills_str}

ORIGINAL TEXT:
\"\"\"
{experience_text[:2000]}
\"\"\"

Respond ONLY as a JSON array of strings, nothing else:
["bullet 1", "bullet 2", "bullet 3"]
"""
    response = _call_ai(prompt)
    if response:
        try:
            cleaned = response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]
            bullets = json.loads(cleaned.strip())
            if isinstance(bullets, list) and len(bullets) > 0:
                return bullets[:8]
        except (json.JSONDecodeError, ValueError) as e:
            print(f"Gemini bullets parse error: {e}")
    return None


def ai_generate_summary(skills_list, experience_years, resume_text):
    """Use Gemini AI to generate a professional summary."""
    skills_str = ", ".join(skills_list[:8]) if skills_list else "various technologies"
    prompt = f"""Write a 2-3 sentence professional resume summary for an ATS-optimized resume.

Candidate info:
- Skills: {skills_str}
- Experience: {experience_years} years
- Resume excerpt: {resume_text[:500]}

Rules:
- Keep it concise (2-3 sentences max)
- Use professional language
- Mention key skills naturally
- DO NOT use first person (I, my, me)
- Start with a strong descriptor like "Results-driven" or "Detail-oriented"

Respond with ONLY the summary text, no quotes, no extra formatting.
"""
    response = _call_ai(prompt)
    if response:
        summary = response.strip().strip('"').strip("'")
        if len(summary) > 20:
            return summary
    return None


def parse_resume_with_api(file_path):
    """
    Step 2: Send resume to CVParserPro API.
    Returns structured JSON: {name, email, skills, experience, education, certifications}
    """
    try:
        with open(file_path, "rb") as f:
            files = {"resume": f}
            headers = {"X-API-KEY": CV_PARSER_PRO_API_KEY}
            response = requests.post(
                CV_PARSER_PRO_API_URL, files=files, headers=headers, timeout=10
            )

            if response.status_code == 200:
                return response.json()
    except Exception as e:
        print(f"API Error: {e}")

    # Fallback / Mock logic if API fails (using internal rule-based parser)
    text = extract_text(file_path)

    # Extract name: first non-empty line that looks like a name
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    name = lines[0] if lines else os.path.basename(file_path).split(".")[0].replace("_", " ").title()

    email_match = re.search(r"[\w\.\-\+]+@[\w\.\-]+\.\w+", text)
    email = email_match.group(0) if email_match else "not-found@resume.com"

    phone = extract_phone(text)

    skills = extract_skills(text)
    if isinstance(skills, list):
        skills = ", ".join(skills)

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "skills": skills,
        "experience": extract_section(
            text, ["experience", "employment", "work history"]
        ),
        "education": extract_education(text),
        "certifications": extract_section(text, ["certifications", "certificates"]),
        "raw_text": text,
    }


def extract_text(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    text = ""
    if ext == ".pdf":
        with open(file_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += page.extract_text() or ""
    elif ext == ".docx":
        doc = docx.Document(file_path)
        for para in doc.paragraphs:
            text += para.text + "\n"
    elif ext == ".txt":
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
    return text


def extract_phone(text):
    phone_pattern = (
        r"(\d{3}[-\.\s]??\d{3}[-\.\s]??\d{4}|\(\d{3}\)\s*\d{3}[-\.\s]??\d{4}|\d{10})"
    )
    match = re.search(phone_pattern, text)
    return match.group(0) if match else ""


def extract_skills(text):
    text = text.lower()
    found_skills = set()
    for skill, synonyms in SKILLS_DICT.items():
        for syn in synonyms:
            if re.search(r"\b" + re.escape(syn) + r"\b", text):
                found_skills.add(skill)
                break
    return list(found_skills)


def extract_education(text):
    edu_keywords = [
        "bachelor",
        "master",
        "phd",
        "degree",
        "university",
        "college",
        "b.tech",
        "m.tech",
        "bs",
        "ms",
    ]
    lines = text.split("\n")
    for line in lines:
        if any(keyword in line.lower() for keyword in edu_keywords):
            return line.strip()
    return "Not found"


def extract_experience_years(text):
    # Rough estimate based on years in text
    year_patterns = [r"(\d+)\+?\s*years?", r"(\d+)\s*years?\s*experience"]
    matches = []
    for p in year_patterns:
        matches.extend(re.findall(p, text.lower()))
    if matches:
        return float(max([int(m) for m in matches]))
    return 0.0


def calculate_rule_based_score(resume_obj, job_obj=None):
    """
    Skills -> 50%
    Experience -> 30%
    Education -> 20%
    Bonus for Certs/Projects
    """
    total_score = 0

    # 1. Skills (50%)
    if job_obj:
        req_skills = set(job_obj.skills_list)
        my_skills = set(resume_obj.skills_list)
        if req_skills:
            match_count = len(req_skills.intersection(my_skills))
            skill_score = (match_count / len(req_skills)) * 50
            total_score += skill_score
    else:
        # Fallback if no specific job
        total_score += min(len(resume_obj.skills_list) * 5, 50)

    # 2. Experience (30%)
    req_exp = job_obj.experience_required if job_obj else 2.0
    if resume_obj.experience_years >= req_exp:
        total_score += 30
    else:
        total_score += (
            (resume_obj.experience_years / req_exp) * 30 if req_exp > 0 else 30
        )

    # 3. Education (20%)
    edu_text = resume_obj.education.lower()
    if "phd" in edu_text or "doctor" in edu_text:
        total_score += 20
    elif "master" in edu_text or "ms" in edu_text or "m.tech" in edu_text:
        total_score += 18
    elif "bachelor" in edu_text or "bs" in edu_text or "b.tech" in edu_text:
        total_score += 15
    else:
        total_score += 10

    # Bonus
    if resume_obj.certifications_extracted:
        total_score += 5
    if resume_obj.projects_extracted:
        total_score += 5

    return min(total_score, 100)


def calculate_ats_score_and_issues(resume_obj):
    """Rigorous ATS Scoring Algorithm (Max 100)."""
    text = resume_obj.extracted_text
    
    # 🤖 AI FIRST: Try Gemini Analysis
    ai_score, ai_issues = ai_calculate_ats_score(text)
    if ai_score is not None:
        return ai_score, ai_issues

    # 🏠 FALLBACK: Local Rule-Based Logic
    score = 0
    issues = []
    text_lower = text.lower()
    
    # 1. Critical Sections (15 pts)
    essential = {
        "experience": ["experience", "employment", "work history"],
        "education": ["education", "academic"],
        "skills": ["skills", "technologies", "competencies"]
    }
    for section, keywords in essential.items():
        if any(kw in text_lower for kw in keywords):
            score += 5
        else:
            issues.append(f"CRITICAL: Missing '{section.title()}' header.")

    # 2. Action Verbs & Power Words (20 pts)
    power_words = ['developed', 'designed', 'implemented', 'managed', 'led', 'spearheaded', 'optimized', 'engineered', 'built']
    found_power = [w for w in power_words if w in text_lower]
    if len(found_power) >= 6:
        score += 20
    elif len(found_power) >= 3:
        score += 10
        issues.append("Low usage of strong action verbs.")
    else:
        issues.append("WEAK: Extremely few professional action verbs found.")

    # 3. Quantifiable Metrics (20 pts)
    metrics = re.findall(r'(\d+%|\$\d+|\d+\+)', text_lower)
    if len(metrics) >= 3:
        score += 20
    elif len(metrics) >= 1:
        score += 10
        issues.append("Lack of quantifiable achievements (metrics/numbers).")
    else:
        issues.append("CRITICAL: No metrics or data-driven results found.")

    # 4. Skill Density (15 pts)
    skills = resume_obj.skills_list
    if len(skills) >= 10:
        score += 15
    elif len(skills) >= 5:
        score += 7
        issues.append("Average skill density. Add more relevant keywords.")
    else:
        issues.append("WEAK: Very few technical skills detected.")

    # 5. Formatting & Layout (15 pts)
    if "•" in text_lower or "-" in text_lower or "*" in text_lower:
        score += 7
    else:
        issues.append("FORMAT: No bullet points detected.")
    
    if "\t" in text_lower or "    " in text_lower:
        issues.append("FORMAT: Complex layout/columns detected.")
    else:
        score += 8

    # 6. Spelling Check (15 pts)
    try:
        from spellchecker import SpellChecker
        spell = SpellChecker()
        # Clean text for spell check (only words)
        words = re.findall(r'\w+', text_lower)
        # Filter out common tech terms that might be flagged
        tech_whitelist = set(['python', 'django', 'javascript', 'react', 'node', 'aws', 'sql', 'html', 'css', 'git', 'api'])
        misspelled = spell.unknown([w for w in words if w not in tech_whitelist and len(w) > 3])
        
        if len(misspelled) == 0:
            score += 15
        elif len(misspelled) <= 3:
            score += 10
            issues.append(f"MINOR: Detected {len(misspelled)} possible spelling errors: {', '.join(list(misspelled)[:3])}")
        else:
            issues.append(f"CRITICAL: High number of spelling errors ({len(misspelled)}). This is unprofessional.")
    except Exception:
        score += 15 # Fallback if spellcheck fails

    # Ensure Professional Summary
    if not any(kw in text_lower for kw in ["summary", "objective", "profile"]):
        issues.append("Missing Professional Summary.")

    return int(min(score, 100)), issues


def get_skill_recommendations(my_skills, target_role=""):
    # Simulated recommendations based on role
    role_reqs = {
        "web developer": ["javascript", "react", "node", "aws"],
        "data scientist": ["python", "machine learning", "sql", "pandas"],
        "backend engineer": ["python", "django", "sql", "aws", "java"],
    }

    target = target_role.lower()
    best_match_role = "backend engineer"  # default
    for role, reqs in role_reqs.items():
        if role in target:
            best_match_role = role
            break

    reqs = role_reqs[best_match_role]
    missing = [r for r in reqs if r not in my_skills]

    # Calculate coverage
    coverage = (
        (len([r for r in reqs if r in my_skills]) / len(reqs)) * 100 if reqs else 0
    )

    return {"recommendations": missing, "skill_coverage": coverage}


def generate_ats_summary(skills_list, experience_years, resume_text):
    """Generate professional summary using AI or rule-based fallback."""
    # 🤖 AI FIRST
    ai_summary = ai_generate_summary(skills_list, experience_years, resume_text)
    if ai_summary:
        return ai_summary

    # 🏠 FALLBACK
    skills_str = ", ".join(skills_list[:5]) if skills_list else "various technologies"
    return f"Motivated candidate with skills in {skills_str} and experience in their professional field."


def extract_section(text, section_keywords):
    lines = text.split("\n")
    in_section = False
    section_text = []

    for line in lines:
        cleaned_line = line.strip().lower()

        # Check if we hit a heading (short line, often upper/title case)
        is_heading = bool(
            0 < len(cleaned_line) < 40 and
            (cleaned_line.isupper() or cleaned_line.istitle() or cleaned_line.endswith(":") or
             cleaned_line in ["experience", "education", "skills", "projects", "certifications"])
        )

        if is_heading:
            if any(kw in cleaned_line for kw in section_keywords):
                in_section = True
                continue
            elif in_section:
                break  # Reached the next section

        if in_section and line.strip():
            section_text.append(line.strip())

    return "\n".join(section_text)


PROFESSIONAL_MAP = {
    "worked on": "Developed",
    "made": "Designed and developed",
    "helped": "Collaborated with team to",
    "did": "Executed",
    "got": "Acquired",
    "used": "Leveraged",
    "showed": "Demonstrated",
    "led": "Spearheaded",
    "fixed": "Resolved",
    "improved": "Optimized",
}


def improve_english(text):
    """Strict rule-based word replacement."""
    improved = text
    for weak, strong in PROFESSIONAL_MAP.items():
        pattern = re.compile(r"\b" + re.escape(weak) + r"\b", re.IGNORECASE)
        improved = pattern.sub(strong, improved)
    return improved


def enhance_experience(experience_text, skills_list=[]):
    """Convert text into bullet points using AI or local rule-based fallback."""
    # 🤖 AI FIRST
    ai_bullets = ai_enhance_experience(experience_text, skills_list)
    if ai_bullets:
        return ai_bullets

    # 🏠 FALLBACK
    if not experience_text or len(experience_text.strip()) < 10:
        return [
            "Executed day-to-day responsibilities efficiently.",
            "Collaborated with team to achieve project goals.",
            "Delivered high-quality work consistently.",
        ]

    # Filter lines
    lines = []
    for line in experience_text.replace("\n", ".").split("."):
        line = line.strip()
        if len(line) < 10:
            continue
        
        # FILTER: Ignore lines that look like contact info
        if "@" in line and "." in line:
            continue # Email
        if re.search(r'\+?\d[\d -]{8,12}\d', line):
            continue # Phone
        if len(line.split()) < 3:
            continue # Too short (maybe a name)
        
        lines.append(line)

    enhanced = []
    for line in lines:
        line = line.lstrip("•").lstrip("-").lstrip("*").strip()
        line = improve_english(line)
        line = line[0].upper() + line[1:] if line else ""
        enhanced.append(line)

    return enhanced[:8]


def parse_education_details(edu_text):
    """Granular parsing of education text."""
    if not edu_text or len(edu_text) < 10:
        return {"degree": "Degree not found", "university": "", "year": "", "cgpa": ""}
    
    lines = [line.strip() for line in edu_text.split('\n') if line.strip()]
    details = {
        "degree": lines[0] if lines else "Higher Education",
        "university": lines[1] if len(lines) > 1 else "Institution not specified",
        "year": "",
        "cgpa": ""
    }
    
    # Simple regex-less extraction for year and cgpa from full text
    full_lower = edu_text.lower()
    
    # Try to find year (4 digits)
    import re
    years = re.findall(r'\b(20\d{2}|19\d{2})\b', edu_text)
    if years:
        details["year"] = years[-1]
        
    # Try to find CGPA or %
    cgpa_match = re.search(r'(cgpa|gpa|percentage|%)\s*[:\-]?\s*(\d+(\.\d+)?)', full_lower)
    if cgpa_match:
        details["cgpa"] = cgpa_match.group(2)
        if '%' in cgpa_match.group(0):
            details["cgpa"] += "%"

    return details

def generate_ats_context(resume):
    """Generates context dictionary for ATS resume template."""
    skills_list = resume.skills_list
    raw_text = resume.extracted_text

    # Generate summary strictly from extracted data
    summary = generate_ats_summary(skills_list, resume.experience_years, raw_text)

    # Extract sections
    exp_raw = extract_section(raw_text, ["experience", "employment", "work history"])
    proj_raw = extract_section(raw_text, ["projects", "academic projects"])
    cert_raw = extract_section(raw_text, ["certifications", "certificates"])

    # Improved Fallback: Don't just take the start of the resume
    if len(exp_raw) < 30:
        # If experience section not found by headers, try to find it after the summary
        summary_idx = raw_text.lower().find("summary")
        if summary_idx != -1:
            exp_raw = raw_text[summary_idx + 50:summary_idx + 1000]
        else:
            # Last resort: take middle of resume to avoid headers
            mid = len(raw_text) // 3
            exp_raw = raw_text[mid:mid + 800]

    experience_bullets = enhance_experience(exp_raw, skills_list)

    # Enhanced Projects
    project_items = []
    if proj_raw:
        lines = [line.strip() for line in proj_raw.split('\n') if len(line.strip()) > 10]
        for line in lines[:5]:
            # Simple improvement: assume first few words are title
            words = line.split()
            title = " ".join(words[:3])
            desc = " ".join(words[3:])
            if not desc:
                desc = line
            project_items.append({
                "title": title,
                "description": desc,
                "tech": ", ".join([s for s in skills_list if s.lower() in line.lower()][:3])
            })
    
    # Certifications
    certifications = []
    if cert_raw:
        certifications = [c.strip().lstrip("•-*") for c in cert_raw.split("\n") if len(c.strip()) > 5]

    # Education Details
    edu_details = parse_education_details(resume.education)

    return {
        "name": resume.name,
        "email": resume.email,
        "phone": resume.phone,
        "summary": summary,
        "skills": skills_list,
        "experience_bullets": experience_bullets,
        "edu_details": edu_details,
        "projects": project_items,
        "certifications": certifications,
    }


# =============================================
# 🎙️ MOCK INTERVIEW CHATBOT
# =============================================
def ai_generate_interview_chat(resume_text, user_message, chat_history=[]):
    """
    Simulates a mock interview.
    Generates questions based on resume or answers user queries.
    """
    history_context = ""
    for msg in chat_history[-6:]:  # Keep last 3 turns
        role = "Candidate" if msg['role'] == 'user' else "Interviewer"
        history_context += f"{role}: {msg['content']}\n"

    prompt = f"""You are an expert technical recruiter and interviewer. 
You are conducting a mock interview for a candidate based on their resume.

RESUME CONTENT:
\"\"\"
{resume_text[:4000]}
\"\"\"

CURRENT CHAT HISTORY:
{history_context}

USER'S MESSAGE:
{user_message}

YOUR GOAL:
1. If the chat is just starting (no history), introduce yourself as the CareerBridge AI Interviewer and ask the first 2 technical or behavioral questions based on their resume. 
   - **IMPORTANT**: For every question you ask, you MUST also provide a "Sample Professional Answer" (hidden in a spoiler or clearly labeled) so the candidate can understand what a high-quality response looks like.
2. If the user answers a question:
   - Provide a brief, professional critique of their response.
   - **MANDATORY**: Provide a "Model Professional Answer" for that specific question.
   - Then, ask the NEXT question and include a sample answer for that new question as well.
3. If the user asks for an answer directly, provide a detailed, high-scoring professional answer with technical depth.
4. Keep the tone professional, encouraging, but challenging.
5. Focus on the technologies and experience mentioned in the resume.

Respond naturally as an interviewer. Do not use JSON. Use markdown for bolding/lists if needed. Ensure the "Model Answer" or "Sample Answer" is clearly labeled, highlighted with a background or bolding, and easy to distinguish.
"""
    return _call_ai(prompt) or "I'm sorry, I'm having trouble connecting to the interview engine. Please try again in a moment."
