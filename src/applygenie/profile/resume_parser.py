"""Resume text extraction, semantic section parsing, skill ontology mapping, and chronology analysis."""

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from applygenie.profile.schema import (
    CareerTrajectory,
    CategorizedSkill,
    ChronologyGap,
    Education,
    Experience,
    Location,
    ParsedResume,
    Project,
    SkillCategory,
    UserProfile,
    _parse_flexible_date,
)

logger = logging.getLogger(__name__)


# ============================================================================
# 1. Skill Ontology & Taxonomy Definitions
# ============================================================================

SKILL_ONTOLOGY: dict[str, dict[str, Any]] = {
    # Programming Languages
    "Python": {"category": SkillCategory.LANGUAGES, "aliases": ["python", "python3", "py"]},
    "JavaScript": {"category": SkillCategory.LANGUAGES, "aliases": ["javascript", "js", "ecmascript", "es6"]},
    "TypeScript": {"category": SkillCategory.LANGUAGES, "aliases": ["typescript", "ts"]},
    "Go": {"category": SkillCategory.LANGUAGES, "aliases": ["golang", "go language"]},
    "Rust": {"category": SkillCategory.LANGUAGES, "aliases": ["rust", "rustlang"]},
    "Java": {"category": SkillCategory.LANGUAGES, "aliases": ["java", "core java", "java8", "java11", "java17"]},
    "C++": {"category": SkillCategory.LANGUAGES, "aliases": ["c++", "cpp"]},
    "C#": {"category": SkillCategory.LANGUAGES, "aliases": ["c#", "csharp", "c-sharp"]},
    "C": {"category": SkillCategory.LANGUAGES, "aliases": ["c language"]},
    "Ruby": {"category": SkillCategory.LANGUAGES, "aliases": ["ruby"]},
    "PHP": {"category": SkillCategory.LANGUAGES, "aliases": ["php", "php8"]},
    "Swift": {"category": SkillCategory.LANGUAGES, "aliases": ["swift", "swiftui"]},
    "Kotlin": {"category": SkillCategory.LANGUAGES, "aliases": ["kotlin"]},
    "Scala": {"category": SkillCategory.LANGUAGES, "aliases": ["scala"]},
    "SQL": {"category": SkillCategory.LANGUAGES, "aliases": ["sql", "structured query language", "t-sql", "pl/sql"]},
    "R": {"category": SkillCategory.LANGUAGES, "aliases": ["r language", "r-project"]},
    "Bash": {"category": SkillCategory.LANGUAGES, "aliases": ["bash", "shell scripting", "sh", "zsh", "powershell"]},
    "Dart": {"category": SkillCategory.LANGUAGES, "aliases": ["dart"]},
    "HTML5": {"category": SkillCategory.LANGUAGES, "aliases": ["html", "html5"]},
    "CSS3": {"category": SkillCategory.LANGUAGES, "aliases": ["css", "css3"]},

    # Frameworks & Libraries
    "React": {"category": SkillCategory.FRAMEWORKS, "aliases": ["react", "reactjs", "react.js"]},
    "Next.js": {"category": SkillCategory.FRAMEWORKS, "aliases": ["next.js", "nextjs", "next"]},
    "Vue.js": {"category": SkillCategory.FRAMEWORKS, "aliases": ["vue", "vuejs", "vue.js", "vue3"]},
    "Angular": {"category": SkillCategory.FRAMEWORKS, "aliases": ["angular", "angularjs", "angular 2+"]},
    "Svelte": {"category": SkillCategory.FRAMEWORKS, "aliases": ["svelte", "sveltekit"]},
    "Node.js": {"category": SkillCategory.FRAMEWORKS, "aliases": ["node.js", "nodejs", "node"]},
    "Express.js": {"category": SkillCategory.FRAMEWORKS, "aliases": ["express", "express.js", "expressjs"]},
    "NestJS": {"category": SkillCategory.FRAMEWORKS, "aliases": ["nestjs", "nest.js"]},
    "FastAPI": {"category": SkillCategory.FRAMEWORKS, "aliases": ["fastapi", "fast-api"]},
    "Django": {"category": SkillCategory.FRAMEWORKS, "aliases": ["django", "django rest framework", "drf"]},
    "Flask": {"category": SkillCategory.FRAMEWORKS, "aliases": ["flask"]},
    "Spring Boot": {"category": SkillCategory.FRAMEWORKS, "aliases": ["spring boot", "springboot", "spring framework"]},
    ".NET": {"category": SkillCategory.FRAMEWORKS, "aliases": [".net", "dotnet", ".net core", "asp.net"]},
    "Ruby on Rails": {"category": SkillCategory.FRAMEWORKS, "aliases": ["rails", "ruby on rails"]},
    "GraphQL": {"category": SkillCategory.FRAMEWORKS, "aliases": ["graphql", "apollo graphql"]},
    "REST APIs": {"category": SkillCategory.FRAMEWORKS, "aliases": ["rest", "restful", "rest api", "rest apis"]},
    "gRPC": {"category": SkillCategory.FRAMEWORKS, "aliases": ["grpc", "protobuf", "protocol buffers"]},
    "TailwindCSS": {"category": SkillCategory.FRAMEWORKS, "aliases": ["tailwind", "tailwindcss", "tailwind-css"]},
    "Redux": {"category": SkillCategory.FRAMEWORKS, "aliases": ["redux", "redux toolkit", "rtk"]},

    # Databases & Storage
    "PostgreSQL": {"category": SkillCategory.DATABASES, "aliases": ["postgres", "postgresql", "psql"]},
    "MySQL": {"category": SkillCategory.DATABASES, "aliases": ["mysql"]},
    "SQLite": {"category": SkillCategory.DATABASES, "aliases": ["sqlite", "sqlite3"]},
    "MongoDB": {"category": SkillCategory.DATABASES, "aliases": ["mongo", "mongodb"]},
    "Redis": {"category": SkillCategory.DATABASES, "aliases": ["redis"]},
    "Cassandra": {"category": SkillCategory.DATABASES, "aliases": ["cassandra", "apache cassandra"]},
    "DynamoDB": {"category": SkillCategory.DATABASES, "aliases": ["dynamodb", "dynamo db"]},
    "Elasticsearch": {"category": SkillCategory.DATABASES, "aliases": ["elasticsearch", "elastic search", "opensearch"]},
    "Snowflake": {"category": SkillCategory.DATABASES, "aliases": ["snowflake", "snowflake db"]},
    "BigQuery": {"category": SkillCategory.DATABASES, "aliases": ["bigquery", "google bigquery"]},
    "Neo4j": {"category": SkillCategory.DATABASES, "aliases": ["neo4j", "graph database"]},
    "Supabase": {"category": SkillCategory.DATABASES, "aliases": ["supabase"]},
    "Firebase": {"category": SkillCategory.DATABASES, "aliases": ["firebase", "firestore"]},

    # Cloud & DevOps
    "AWS": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["aws", "amazon web services", "ec2", "s3", "lambda", "ecs", "eks"]},
    "Azure": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["azure", "microsoft azure", "azure devops"]},
    "GCP": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["gcp", "google cloud", "google cloud platform"]},
    "Docker": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["docker", "containerization", "containers"]},
    "Kubernetes": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["kubernetes", "k8s"]},
    "Terraform": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["terraform", "tf", "infrastructure as code", "iac"]},
    "Ansible": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["ansible"]},
    "CI/CD": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["ci/cd", "ci-cd", "continuous integration", "continuous deployment"]},
    "GitHub Actions": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["github actions", "gh actions"]},
    "GitLab CI": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["gitlab ci", "gitlab-ci"]},
    "Jenkins": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["jenkins"]},
    "Linux": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["linux", "ubuntu", "debian", "centos", "redhat"]},
    "Nginx": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["nginx", "reverse proxy"]},
    "Kafka": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["kafka", "apache kafka"]},
    "RabbitMQ": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["rabbitmq", "amqp"]},
    "Prometheus": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["prometheus"]},
    "Grafana": {"category": SkillCategory.CLOUD_DEVOPS, "aliases": ["grafana"]},

    # AI, ML & Data Science
    "PyTorch": {"category": SkillCategory.AI_ML, "aliases": ["pytorch", "torch"]},
    "TensorFlow": {"category": SkillCategory.AI_ML, "aliases": ["tensorflow", "tf", "keras"]},
    "Scikit-Learn": {"category": SkillCategory.AI_ML, "aliases": ["scikit-learn", "scikitlearn", "sklearn"]},
    "Pandas": {"category": SkillCategory.AI_ML, "aliases": ["pandas"]},
    "NumPy": {"category": SkillCategory.AI_ML, "aliases": ["numpy"]},
    "OpenCV": {"category": SkillCategory.AI_ML, "aliases": ["opencv", "cv2"]},
    "Hugging Face": {"category": SkillCategory.AI_ML, "aliases": ["hugging face", "huggingface", "transformers"]},
    "LangChain": {"category": SkillCategory.AI_ML, "aliases": ["langchain"]},
    "LlamaIndex": {"category": SkillCategory.AI_ML, "aliases": ["llamaindex", "llama index"]},
    "LLM": {"category": SkillCategory.AI_ML, "aliases": ["llm", "llms", "large language models", "prompt engineering"]},
    "RAG": {"category": SkillCategory.AI_ML, "aliases": ["rag", "retrieval augmented generation", "vector db", "embeddings"]},
    "NLP": {"category": SkillCategory.AI_ML, "aliases": ["nlp", "natural language processing", "spacy", "nltk"]},
    "Computer Vision": {"category": SkillCategory.AI_ML, "aliases": ["computer vision", "object detection", "yolo"]},
    "Deep Learning": {"category": SkillCategory.AI_ML, "aliases": ["deep learning", "neural networks", "cnn", "rnn", "lstm"]},
    "Machine Learning": {"category": SkillCategory.AI_ML, "aliases": ["machine learning", "ml", "supervised learning", "unsupervised learning"]},

    # Testing & QA
    "Pytest": {"category": SkillCategory.TESTING_TOOLS, "aliases": ["pytest"]},
    "Jest": {"category": SkillCategory.TESTING_TOOLS, "aliases": ["jest"]},
    "Playwright": {"category": SkillCategory.TESTING_TOOLS, "aliases": ["playwright"]},
    "Cypress": {"category": SkillCategory.TESTING_TOOLS, "aliases": ["cypress"]},
    "Selenium": {"category": SkillCategory.TESTING_TOOLS, "aliases": ["selenium", "selenium webdriver"]},
    "Postman": {"category": SkillCategory.TESTING_TOOLS, "aliases": ["postman"]},
    "TDD": {"category": SkillCategory.TESTING_TOOLS, "aliases": ["tdd", "test-driven development"]},

    # Methodologies & Architecture
    "Git": {"category": SkillCategory.METHODOLOGIES, "aliases": ["git", "github", "gitlab", "version control"]},
    "Agile": {"category": SkillCategory.METHODOLOGIES, "aliases": ["agile", "scrum", "kanban", "sprints"]},
    "Microservices": {"category": SkillCategory.METHODOLOGIES, "aliases": ["microservices", "microservice architecture"]},
    "System Design": {"category": SkillCategory.METHODOLOGIES, "aliases": ["system design", "distributed systems", "high availability"]},
}

# Inverted index for fast lookup: alias_lowercase -> canonical_name
ALIAS_LOOKUP: dict[str, str] = {}
for canonical, meta in SKILL_ONTOLOGY.items():
    ALIAS_LOOKUP[canonical.lower()] = canonical
    for alias in meta.get("aliases", []):
        ALIAS_LOOKUP[alias.lower()] = canonical


# ============================================================================
# 2. Text Extraction (PDF, DOCX, TXT)
# ============================================================================

def extract_text_from_pdf(filepath: str | Path) -> str:
    """Extract text from PDF using available libraries: pdfplumber -> pypdf -> PyPDF2."""
    path = Path(filepath)
    if not path.exists():
        return f"Error: File not found {filepath}"

    # 1. Try pdfplumber
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            pages = [page.extract_text() for page in pdf.pages if page.extract_text()]
            if pages:
                return "\n".join(pages)
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"pdfplumber extraction failed: {e}")

    # 2. Try modern pypdf
    try:
        import pypdf
        reader = pypdf.PdfReader(str(path))
        pages = [page.extract_text() for page in reader.pages if page.extract_text()]
        if pages:
            return "\n".join(pages)
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"pypdf extraction failed: {e}")

    # 3. Try legacy PyPDF2
    try:
        import PyPDF2
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            pages = [page.extract_text() for page in reader.pages if page.extract_text()]
            if pages:
                return "\n".join(pages)
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"PyPDF2 extraction failed: {e}")

    return "Error: Please install pypdf, pdfplumber or PyPDF2 (pip install pypdf pdfplumber PyPDF2)"


def extract_text_from_docx(filepath: str | Path) -> str:
    """Extract text from DOCX using python-docx."""
    path = Path(filepath)
    if not path.exists():
        return f"Error: File not found {filepath}"
    try:
        import docx
        doc = docx.Document(path)
        paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        return "\n".join(paragraphs)
    except ImportError:
        return "Error: Please install python-docx (pip install python-docx)"
    except Exception as e:
        return f"Error extracting DOCX: {e}"


def extract_resume_text(filepath: str | Path) -> str:
    """Auto-detect format and extract text from PDF, DOCX, or TXT."""
    path = Path(filepath)
    if not path.exists():
        return f"Error: File not found {filepath}"

    ext = path.suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(path)
    elif ext in (".docx", ".doc"):
        return extract_text_from_docx(path)
    elif ext in (".txt", ".md", ".json", ".text"):
        return path.read_text(encoding="utf-8", errors="ignore")
    else:
        return f"Error: Unsupported file format {ext}"


# ============================================================================
# 3. Semantic Section Extraction
# ============================================================================

SECTION_PATTERNS: dict[str, list[str]] = {
    "summary": [
        r"^summary\b",
        r"^professional\s+summary\b",
        r"^executive\s+summary\b",
        r"^profile\b",
        r"^career\s+objective\b",
        r"^about\s+me\b",
    ],
    "experience": [
        r"^experience\b",
        r"^work\s+experience\b",
        r"^professional\s+experience\b",
        r"^employment\s+history\b",
        r"^career\s+history\b",
        r"^work\s+history\b",
        r"^internships?\b",
    ],
    "education": [
        r"^education\b",
        r"^academic\s+background\b",
        r"^academic\s+qualifications?\b",
        r"^academic\s+credentials?\b",
        r"^degrees?\b",
    ],
    "skills": [
        r"^skills\b",
        r"^technical\s+skills\b",
        r"^core\s+competencies\b",
        r"^technologies\b",
        r"^tech\s+stack\b",
        r"^skills\s*&\s*tools\b",
        r"^proficiencies\b",
        r"^areas\s+of\s+expertise\b",
    ],
    "projects": [
        r"^projects\b",
        r"^personal\s+projects\b",
        r"^academic\s+projects\b",
        r"^key\s+projects\b",
        r"^selected\s+projects\b",
        r"^portfolio\s+projects\b",
    ],
    "certifications": [
        r"^certifications?\b",
        r"^certificates?\b",
        r"^licenses?\s*&\s*certifications?\b",
        r"^accreditations?\b",
    ],
    "languages": [
        r"^languages?\b",
        r"^language\s+proficiency\b",
        r"^spoken\s+languages?\b",
    ],
    "publications": [
        r"^publications?\b",
        r"^research\s+papers?\b",
        r"^patents?\b",
    ],
    "awards": [
        r"^awards?\b",
        r"^honors?\s*&\s*awards?\b",
        r"^achievements?\b",
    ],
}


def _classify_line_as_header(line: str) -> tuple[str | None, str]:
    """Check if a line matches a known section header pattern."""
    stripped = line.strip()
    if not stripped or len(stripped) > 60:
        return None, stripped

    # Remove markdown header tokens (#, ##, etc.) and trailing colons
    cleaned = re.sub(r"^#+\s*", "", stripped).strip()
    cleaned = re.sub(r"[:\-_=]+$", "", cleaned).strip()
    norm = cleaned.lower()

    for sec_type, patterns in SECTION_PATTERNS.items():
        for pat in patterns:
            if re.match(pat, norm, re.IGNORECASE):
                return sec_type, cleaned

    return None, stripped


def extract_sections(text: str) -> dict[str, str]:
    """Segment resume text into semantic sections.
    
    Returns a dictionary mapping section_type (e.g. 'contact', 'summary', 'experience', 'skills', etc.)
    to the text content of that section.
    """
    if not text:
        return {}

    lines = text.splitlines()
    sections: dict[str, list[str]] = {}
    current_sec = "contact"
    sections[current_sec] = []

    i = 0
    while i < len(lines):
        line = lines[i]
        sec_type, heading = _classify_line_as_header(line)
        # Keep inline skill subcategories (e.g. "Languages: Python, Go") inside the skills section
        if sec_type == "languages" and current_sec == "skills" and ":" in line:
            sec_type = None
        if sec_type:
            current_sec = sec_type
            if current_sec not in sections:
                sections[current_sec] = []
            # Skip underline line if immediately following header
            if i + 1 < len(lines) and re.match(r"^[=\-~]{3,}$", lines[i + 1].strip()):
                i += 2
                continue
            i += 1
            continue

        sections[current_sec].append(line)
        i += 1

    result = {}
    for sec, sec_lines in sections.items():
        joined = "\n".join(sec_lines).strip()
        if joined:
            result[sec] = joined

    return result


# ============================================================================
# 4. Contact & Demographic Extraction
# ============================================================================

def extract_contact_info(text: str) -> dict[str, Any]:
    """Extract candidate name, email, phone, location, and professional URLs."""
    info: dict[str, Any] = {
        "full_name": "",
        "first_name": "",
        "last_name": "",
        "email": None,
        "phone": None,
        "location": None,
        "linkedin_url": None,
        "github_url": None,
        "portfolio_url": None,
        "website_url": None,
    }

    # 1. Email extraction
    email_match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text)
    if email_match:
        info["email"] = email_match.group(0).strip()

    # 2. Phone extraction (international or standard phone formats)
    phone_match = re.search(
        r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}\b",
        text,
    )
    if phone_match:
        cand_phone = phone_match.group(0).strip()
        # Ensure it has at least 7 digits to prevent false positives like dates
        if sum(c.isdigit() for c in cand_phone) >= 7:
            info["phone"] = cand_phone

    # 3. URLs
    linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[\w\-]+/?", text, re.IGNORECASE)
    if linkedin_match:
        info["linkedin_url"] = linkedin_match.group(0)

    github_match = re.search(r"https?://(?:www\.)?github\.com/[\w\-]+/?", text, re.IGNORECASE)
    if github_match:
        info["github_url"] = github_match.group(0)

    # Portfolio / personal site
    portfolio_match = re.search(
        r"https?://(?:www\.)?(?!linkedin|github|twitter|x\.com|facebook|instagram)[\w\.\-]+(?:\.io|\.dev|\.me|\.app|\.com|\.org|\.ai)(?:/[\w\-]*)*",
        text,
        re.IGNORECASE,
    )
    if portfolio_match:
        info["portfolio_url"] = portfolio_match.group(0)

    # 4. Candidate name extraction
    # Candidate name is typically in the first few lines of text before contact details
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines[:6]:
        # Filter out common header words
        norm = line.lower()
        if any(skip in norm for skip in ["resume", "curriculum vitae", "cv", "page ", "@", "http", "phone"]):
            continue
        # A name usually has 2-4 words, starts with alphabetic characters, and no heavy punctuation
        words = line.split()
        if 1 <= len(words) <= 4 and all(re.match(r"^[A-Za-z\.\'-]+$", w) for w in words):
            info["full_name"] = line
            info["first_name"] = words[0]
            info["last_name"] = " ".join(words[1:]) if len(words) > 1 else ""
            break

    # 5. Location extraction heuristic (restricted to contact block / explicit labels)
    us_states = {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN",
        "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV",
        "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN",
        "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC",
    }
    contact_block = "\n".join(lines[:10])
    loc_match = re.search(
        r"(?:(?:Location|Address|Based in)\s*:\s*|\b)([A-Z][A-Za-z\.\s]{1,25}),\s*([A-Z]{2}|[A-Z][A-Za-z\s]{2,25})(?:,\s*([A-Za-z\s]{2,25}|\d{5,6}))?",
        contact_block,
    )
    if loc_match:
        city = loc_match.group(1).strip()
        state = loc_match.group(2).strip()
        explicit_country = loc_match.group(3).strip() if loc_match.group(3) else ""
        # Avoid matching tech skills lists in contact block
        if city.lower() not in ALIAS_LOOKUP and state.lower() not in ALIAS_LOOKUP:
            if explicit_country:
                country = explicit_country
            elif state.upper() in us_states:
                country = "USA"
            else:
                country = ""
            if len(city) < 30 and len(state) < 30 and country:
                info["location"] = Location(city=city, state=state, country=country)

    return info


# ============================================================================
# 5. Skill Ontology Mapping & Extraction
# ============================================================================

def extract_skills_with_ontology(text: str) -> dict[str, Any]:
    """Scan text against the skill ontology, mapping synonyms to canonical names."""
    if not text:
        return {"all_skills": [], "categorized": {}, "skill_details": []}

    found_skills: set[str] = set()
    categorized: dict[str, list[str]] = {cat.value: [] for cat in SkillCategory}
    skill_details: list[CategorizedSkill] = []

    text_lower = f" {text.lower()} "

    # Scan for skills
    for alias_low, canonical in ALIAS_LOOKUP.items():
        if canonical in found_skills:
            continue

        # Precision regex with boundary guards
        # Handle special characters like c++, c#, .net
        if alias_low in ("c++", "cpp"):
            pattern = r"(?:\b|\s)c\+\+(?:\b|\s)"
        elif alias_low in ("c#", "csharp"):
            pattern = r"(?:\b|\s)c#(?:\b|\s)"
        elif alias_low in (".net", "dotnet"):
            pattern = r"(?:\b|\s)\.net(?:\b|\s)"
        elif alias_low in ("r", "c", "go"):
            pattern = rf"(?:\b|\s){re.escape(alias_low)}(?:\b|\s)"
        elif "/" in alias_low or "-" in alias_low or "." in alias_low:
            pattern = rf"(?:^|\s|\b){re.escape(alias_low)}(?:$|\s|\b)"
        else:
            pattern = rf"\b{re.escape(alias_low)}\b"

        if re.search(pattern, text_lower):
            found_skills.add(canonical)
            meta = SKILL_ONTOLOGY.get(canonical, {})
            cat = meta.get("category", SkillCategory.OTHER)
            categorized[cat.value].append(canonical)
            skill_details.append(
                CategorizedSkill(
                    name=canonical,
                    category=cat,
                    aliases=meta.get("aliases", []),
                )
            )

    # Sort each category list
    sorted_all = sorted(found_skills)
    for cat in categorized:
        categorized[cat].sort()

    return {
        "all_skills": sorted_all,
        "categorized": categorized,
        "skill_details": skill_details,
    }


# ============================================================================
# 6. Experience & Chronology Extraction
# ============================================================================

DATE_RANGE_REGEX = re.compile(
    r"((?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|\d{1,2}/\d{4}|\d{4})(?:\s+\d{4})?)\s*(?:[\-–—]|to)\s*(?:Present|Current|Now|Ongoing|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?|\d{1,2}/\d{4}|\d{4})(?:\s+\d{4})?))",
    re.IGNORECASE,
)


def extract_experience_chronology(exp_text: str) -> list[Experience]:
    """Parse experience text into structured Experience entries with start/end dates and highlights."""
    if not exp_text:
        return []

    lines = exp_text.splitlines()
    entries: list[Experience] = []
    current_entry: dict[str, Any] | None = None
    prev_non_bullet_lines: list[str] = []

    for line in lines:
        line_str = line.strip()
        if not line_str:
            continue

        date_match = DATE_RANGE_REGEX.search(line_str)
        # Check if line looks like a role/company header with date, or date line alone
        if date_match:
            if current_entry:
                entries.append(_finalize_experience_entry(current_entry))

            date_str = date_match.group(1).strip()
            # Split date range
            split_parts = re.split(r"\s*(?:[\-–—]|to)\s*", date_str, flags=re.IGNORECASE)
            start_date = split_parts[0].strip() if len(split_parts) > 0 else ""
            end_date = split_parts[1].strip() if len(split_parts) > 1 else None

            # Remainder of line without the date
            remainder = line_str[:date_match.start()] + line_str[date_match.end():]
            remainder = remainder.strip(" |,-•*()")

            header_text = remainder
            if not header_text and prev_non_bullet_lines:
                header_text = prev_non_bullet_lines[-1]

            # Try to extract title and company (e.g. "Senior Backend Engineer at Stripe" or "Stripe | Senior Backend Engineer")
            title, company = _parse_title_and_company(header_text)

            current_entry = {
                "title": title or "Software Engineer",
                "company": company or "Organization",
                "start_date": start_date,
                "end_date": end_date,
                "description_lines": [],
                "highlights": [],
            }
            prev_non_bullet_lines = []
        else:
            if current_entry:
                # Check for bullet point
                if line_str.startswith(("-", "*", "•", "–", "—", ">")):
                    cleaned_bullet = line_str.lstrip("-*•–—> ").strip()
                    if cleaned_bullet:
                        current_entry["highlights"].append(cleaned_bullet)
                        current_entry["description_lines"].append(cleaned_bullet)
                else:
                    current_entry["description_lines"].append(line_str)
                    prev_non_bullet_lines.append(line_str)
            else:
                if not line_str.startswith(("-", "*", "•", "–", "—", ">")):
                    prev_non_bullet_lines.append(line_str)

    if current_entry:
        entries.append(_finalize_experience_entry(current_entry))

    # Sort descending by start date
    def _sort_key(exp: Experience) -> datetime:
        return _parse_flexible_date(exp.start_date) or datetime.min

    entries.sort(key=_sort_key, reverse=True)
    return entries


def _parse_title_and_company(text: str) -> tuple[str, str]:
    """Parse title and company from a single line."""
    if not text:
        return "", ""

    # Patterns like "Software Engineer at Acme Corp"
    at_match = re.search(r"^(.*?)\s+(?:at|@)\s+(.*)$", text, re.IGNORECASE)
    if at_match:
        return at_match.group(1).strip(), at_match.group(2).strip()

    # Patterns like "Acme Corp | Senior Developer" or "Senior Developer - Acme Corp"
    pipe_split = re.split(r"\s*[|·–—]\s*", text)
    if len(pipe_split) >= 2:
        return pipe_split[0].strip(), pipe_split[1].strip()

    return text.strip(), ""


def _finalize_experience_entry(data: dict[str, Any]) -> Experience:
    """Build an Experience model instance from accumulated parsed data."""
    desc = "\n".join(data["description_lines"]).strip()
    # Check if internship
    title_norm = data["title"].lower()
    is_intern = any(term in title_norm for term in ["intern", "internship", "trainee", "fellow"])

    # Extract skills mentioned in description
    skills = extract_skills_with_ontology(desc)["all_skills"]

    return Experience(
        title=data["title"],
        company=data["company"],
        start_date=data["start_date"],
        end_date=data["end_date"],
        description=desc,
        skills_used=skills,
        highlights=data.get("highlights", []),
        is_internship=is_intern,
    )


def extract_career_trajectory(experiences: list[Experience]) -> CareerTrajectory:
    """Compute career trajectory, tenure, title progression, and gaps between roles."""
    if not experiences:
        return CareerTrajectory()

    # Sort chronological ascending (earliest to latest)
    def _exp_key(e: Experience) -> datetime:
        return _parse_flexible_date(e.start_date) or datetime.min

    sorted_asc = sorted(experiences, key=_exp_key)
    companies = {e.company.lower() for e in experiences if e.company}
    progression = [f"{e.title} @ {e.company}" for e in sorted_asc]

    # Pick active role first, otherwise most recent by end_date/start_date
    active_roles = [
        e for e in experiences
        if e.end_date is None or e.end_date.strip().lower() in ("", "present", "current", "now", "ongoing")
    ]
    if active_roles:
        latest = max(active_roles, key=_exp_key)
    else:
        latest = max(
            experiences,
            key=lambda e: _parse_flexible_date(e.end_date) or _parse_flexible_date(e.start_date) or datetime.min,
        )

    gaps: list[ChronologyGap] = []
    intervals: list[tuple[datetime, datetime]] = []

    for i in range(len(sorted_asc)):
        curr = sorted_asc[i]
        start_dt = _parse_flexible_date(curr.start_date)
        end_dt = _parse_flexible_date(curr.end_date) if curr.end_date else datetime.now()

        if start_dt and end_dt and end_dt >= start_dt:
            intervals.append((start_dt, end_dt))

        # Gap between current end and next start
        if i < len(sorted_asc) - 1:
            next_exp = sorted_asc[i + 1]
            next_start = _parse_flexible_date(next_exp.start_date)
            if end_dt and next_start:
                gap_months = (next_start.year - end_dt.year) * 12 + (next_start.month - end_dt.month)
                if gap_months > 3:  # Gaps longer than 3 months
                    gaps.append(
                        ChronologyGap(
                            start_date=curr.end_date or "",
                            end_date=next_exp.start_date,
                            duration_months=gap_months,
                            previous_company=curr.company,
                            next_company=next_exp.company,
                        )
                    )

    # Merge overlapping employment intervals so concurrent roles aren't double-counted
    merged_months = 0
    if intervals:
        intervals.sort(key=lambda pair: pair[0])
        merged: list[tuple[datetime, datetime]] = [intervals[0]]
        for s_dt, e_dt in intervals[1:]:
            prev_s, prev_e = merged[-1]
            if s_dt <= prev_e:
                merged[-1] = (prev_s, max(prev_e, e_dt))
            else:
                merged.append((s_dt, e_dt))
        for s_dt, e_dt in merged:
            dur = (e_dt.year - s_dt.year) * 12 + (e_dt.month - s_dt.month)
            if dur > 0:
                merged_months += dur

    total_years = round(merged_months / 12, 1)
    avg_tenure = round(merged_months / max(len(experiences), 1), 1)

    return CareerTrajectory(
        total_years=total_years,
        total_companies=len(companies),
        current_or_latest_role=latest.title,
        current_or_latest_company=latest.company,
        role_progression=progression,
        gaps=gaps,
        avg_tenure_months=avg_tenure,
    )


# ============================================================================
# 7. Project & Metric Highlight Extraction
# ============================================================================

METRIC_PATTERNS = [
    r"\b\d+(?:\.\d+)?%",                                          # 40%, 99.9%
    r"\$\d+(?:,\d+)*(?:\.\d+)?[KkMmBb]?",                          # $50K, $1.2M
    r"\b\d+(?:\.\d+)?[Xx]\b",                                      # 10x, 2.5x speedup
    r"\b\d+(?:\.\d+)?\s*(?:ms|seconds?|minutes?|hours?)\b",        # 120ms, 4 seconds
    r"\b\d+(?:[KkMmBb]|\+)?\s*(?:users?|developers?|requests?|queries|qps|rps|dau|mau)\b", # 100k users, 1.5k developers
]


def extract_metrics_from_text(text: str) -> list[str]:
    """Extract quantitative performance metrics and achievements from resume text."""
    if not text:
        return []

    lines = text.splitlines()
    metric_statements: list[str] = []

    for line in lines:
        cleaned = line.strip(" -*•–—>")
        if not cleaned:
            continue
        # Check if line contains measurable impact metrics
        if any(re.search(pat, cleaned, re.IGNORECASE) for pat in METRIC_PATTERNS):
            metric_statements.append(cleaned)

    return metric_statements


def extract_project_highlights(proj_text: str) -> list[Project]:
    """Parse projects section into Project models with tech stack and metrics."""
    if not proj_text:
        return []

    lines = proj_text.splitlines()
    projects: list[Project] = []
    current_proj: dict[str, Any] | None = None

    for line in lines:
        line_str = line.strip()
        if not line_str:
            continue

        # Look for project name header: e.g. "ApplyGenie | Python, Playwright" or "### ApplyGenie"
        is_bullet = line_str.startswith(("-", "*", "•", "–", "—", ">"))

        if not is_bullet and (line_str.startswith("#") or "|" in line_str or len(line_str) < 50):
            if current_proj:
                projects.append(_finalize_project(current_proj))

            # Split name and inline stack
            cleaned_header = re.sub(r"^#+\s*", "", line_str).strip()
            parts = re.split(r"\s*[|·–—]\s*", cleaned_header)
            name = parts[0].strip()
            inline_tech = parts[1].strip() if len(parts) > 1 else ""

            current_proj = {
                "name": name,
                "description_lines": [],
                "highlights": [],
                "inline_tech": inline_tech,
            }
        else:
            if current_proj:
                cleaned_line = line_str.lstrip("-*•–—> ").strip()
                current_proj["description_lines"].append(cleaned_line)
                if is_bullet:
                    current_proj["highlights"].append(cleaned_line)
            else:
                # Unparented first project
                current_proj = {
                    "name": line_str[:40],
                    "description_lines": [line_str],
                    "highlights": [],
                    "inline_tech": "",
                }

    if current_proj:
        projects.append(_finalize_project(current_proj))

    return projects


def _finalize_project(data: dict[str, Any]) -> Project:
    """Build a Project model from accumulated parsed project data."""
    desc = "\n".join(data["description_lines"]).strip()
    full_text = f"{data['name']} {data['inline_tech']} {desc}"

    # Extract skills/tech stack
    skills = extract_skills_with_ontology(full_text)["all_skills"]
    metrics = extract_metrics_from_text(desc)

    # URLs
    github_match = re.search(r"https?://github\.com/[\w\-]+/[\w\-]+", full_text)
    live_match = re.search(r"https?://[\w\.\-]+(?:\.io|\.app|\.dev|\.com)/[\w\-]*", full_text)

    return Project(
        name=data["name"],
        description=desc or data["name"],
        tech_stack=skills,
        highlights=data["highlights"],
        metrics=metrics,
        github_url=github_match.group(0) if github_match else None,
        url=live_match.group(0) if live_match else None,
    )


# ============================================================================
# 8. High-Level Master Parser
# ============================================================================

def extract_education_entries(edu_text: str) -> list[Education]:
    """Parse education section lines into Education models."""
    if not edu_text:
        return []
    entries: list[Education] = []
    lines = [ln.strip(" -*•–—") for ln in edu_text.splitlines() if ln.strip()]
    degree_pat = re.compile(
        r"\b(b\.?s\.?|b\.?a\.?|b\.?tech|b\.?e\.?|m\.?s\.?|m\.?a\.?|m\.?tech|mba|ph\.?d|bachelor(?:'s)?|master(?:'s)?|doctorate|associate)\b",
        re.IGNORECASE,
    )
    year_pat = re.compile(r"\b((?:19|20)\d{2})\b")
    gpa_pat = re.compile(r"gpa\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:/\s*(\d+(?:\.\d+)?))?", re.IGNORECASE)

    i = 0
    while i < len(lines):
        line = lines[i]
        deg_m = degree_pat.search(line)
        if deg_m:
            degree = line
            field_of_study = "Computer Science"
            if " in " in line:
                parts = line.split(" in ", 1)
                degree = parts[0].strip(" ,|-")
                field_of_study = re.split(r"\s*[|\-–]\s*|\s+\b(?:at|from)\b\s+", parts[1], maxsplit=1)[0].strip()

            block_lines = [line]
            for j in range(i + 1, min(i + 4, len(lines))):
                if degree_pat.search(lines[j]):
                    break
                block_lines.append(lines[j])
            block = " ".join(block_lines)

            university = "Unknown University"
            for candidate_ln in block_lines[1:]:
                if not year_pat.search(candidate_ln) and not gpa_pat.search(candidate_ln):
                    university = candidate_ln
                    break
                if any(k in candidate_ln.lower() for k in ("university", "institute", "college", "school", "academy")):
                    university = re.split(r"\s*[|\-–]\s*", candidate_ln)[0].strip()
                    break

            years = [int(y) for y in year_pat.findall(block)]
            grad_year = max(years) if years else datetime.now().year
            gpa_val: float | None = None
            gpa_scale = 10.0
            gpa_m = gpa_pat.search(block)
            if gpa_m:
                gpa_val = float(gpa_m.group(1))
                gpa_scale = float(gpa_m.group(2)) if gpa_m.group(2) else (4.0 if gpa_val <= 4.0 else 10.0)

            entries.append(
                Education(
                    degree=degree,
                    field_of_study=field_of_study,
                    university=university,
                    graduation_year=grad_year,
                    gpa=gpa_val,
                    gpa_scale=gpa_scale,
                )
            )
            i += len(block_lines)
        else:
            i += 1
    return entries


def parse_resume_text(text: str) -> ParsedResume:
    """Master resume parser: parses raw text into a rich ParsedResume model."""
    sections = extract_sections(text)
    contact = extract_contact_info(text)

    # Extract skills from full resume text (covers skills, summary, experience, and projects)
    skills_sec_text = sections.get("skills", "")
    exp_text = sections.get("experience", "")
    proj_text = sections.get("projects", "")
    summary_text = sections.get("summary", "")
    combined_skills_text = "\n".join(part for part in (skills_sec_text, summary_text, exp_text, proj_text) if part).strip()
    ontology_result = extract_skills_with_ontology(combined_skills_text or text)

    # Experience
    experiences = extract_experience_chronology(exp_text)
    trajectory = extract_career_trajectory(experiences) if experiences else None

    # Education
    edu_text = sections.get("education", "")
    education = extract_education_entries(edu_text)

    # Projects
    projects = extract_project_highlights(proj_text)

    # Metrics
    metrics = extract_metrics_from_text(text)

    # Summary
    summary = sections.get("summary")

    return ParsedResume(
        full_name=contact["full_name"],
        first_name=contact["first_name"],
        last_name=contact["last_name"],
        email=contact["email"],
        phone=contact["phone"],
        location=contact["location"],
        linkedin_url=contact["linkedin_url"],
        github_url=contact["github_url"],
        portfolio_url=contact["portfolio_url"],
        summary=summary,
        skills=ontology_result["all_skills"],
        categorized_skills=ontology_result["categorized"],
        experiences=experiences,
        projects=projects,
        education=education,
        sections=sections,
        trajectory=trajectory,
        extracted_metrics=metrics,
    )


def parse_resume_file(filepath: str | Path) -> ParsedResume:
    """Extract and parse resume file (PDF, DOCX, TXT)."""
    text = extract_resume_text(filepath)
    if text.startswith("Error:"):
        raise ValueError(text)
    return parse_resume_text(text)


def parse_resume_to_profile(filepath_or_text: str | Path) -> UserProfile:
    """Parse resume and convert into an ApplyGenie UserProfile instance."""
    path = Path(str(filepath_or_text))
    if path.exists() and path.is_file():
        parsed = parse_resume_file(path)
    else:
        parsed = parse_resume_text(str(filepath_or_text))
    return parsed.to_user_profile()
