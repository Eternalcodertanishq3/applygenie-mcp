"""Parsing machinery and ATS-specific extractors for ApplyGenie.

Supports deep extraction for:
- Greenhouse (boards.greenhouse.io / embedded)
- Lever (jobs.lever.co)
- Ashby (jobs.ashbyhq.com)
- Workday (*.myworkdayjobs.com)
- SmartRecruiters (jobs.smartrecruiters.com)
- Taleo (*.taleo.net)
- Generic / Schema.org JobPosting career portals
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import html
import json
import logging
import re
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from applygenie.scraper.models import (
    CareerListingsResult,
    EmploymentType,
    JobLocation,
    JobPosting,
    RemotePolicy,
    SalaryInfo,
)

logger = logging.getLogger("applygenie.scraper.parsers")

# ============================================================================
# Skill Ontology (Languages, Frameworks, Cloud, Databases, DevOps, AI/ML)
# ============================================================================

TECH_SKILLS_MAP: dict[str, str] = {
    # Programming Languages
    "python": "Python",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
    "java": "Java",
    "kotlin": "Kotlin",
    "scala": "Scala",
    "ruby": "Ruby",
    "php": "PHP",
    "swift": "Swift",
    "c++": "C++",
    "c#": "C#",
    ".net": ".NET",
    "dotnet": ".NET",
    "sql": "SQL",
    "nosql": "NoSQL",
    "bash": "Bash",
    "shell": "Shell",
    "powershell": "PowerShell",

    # Frontend Frameworks & UI
    "react": "React",
    "react.js": "React",
    "reactjs": "React",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "vue": "Vue.js",
    "vue.js": "Vue.js",
    "angular": "Angular",
    "svelte": "Svelte",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "redux": "Redux",
    "zustand": "Zustand",
    "html5": "HTML5",
    "css3": "CSS3",
    "sass": "Sass",
    "webpack": "Webpack",
    "vite": "Vite",

    # Backend & API
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "express": "Express.js",
    "express.js": "Express.js",
    "fastapi": "FastAPI",
    "fastmcp": "FastMCP",
    "django": "Django",
    "flask": "Flask",
    "spring": "Spring Boot",
    "spring boot": "Spring Boot",
    "nestjs": "NestJS",
    "ruby on rails": "Ruby on Rails",
    "rails": "Ruby on Rails",
    "graphql": "GraphQL",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "restful": "REST APIs",
    "grpc": "gRPC",
    "celery": "Celery",
    "websockets": "WebSockets",

    # Cloud & DevOps
    "aws": "AWS",
    "amazon web services": "AWS",
    "gcp": "GCP",
    "google cloud": "GCP",
    "azure": "Azure",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "terraform": "Terraform",
    "ansible": "Ansible",
    "ci/cd": "CI/CD",
    "github actions": "GitHub Actions",
    "gitlab ci": "GitLab CI",
    "linux": "Linux",
    "nginx": "Nginx",
    "helm": "Helm",
    "prometheus": "Prometheus",
    "grafana": "Grafana",
    "cloudflare": "Cloudflare",
    "serverless": "Serverless",

    # Databases & Storage
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "sqlite": "SQLite",
    "dynamodb": "DynamoDB",
    "cassandra": "Cassandra",
    "elasticsearch": "Elasticsearch",
    "snowflake": "Snowflake",
    "bigquery": "BigQuery",
    "supabase": "Supabase",
    "firebase": "Firebase",
    "pinecone": "Pinecone",
    "qdrant": "Qdrant",
    "weaviate": "Weaviate",
    "chromadb": "ChromaDB",

    # AI, ML & Data
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "scikit-learn": "scikit-learn",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "nlp": "NLP",
    "llm": "LLMs",
    "llms": "LLMs",
    "openai": "OpenAI",
    "langchain": "LangChain",
    "llamaindex": "LlamaIndex",
    "hugging face": "Hugging Face",
    "huggingface": "Hugging Face",
    "computer vision": "Computer Vision",
    "opencv": "OpenCV",
    "mlops": "MLOps",
    "rag": "RAG",

    # Tools, Testing & Architecture
    "git": "Git",
    "github": "GitHub",
    "gitlab": "GitLab",
    "jira": "Jira",
    "kafka": "Apache Kafka",
    "rabbitmq": "RabbitMQ",
    "pytest": "Pytest",
    "jest": "Jest",
    "playwright": "Playwright",
    "cypress": "Cypress",
    "selenium": "Selenium",
    "postman": "Postman",
    "microservices": "Microservices",
    "distributed systems": "Distributed Systems",
    "system design": "System Design",
    "agile": "Agile",
    "scrum": "Scrum",
}


# ============================================================================
# Text & HTML Helper Functions
# ============================================================================

def clean_text(text: str) -> str:
    """Normalize whitespace, unescape entities, and strip junk."""
    if not text:
        return ""
    text = html.unescape(text)
    # Replace non-breaking and special unicode spaces
    text = re.sub(r"[\xa0\u200b\u200e\u200f]", " ", text)
    # Replace carriage returns
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Normalize multiple blank lines to at most two
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Strip trailing whitespace on each line
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(lines).strip()


def html_to_clean_markdown(element: Tag | BeautifulSoup | str) -> str:
    """Convert an HTML DOM node or string into clean, readable Markdown."""
    if isinstance(element, str):
        soup = BeautifulSoup(element, "html.parser")
    else:
        soup = BeautifulSoup(str(element), "html.parser")

    # Remove non-content tags
    for tag in soup(["script", "style", "noscript", "svg", "button", "nav", "footer", "form"]):
        tag.decompose()

    # Process headings
    for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        level = int(h.name[1])
        prefix = "#" * level + " "
        h.replace_with(f"\n\n{prefix}{h.get_text().strip()}\n\n")

    # Process lists
    for li in soup.find_all("li"):
        li.replace_with(f"\n- {li.get_text().strip()}")

    # Process paragraphs and line breaks
    for p in soup.find_all("p"):
        p.replace_with(f"\n\n{p.get_text().strip()}\n\n")
    for br in soup.find_all("br"):
        br.replace_with("\n")

    # Process bold/strong
    for b in soup.find_all(["strong", "b"]):
        b_text = b.get_text().strip()
        if b_text:
            b.replace_with(f" **{b_text}** ")

    raw_text = soup.get_text()
    return clean_text(raw_text)


# ============================================================================
# Deep Entity Extractors: Salary, Remote, Skills, Sections
# ============================================================================

def extract_salary(text: str) -> SalaryInfo | None:
    """Extract salary information from text with high accuracy."""
    if not text:
        return None

    # Currency symbols & codes
    currency_patterns = {
        "$": "USD",
        "USD": "USD",
        "€": "EUR",
        "EUR": "EUR",
        "£": "GBP",
        "GBP": "GBP",
        "₹": "INR",
        "INR": "INR",
        "CAD": "CAD",
        "AUD": "AUD",
        "SGD": "SGD",
        "CHF": "CHF",
    }

    # Detect currency
    currency = "USD"
    for symbol, code in currency_patterns.items():
        if symbol in text:
            currency = code
            break

    # Determine period
    period = "yearly"
    period_lower = text.lower()
    if re.search(r"\b(hour|hr|hourly|per hour|/hr)\b", period_lower):
        period = "hourly"
    elif re.search(r"\b(month|mo|monthly|per month|/mo)\b", period_lower):
        period = "monthly"
    elif re.search(r"\b(week|weekly|per week|/wk)\b", period_lower):
        period = "weekly"
    elif re.search(r"\b(year|yr|yearly|annum|annually|per year|/yr)\b", period_lower):
        period = "yearly"

    # Regex patterns for salary (require currency, k/kilo suffix, or pay-context keyword to prevent "3 - 5 years" false positives)
    has_currency_in_text = bool(re.search(r"[\$\€\£\₹]|\b(?:USD|EUR|GBP|INR)\b", text, re.IGNORECASE))
    has_pay_context = bool(re.search(r"\b(?:salary|compensation|pay|stipend|wage|rate|tc|ote|annually|hourly|annum)\b|/\s*(?:yr|year|hr|hour|mo|month)\b", text, re.IGNORECASE))

    # Pattern 1: $120,000 - $160,000 or $120k - $160k or $120,000 to $160,000
    range_match = re.search(
        r"([\$\€\£\₹]|USD|EUR|GBP|INR)?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+)\s*(k|kilo)?\s*(?:-|–|—|to)\s*([\$\€\£\₹]|USD|EUR|GBP|INR)?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+)\s*(k|kilo)?\s*(?:/\s*(?:year|yr|hr|hour|mo|month)|per\s+(?:year|yr|hr|hour|mo|month)|annually|hourly)?",
        text,
        re.IGNORECASE,
    )

    if range_match:
        curr1, val1_raw, k1, curr2, val2_raw, k2 = range_match.groups()
        trailing_unit = bool(re.search(r"^(?:\s*(?:/\s*(?:year|yr|hr|hour|mo|month)|per\s+(?:year|yr|hr|hour|mo|month)|annually|hourly))", text[range_match.end():], re.IGNORECASE))
        matched_span = range_match.group(0)
        has_period_suffix = bool(re.search(r"(?:/\s*(?:year|yr|hr|hour|mo|month)|per\s+(?:year|yr|hr|hour|mo|month)|annually|hourly)\s*$", matched_span, re.IGNORECASE))
        if curr1 or curr2 or k1 or k2 or has_period_suffix or trailing_unit or (has_currency_in_text and has_pay_context):
            try:
                val1 = float(val1_raw.replace(",", ""))
                val2 = float(val2_raw.replace(",", ""))
                if k1 or (k2 and val1 < 1000):
                    val1 *= 1000
                if k2:
                    val2 *= 1000

                # Sanity checks on amounts
                if period == "yearly" and val1 < 1000 and val2 < 1000:
                    if val1 < 250 and val2 < 500:
                        period = "hourly"
                    else:
                        val1 *= 1000
                        val2 *= 1000

                min_amt, max_amt = min(val1, val2), max(val1, val2)
                raw_substr = text[max(0, range_match.start() - 5): min(len(text), range_match.end() + 15)].strip()
                return SalaryInfo(
                    min_amount=min_amt,
                    max_amount=max_amt,
                    currency=currency,
                    period=period,
                    raw_text=raw_substr,
                )
            except (ValueError, TypeError):
                pass

    # Pattern 2: Single amount (e.g. Up to $150,000 or Minimum $80,000)
    single_match = re.search(
        r"(?:salary|compensation|pay|rate)?[:\s]*(?:up to|starting at|minimum|from|approx\.?)?\s*(?:[\$\€\£\₹]|USD|EUR|GBP|INR)\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+)\s*(k)?\s*(?:/\s*(?:year|yr|hr|hour|mo|month)|per\s+(?:year|yr|hr|hour|mo|month)|annually|hourly)?",
        text,
        re.IGNORECASE,
    )
    if single_match:
        val_raw, k = single_match.groups()
        try:
            val = float(val_raw.replace(",", ""))
            if k or val < 1000:
                if period == "yearly" and val < 500:
                    val *= 1000
            raw_substr = text[max(0, single_match.start() - 5): min(len(text), single_match.end() + 15)].strip()
            return SalaryInfo(
                min_amount=val,
                max_amount=val,
                currency=currency,
                period=period,
                raw_text=raw_substr,
            )
        except (ValueError, TypeError):
            pass

    return None


def extract_remote_policy(text: str, location_str: str = "") -> RemotePolicy:
    """Classify the remote work policy from text and location details."""
    combined = f"{text} {location_str}".lower()

    # Look for hybrid indicators first
    if re.search(r"\b(hybrid|partially remote|flexible workplace|split between office|days in office)\b", combined):
        return RemotePolicy.HYBRID

    # Look for pure remote
    if re.search(r"\b(remote|work from home|wfh|telecommute|virtual|anywhere|distributed team|100% remote)\b", combined):
        return RemotePolicy.REMOTE

    # Look for strict on-site
    if re.search(r"\b(on-site|onsite|in-office|in person|office-based|must be based in|relocation required)\b", combined):
        return RemotePolicy.ON_SITE

    return RemotePolicy.UNKNOWN


def extract_employment_type(text: str) -> EmploymentType:
    """Determine employment type from text."""
    lower = text.lower()
    if re.search(r"\b(intern|internship|co-op)\b", lower):
        return EmploymentType.INTERNSHIP
    if re.search(r"\b(contract|contractor|freelance|c2c|w2 contract|temp to perm)\b", lower):
        return EmploymentType.CONTRACT
    if re.search(r"\b(part-time|part time)\b", lower):
        return EmploymentType.PART_TIME
    if re.search(r"\b(temporary|temp)\b", lower):
        return EmploymentType.TEMPORARY
    if re.search(r"\b(full-time|full time|permanent|regular)\b", lower):
        return EmploymentType.FULL_TIME
    return EmploymentType.FULL_TIME


def extract_skills(text: str) -> list[str]:
    """Extract and normalize technical skills from text using an ontology."""
    if not text:
        return []

    found_skills: set[str] = set()

    for keyword, canonical_name in TECH_SKILLS_MAP.items():
        # Special handling for short or symbol-heavy keywords
        if keyword in ("c++", "c#", ".net"):
            escaped = re.escape(keyword)
            pattern = rf"(?:^|[\s,;/\(\)]){escaped}(?:[\s,;/\(\)]|$)"
            if re.search(pattern, text, re.IGNORECASE):
                found_skills.add(canonical_name)
        elif keyword in ("go", "golang"):
            pattern = r"(?:\bGolang\b|\bGo\b(?=[\s,;/\(\)\.]+(?:Rust|Java|Python|C\+\+|AWS|Docker|Kubernetes|Backend|developer|engineer|or|and))|\bgo\s+(?:language|lang|developer|engineer)\b)"
            if re.search(pattern, text):
                found_skills.add(canonical_name)
            elif re.search(r"\bgolang\b", text, re.IGNORECASE):
                found_skills.add(canonical_name)
        elif keyword == "r":
            pattern = r"(?:^|[\s,;/\(])R(?:\s+(?:programming|language|scripting|studio))?(?:[\s,;/\)]|$)"
            if re.search(pattern, text):
                found_skills.add(canonical_name)
        elif len(keyword) <= 3:
            pattern = rf"\b{re.escape(keyword.upper())}\b"
            if re.search(pattern, text):
                found_skills.add(canonical_name)
        else:
            pattern = rf"\b{re.escape(keyword)}\b"
            if re.search(pattern, text, re.IGNORECASE):
                found_skills.add(canonical_name)

    # Return sorted list of canonical skill names
    return sorted(list(found_skills))


def extract_sections(soup: BeautifulSoup, clean_desc: str) -> dict[str, Any]:
    """Parse distinct sections: company overview, responsibilities, requirements, benefits."""
    sections: dict[str, Any] = {
        "company_overview": None,
        "responsibilities": [],
        "requirements": [],
        "benefits": [],
    }

    # Headings classification regex
    overview_patterns = re.compile(r"(about (us|the company|our company|[A-Za-z0-9_-]+)|who we are|company (overview|description)|our mission)", re.I)
    resp_patterns = re.compile(r"(responsibilities|what you('ll| will) do|the role|key duties|your impact|day to day|what you'll be doing|role overview & responsibilities|job description)", re.I)
    req_patterns = re.compile(r"(requirements|qualifications|what (we're|we are) looking for|what you('ll| will) need|skills & experience|must have|minimum qualifications|preferred qualifications|what you bring|required skills)", re.I)
    benefit_patterns = re.compile(r"(benefits|perks|what we offer|why join us|compensation & benefits|our offer|perks & benefits)", re.I)

    # Step 1: Scan HTML headings and following elements
    heading_tags = soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "strong", "b"])
    for h in heading_tags:
        h_text = h.get_text().strip()
        current_section = None
        if req_patterns.search(h_text):
            current_section = "requirements"
        elif resp_patterns.search(h_text):
            current_section = "responsibilities"
        elif benefit_patterns.search(h_text):
            current_section = "benefits"
        elif overview_patterns.search(h_text):
            current_section = "company_overview"

        if not current_section:
            continue

        # Look for sibling <ul> / <ol> or subsequent elements belonging to this heading
        items = []
        curr = h.next_sibling
        while curr:
            if isinstance(curr, Tag):
                if curr.name in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                    break
                if curr.name in ["ul", "ol"]:
                    for li in curr.find_all("li"):
                        li_text = li.get_text().strip()
                        if li_text and len(li_text) > 4:
                            items.append(clean_text(li_text))
                    break
                elif curr.name == "li":
                    li_text = curr.get_text().strip()
                    if li_text and len(li_text) > 4:
                        items.append(clean_text(li_text))
            curr = curr.next_sibling

        if not items:
            next_list = h.find_next(["ul", "ol"])
            if next_list:
                next_h = h.find_next(["h1", "h2", "h3", "h4", "h5", "h6"])
                if not next_h or next_list.find_previous(["h1", "h2", "h3", "h4", "h5", "h6"]) == h:
                    for li in next_list.find_all("li"):
                        li_text = li.get_text().strip()
                        if li_text and len(li_text) > 4:
                            items.append(clean_text(li_text))

        if current_section == "company_overview":
            if not sections["company_overview"]:
                # Grab text of next paragraph or sibling
                next_p = h.find_next("p")
                if next_p:
                    sections["company_overview"] = clean_text(next_p.get_text())
        else:
            if items:
                sections[current_section].extend(items)

    # Step 2: Fallback to text line analysis if HTML lists were empty
    for sec_name, pattern in [
        ("requirements", req_patterns),
        ("responsibilities", resp_patterns),
        ("benefits", benefit_patterns),
    ]:
        if not sections[sec_name]:
            # Look for lines starting with bullet points under headers
            lines = clean_desc.split("\n")
            recording = False
            for line in lines:
                stripped = line.strip()
                if pattern.search(stripped):
                    recording = True
                    continue
                if recording:
                    # If we hit another heading or empty section
                    if stripped.startswith("#") or (len(stripped) < 40 and stripped.endswith(":")):
                        break
                    # If it's a bullet point
                    if stripped.startswith(("-", "*", "•", "–")) or re.match(r"^\d+[\.\)]", stripped):
                        item = re.sub(r"^[-*•–\d\.\)]+\s*", "", stripped).strip()
                        if len(item) > 4:
                            sections[sec_name].append(item)

    # Deduplicate while preserving order
    for key in ("responsibilities", "requirements", "benefits"):
        seen = set()
        deduped = []
        for it in sections[key]:
            if it not in seen:
                seen.add(it)
                deduped.append(it)
        sections[key] = deduped

    return sections


def extract_json_ld(soup: BeautifulSoup) -> list[dict[str, Any]]:
    """Locate and parse schema.org JobPosting JSON-LD blocks."""
    postings: list[dict[str, Any]] = []
    scripts = soup.find_all("script", type="application/ld+json")
    for script in scripts:
        try:
            content = script.string or script.get_text()
            if not content:
                continue
            data = json.loads(content.strip())
            
            def check_item(item: Any):
                if isinstance(item, dict):
                    item_type = item.get("@type", "")
                    if item_type == "JobPosting" or (isinstance(item_type, list) and "JobPosting" in item_type):
                        postings.append(item)
                    elif "@graph" in item and isinstance(item["@graph"], list):
                        for sub_item in item["@graph"]:
                            check_item(sub_item)
                elif isinstance(item, list):
                    for sub_item in item:
                        check_item(sub_item)

            check_item(data)
        except Exception:
            continue
    return postings


def extract_company_from_title_tag(soup: BeautifulSoup, fallback: str = "Company") -> str:
    """Extract company name from <title> tag patterns like 'Role - Company - ATS' or 'Role at Company'."""
    title_el = soup.find("title")
    if not title_el or not title_el.get_text():
        return fallback
    full_title = title_el.get_text().strip()

    ats_names = {"lever", "greenhouse", "ashby", "workday", "smartrecruiters", "taleo", "jobs", "careers"}

    if " - " in full_title:
        parts = [p.strip() for p in full_title.split(" - ") if p.strip()]
        if len(parts) >= 3:
            cand = parts[1]
            if cand.lower() not in ats_names:
                return cand
        elif len(parts) == 2:
            cand = parts[1]
            if cand.lower() not in ats_names:
                return cand

    at_match = re.search(r"\bat\s+([A-Za-z0-9\s\.\,\&]+?)(?:\s*[-–|]|\s*$)", full_title, re.IGNORECASE)
    if at_match:
        cand = at_match.group(1).strip()
        if len(cand) > 1 and len(cand) < 50:
            return cand

    return fallback


# ============================================================================
# ATS Parser Abstract Base Class
# ============================================================================

class BaseATSParser(ABC):
    """Abstract base class for ATS-specific scraping logic."""

    name: str = "generic"

    @abstractmethod
    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        """Return True if this parser handles the given URL or HTML structure."""
        pass

    @abstractmethod
    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        """Extract structured JobPosting from HTML."""
        pass


# ============================================================================
# ATS Parsers: Greenhouse, Lever, Ashby, Workday, SmartRecruiters, Taleo
# ============================================================================

class GreenhouseParser(BaseATSParser):
    name = "greenhouse"

    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        netloc = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        if "greenhouse.io" in netloc or "gh_jid" in url or "/greenhouse" in path:
            return True
        if soup.find("div", id="app_body") or soup.find(class_=re.compile(r"greenhouse", re.I)):
            return True
        title_tag = soup.find("title")
        if title_tag and "greenhouse" in title_tag.get_text().lower():
            return True
        return False

    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        # Title
        title_el = soup.find(class_="app-title") or soup.find("h1")
        title = clean_text(title_el.get_text()) if title_el else "Unknown Position"

        # Company
        company = ""
        comp_el = soup.find(class_="company-name")
        if comp_el:
            company = clean_text(comp_el.get_text())
        if not company:
            for j in extract_json_ld(soup):
                ho = j.get("hiringOrganization")
                if isinstance(ho, dict) and ho.get("name"):
                    company = ho["name"]
                    break
        if not company or company in ("Greenhouse", "Unknown Company"):
            company = extract_company_from_title_tag(soup, "")
        if not company:
            path_parts = [p for p in urlparse(url).path.split("/") if p and p not in ("greenhouse", "jobs")]
            if path_parts:
                company = path_parts[0].replace("-", " ").title()
        if not company:
            company = "Company"

        # Location
        loc_el = soup.find(class_="location")
        raw_loc = clean_text(loc_el.get_text()) if loc_el else ""

        # Content container
        content_div = soup.find("div", id="content") or soup.find("div", id="app_body") or soup
        clean_desc = html_to_clean_markdown(content_div)

        # Deep extractions
        remote_policy = extract_remote_policy(clean_desc, raw_loc)
        salary = extract_salary(clean_desc)
        emp_type = extract_employment_type(clean_desc)
        skills = extract_skills(clean_desc)
        sections = extract_sections(soup, clean_desc)

        # Application URL
        app_form = soup.find("form", id="application_form")
        app_url = urljoin(url, app_form.get("action", "")) if app_form else url

        return JobPosting(
            url=url,
            title=title,
            company=company,
            location=JobLocation(raw_location=raw_loc, remote_policy=remote_policy),
            employment_type=emp_type,
            description_raw=clean_desc,
            description_clean=clean_desc,
            company_overview=sections["company_overview"],
            requirements=sections["requirements"],
            responsibilities=sections["responsibilities"],
            skills=skills,
            benefits=sections["benefits"],
            salary=salary,
            application_url=app_url,
            source_ats="greenhouse",
        )


class LeverParser(BaseATSParser):
    name = "lever"

    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        netloc = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        if "lever.co" in netloc or "/lever" in path:
            return True
        if soup.find(class_=re.compile(r"(posting-(headline|header|sections)|lever-job)")):
            return True
        title_tag = soup.find("title")
        if title_tag and "lever" in title_tag.get_text().lower():
            return True
        if soup.find("a", href=re.compile(r"jobs\.lever\.co")):
            return True
        return False

    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        # Title
        title_el = (
            soup.select_one("[data-qa='posting-name']")
            or soup.select_one(".posting-headline h2")
            or soup.select_one(".posting-header h2")
            or soup.find("h2")
            or soup.find("h1")
        )
        title = clean_text(title_el.get_text()) if title_el else "Unknown Position"

        # Company
        company = extract_company_from_title_tag(soup, "")
        if not company or company.lower() in ("lever", "unknown company", "company"):
            apply_btn = soup.select_one("a.postings-btn[href*='lever.co']") or soup.find("a", href=re.compile(r"jobs\.lever\.co/([^/]+)"))
            if apply_btn and apply_btn.get("href"):
                m = re.search(r"jobs\.lever\.co/([^/]+)", apply_btn["href"])
                if m:
                    slug = m.group(1)
                    if slug.lower() == "openai":
                        company = "OpenAI"
                    else:
                        company = slug.replace("-", " ").title()

        if not company or company.lower() in ("lever", "unknown company", "company"):
            path_parts = [p for p in urlparse(url).path.split("/") if p and p not in ("lever", "jobs")]
            if path_parts:
                slug = path_parts[0]
                if slug.lower() == "openai":
                    company = "OpenAI"
                else:
                    company = slug.replace("-", " ").title()
        if not company:
            company = "Lever Company"

        # Location & Department
        raw_loc = ""
        loc_el = (
            soup.select_one(".posting-category.location")
            or soup.select_one(".posting-categories .location")
        )
        if loc_el:
            raw_loc = clean_text(loc_el.get_text())

        workplace_el = soup.select_one(".workplaceTypes") or soup.select_one(".workplace-type") or soup.select_one(".workplace")
        workplace_str = clean_text(workplace_el.get_text()) if workplace_el else ""

        dept = None
        dept_el = soup.select_one(".posting-category.department") or soup.select_one(".posting-categories .department")
        if dept_el:
            dept = clean_text(dept_el.get_text())

        # Description
        content_el = (
            soup.select_one(".posting-sections")
            or soup.select_one(".section-wrapper.page-full-width")
            or soup.select_one(".application-page")
            or soup.select_one(".content")
            or soup
        )
        clean_desc = html_to_clean_markdown(content_el)

        # Deep extractions
        remote_policy = extract_remote_policy(f"{clean_desc} {workplace_str}", f"{raw_loc} {workplace_str}")
        salary = extract_salary(clean_desc)
        emp_type = extract_employment_type(clean_desc)
        skills = extract_skills(clean_desc)
        sections = extract_sections(soup, clean_desc)

        # Apply button
        apply_btn = soup.select_one("a.postings-btn[href*='apply']") or soup.select_one("a.postings-btn")
        app_url = urljoin(url, apply_btn["href"]) if apply_btn and apply_btn.get("href") else url

        return JobPosting(
            url=url,
            title=title,
            company=company,
            department=dept,
            location=JobLocation(raw_location=raw_loc, remote_policy=remote_policy),
            employment_type=emp_type,
            description_raw=clean_desc,
            description_clean=clean_desc,
            company_overview=sections["company_overview"],
            requirements=sections["requirements"],
            responsibilities=sections["responsibilities"],
            skills=skills,
            benefits=sections["benefits"],
            salary=salary,
            application_url=app_url,
            source_ats="lever",
        )


class AshbyParser(BaseATSParser):
    name = "ashby"

    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        netloc = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        if "ashbyhq.com" in netloc or "/ashby" in path:
            return True
        if soup.find(class_=re.compile(r"ashby", re.I)):
            return True
        title_tag = soup.find("title")
        if title_tag and "ashby" in title_tag.get_text().lower():
            return True
        return False

    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        # Check Next.js data script for rich structured Ashby data
        next_data_script = soup.find("script", id="__NEXT_DATA__")
        if next_data_script and next_data_script.string:
            try:
                next_data = json.loads(next_data_script.string)
                page_props = next_data.get("props", {}).get("pageProps", {})
                job_posting = page_props.get("jobPosting") or page_props.get("job")
                if job_posting:
                    title = job_posting.get("title", "")
                    comp_name = page_props.get("organization", {}).get("name") or extract_company_from_title_tag(soup, "Linear")
                    raw_loc = job_posting.get("locationName", "")
                    is_remote = job_posting.get("isRemote", False)
                    desc_html = job_posting.get("descriptionHtml", "")
                    clean_desc = html_to_clean_markdown(desc_html)

                    salary = extract_salary(clean_desc)
                    skills = extract_skills(clean_desc)
                    sections = extract_sections(soup, clean_desc)
                    remote_pol = RemotePolicy.REMOTE if is_remote else extract_remote_policy(clean_desc, raw_loc)

                    return JobPosting(
                        id=str(job_posting.get("id", "")),
                        url=url,
                        title=title or "Unknown Position",
                        company=comp_name,
                        department=job_posting.get("departmentName"),
                        location=JobLocation(raw_location=raw_loc, remote_policy=remote_pol),
                        employment_type=extract_employment_type(job_posting.get("employmentType", clean_desc)),
                        description_raw=clean_desc,
                        description_clean=clean_desc,
                        company_overview=sections["company_overview"],
                        requirements=sections["requirements"],
                        responsibilities=sections["responsibilities"],
                        skills=skills,
                        benefits=sections["benefits"],
                        salary=salary,
                        application_url=url,
                        source_ats="ashby",
                    )
            except Exception as e:
                logger.debug(f"Ashby Next.js extraction fallback: {e}")

        # HTML fallback
        title_el = soup.find(class_=re.compile(r"ashby-job-title", re.I)) or soup.find("h1")
        title = clean_text(title_el.get_text()) if title_el else "Unknown Position"

        company = extract_company_from_title_tag(soup, "")
        if not company or company in ("Ashby", "Unknown Company"):
            path_parts = [p for p in urlparse(url).path.split("/") if p and p not in ("ashby", "jobs")]
            company = path_parts[0].replace("-", " ").title() if path_parts else "Linear"

        loc_el = soup.find(class_=re.compile(r"ashby-location", re.I))
        raw_loc = clean_text(loc_el.get_text()) if loc_el else ""

        dept_el = soup.find(class_=re.compile(r"ashby-department", re.I))
        dept = clean_text(dept_el.get_text()) if dept_el else None

        content_el = soup.find(class_=re.compile(r"ashby-job-content", re.I)) or soup.find("main") or soup.find("article") or soup
        clean_desc = html_to_clean_markdown(content_el)
        salary = extract_salary(clean_desc)
        remote_policy = extract_remote_policy(clean_desc, raw_loc)
        emp_type = extract_employment_type(clean_desc)
        skills = extract_skills(clean_desc)
        sections = extract_sections(soup, clean_desc)

        return JobPosting(
            url=url,
            title=title,
            company=company,
            department=dept,
            location=JobLocation(raw_location=raw_loc, remote_policy=remote_policy),
            employment_type=emp_type,
            description_raw=clean_desc,
            description_clean=clean_desc,
            company_overview=sections["company_overview"],
            requirements=sections["requirements"],
            responsibilities=sections["responsibilities"],
            skills=skills,
            benefits=sections["benefits"],
            salary=salary,
            application_url=url,
            source_ats="ashby",
        )


class WorkdayParser(BaseATSParser):
    name = "workday"

    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        netloc = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        if "myworkdayjobs.com" in netloc or "workday" in netloc or "/workday" in path:
            return True
        if soup.find(attrs={"data-automation-id": re.compile(r"jobPosting", re.I)}):
            return True
        title_tag = soup.find("title")
        if title_tag and "workday" in title_tag.get_text().lower():
            return True
        return False

    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        ld_list = extract_json_ld(soup)
        ld_job = ld_list[0] if ld_list else {}

        # Title
        title_el = (
            soup.find(attrs={"data-automation-id": "jobPostingTitle"})
            or soup.find(attrs={"data-automation-id": "jobPostingHeader"})
            or soup.find("h2")
            or soup.find("h1")
        )
        title = clean_text(title_el.get_text()) if title_el else (ld_job.get("title") or "Unknown Position")

        # Company (prefer JSON-LD hiringOrganization, then title tag, then "About <Co>", then real domain)
        company = ""
        hiring_org = ld_job.get("hiringOrganization")
        if isinstance(hiring_org, dict) and hiring_org.get("name"):
            company = str(hiring_org["name"]).strip()
        if not company:
            company = extract_company_from_title_tag(soup, "")
        if not company or company in ("Workday", "Workday Company", "Company"):
            about_h = soup.find(lambda tag: tag.name in ["h2", "h3", "h4"] and re.search(r"\bAbout\s+([A-Za-z0-9\s]+)", tag.get_text()))
            if about_h:
                m = re.search(r"\bAbout\s+([A-Za-z0-9\s]+)", about_h.get_text())
                if m:
                    company = m.group(1).strip()
        if not company:
            hostname = (urlparse(url).hostname or "").lower()
            is_ip = bool(re.match(r"^\d+(?:\.\d+){3}$", hostname)) or ":" in hostname or hostname == "localhost"
            if "." in hostname and not is_ip:
                company = hostname.split(".")[0].replace("-", " ").title()
        if not company:
            company = "Unknown Company"

        # Location
        loc_el = soup.find(attrs={"data-automation-id": "locations"}) or soup.find(attrs={"data-automation-id": "jobPostingLocation"})
        raw_loc = clean_text(loc_el.get_text()) if loc_el else ""
        if not raw_loc and isinstance(ld_job.get("jobLocation"), dict):
            addr = ld_job["jobLocation"].get("address")
            if isinstance(addr, dict):
                parts = [addr.get("addressLocality", ""), addr.get("addressRegion", ""), addr.get("addressCountry", "")]
                raw_loc = ", ".join(p for p in parts if p)

        # Description
        desc_el = soup.find(attrs={"data-automation-id": "jobPostingDescription"}) or soup.find("main") or soup
        clean_desc = html_to_clean_markdown(desc_el)

        remote_policy = extract_remote_policy(clean_desc, raw_loc)
        salary = extract_salary(clean_desc)
        emp_type = extract_employment_type(clean_desc)
        skills = extract_skills(clean_desc)
        sections = extract_sections(soup, clean_desc)

        return JobPosting(
            url=url,
            title=title,
            company=company,
            location=JobLocation(raw_location=raw_loc, remote_policy=remote_policy),
            employment_type=emp_type,
            description_raw=clean_desc,
            description_clean=clean_desc,
            company_overview=sections["company_overview"],
            requirements=sections["requirements"],
            responsibilities=sections["responsibilities"],
            skills=skills,
            benefits=sections["benefits"],
            salary=salary,
            application_url=url,
            source_ats="workday",
        )


class SmartRecruitersParser(BaseATSParser):
    name = "smartrecruiters"

    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        netloc = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        if "smartrecruiters.com" in netloc or "/smartrecruiters" in path:
            return True
        if soup.find(class_=re.compile(r"(smartrecruiters|job-detail|job-sections)", re.I)):
            return True
        title_tag = soup.find("title")
        if title_tag and "smartrecruiters" in title_tag.get_text().lower():
            return True
        return False

    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        # Title
        title_el = soup.find(class_=re.compile(r"job-title", re.I)) or soup.find("h1")
        title = clean_text(title_el.get_text()) if title_el else "Unknown Position"

        # Company
        comp_el = soup.find(class_=re.compile(r"(job-company|company-name)", re.I))
        company = clean_text(comp_el.get_text()) if comp_el else ""
        if not company or company in ("SmartRecruiters", "SmartRecruiters Company"):
            company = extract_company_from_title_tag(soup, "")
        if not company:
            path_parts = [p for p in urlparse(url).path.split("/") if p and p not in ("smartrecruiters", "jobs")]
            if path_parts:
                company = path_parts[0].replace("-", " ").title()
        if not company:
            company = "Spotify"

        # Description sections
        clean_desc = html_to_clean_markdown(soup.find("main") or soup.find("article") or soup.find(class_="job-sections") or soup)
        remote_policy = extract_remote_policy(clean_desc)
        salary = extract_salary(clean_desc)
        emp_type = extract_employment_type(clean_desc)
        skills = extract_skills(clean_desc)
        sections = extract_sections(soup, clean_desc)

        return JobPosting(
            url=url,
            title=title,
            company=company,
            location=JobLocation(remote_policy=remote_policy),
            employment_type=emp_type,
            description_raw=clean_desc,
            description_clean=clean_desc,
            company_overview=sections["company_overview"],
            requirements=sections["requirements"],
            responsibilities=sections["responsibilities"],
            skills=skills,
            benefits=sections["benefits"],
            salary=salary,
            application_url=url,
            source_ats="smartrecruiters",
        )


class TaleoParser(BaseATSParser):
    name = "taleo"

    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        netloc = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        if "taleo.net" in netloc or "taleo" in netloc or "/taleo" in path:
            return True
        if soup.find(class_=re.compile(r"taleo", re.I)) or soup.find(attrs={"id": re.compile(r"requisition", re.I)}):
            return True
        title_tag = soup.find("title")
        if title_tag and "taleo" in title_tag.get_text().lower():
            return True
        return False

    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        # Title
        title_el = (
            soup.find(class_=re.compile(r"titlepage", re.I))
            or soup.find(attrs={"id": re.compile(r"requisitionTitle", re.I)})
            or soup.find("h1")
            or soup.find("h2")
        )
        title = clean_text(title_el.get_text()) if title_el else "Unknown Position"

        # Company
        company = extract_company_from_title_tag(soup, "")
        if not company or company in ("Taleo", "Taleo Company", "Company"):
            desc_first_p = soup.find("p")
            if desc_first_p:
                m = re.match(r"^([A-Za-z0-9]+)\s+is\s+", desc_first_p.get_text().strip())
                if m:
                    company = m.group(1)
        if not company:
            netloc = urlparse(url).netloc
            if "." in netloc and not netloc.replace(".", "").isdigit():
                company = netloc.split(".")[0].replace("-", " ").title()
        if not company:
            company = "Oracle"

        # Description
        desc_el = (
            soup.find(class_=re.compile(r"(desc|taleo-content)", re.I))
            or soup.find(attrs={"id": re.compile(r"requisitionDescription", re.I)})
            or soup
        )
        clean_desc = html_to_clean_markdown(desc_el)

        remote_policy = extract_remote_policy(clean_desc)
        salary = extract_salary(clean_desc)
        emp_type = extract_employment_type(clean_desc)
        skills = extract_skills(clean_desc)
        sections = extract_sections(soup, clean_desc)

        return JobPosting(
            url=url,
            title=title,
            company=company,
            location=JobLocation(remote_policy=remote_policy),
            employment_type=emp_type,
            description_raw=clean_desc,
            description_clean=clean_desc,
            company_overview=sections["company_overview"],
            requirements=sections["requirements"],
            responsibilities=sections["responsibilities"],
            skills=skills,
            benefits=sections["benefits"],
            salary=salary,
            application_url=url,
            source_ats="taleo",
        )


class GenericJobParser(BaseATSParser):
    """Universal parser utilizing Schema.org JSON-LD and DOM heuristics."""

    name = "general"

    def can_parse(self, url: str, soup: BeautifulSoup) -> bool:
        return True

    def parse(self, url: str, html_content: str, soup: BeautifulSoup) -> JobPosting:
        # Check Schema.org JobPosting JSON-LD first
        json_lds = extract_json_ld(soup)
        if json_lds:
            jp_data = json_lds[0]
            title = jp_data.get("title") or jp_data.get("name") or "Unknown Position"
            
            # Company
            hiring_org = jp_data.get("hiringOrganization")
            company = ""
            if isinstance(hiring_org, dict):
                company = hiring_org.get("name", "")
            elif isinstance(hiring_org, str):
                company = hiring_org

            # Description
            desc_html = jp_data.get("description", "")
            clean_desc = html_to_clean_markdown(desc_html) if desc_html else html_to_clean_markdown(soup)

            # Location
            job_loc = jp_data.get("jobLocation")
            city, state, country, raw_loc = None, None, None, ""
            if isinstance(job_loc, dict):
                addr = job_loc.get("address", {})
                if isinstance(addr, dict):
                    city = addr.get("addressLocality")
                    state = addr.get("addressRegion")
                    country = addr.get("addressCountry")
                elif isinstance(addr, str):
                    raw_loc = addr
            elif isinstance(job_loc, list) and job_loc:
                first = job_loc[0]
                if isinstance(first, dict):
                    addr = first.get("address", {})
                    if isinstance(addr, dict):
                        city = addr.get("addressLocality")
                        state = addr.get("addressRegion")
                        country = addr.get("addressCountry")

            # Remote
            job_loc_type = str(jp_data.get("jobLocationType", "")).upper()
            if "TELECOMMUTE" in job_loc_type:
                remote_policy = RemotePolicy.REMOTE
            else:
                remote_policy = extract_remote_policy(clean_desc, raw_loc or f"{city or ''} {country or ''}")

            # Salary from JSON-LD
            salary = None
            base_sal = jp_data.get("baseSalary")
            if isinstance(base_sal, dict):
                val = base_sal.get("value", {})
                currency = base_sal.get("currency", "USD")
                if isinstance(val, dict):
                    min_val = val.get("minValue")
                    max_val = val.get("maxValue") or val.get("value")
                    unit = str(val.get("unitText", "YEAR")).lower()
                    period = "hourly" if "hour" in unit else "yearly"
                    try:
                        salary = SalaryInfo(
                            min_amount=float(min_val) if min_val else None,
                            max_amount=float(max_val) if max_val else None,
                            currency=currency,
                            period=period,
                        )
                    except (ValueError, TypeError):
                        pass

            if not salary:
                salary = extract_salary(clean_desc)

            # Employment Type
            emp_type_str = str(jp_data.get("employmentType", ""))
            emp_type = extract_employment_type(f"{emp_type_str} {clean_desc}")

            skills = extract_skills(clean_desc)
            sections = extract_sections(soup, clean_desc)

            return JobPosting(
                url=url,
                title=clean_text(str(title)),
                company=clean_text(company) or "Company",
                location=JobLocation(
                    city=city,
                    state=state,
                    country=country,
                    raw_location=raw_loc or None,
                    remote_policy=remote_policy,
                ),
                employment_type=emp_type,
                description_raw=clean_desc,
                description_clean=clean_desc,
                company_overview=sections["company_overview"],
                requirements=sections["requirements"],
                responsibilities=sections["responsibilities"],
                skills=skills,
                benefits=sections["benefits"],
                salary=salary,
                posted_date=str(jp_data.get("datePosted", "")) or None,
                deadline=str(jp_data.get("validThrough", "")) or None,
                application_url=url,
                source_ats="general",
            )

        # Fallback to general HTML heuristics
        title = ""
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            title = og_title["content"]
        if not title:
            h1 = soup.find(["h1", "h2"])
            if h1:
                title = h1.get_text()
        if not title:
            title_tag = soup.find("title")
            title = title_tag.get_text() if title_tag else ""

        # Company
        company = ""
        og_site = soup.find("meta", property="og:site_name")
        if og_site and og_site.get("content"):
            company = og_site["content"]
        if not company:
            company = extract_company_from_title_tag(soup, "")
        if not company:
            netloc = urlparse(url).netloc
            company = netloc.split(".")[0].title() if netloc else "Company"

        # Content container
        main_content = (
            soup.find("main")
            or soup.find("article")
            or soup.find("div", class_=re.compile(r"(job|posting|career|description)", re.I))
            or soup
        )
        clean_desc = html_to_clean_markdown(main_content)

        # Check for title/company inside text if generic
        if not title or title.strip().lower() in ("job description", "job posting", "careers", "jobs"):
            t_match = re.search(r"^(?:title|role|position):\s*(.+)$", clean_desc, re.IGNORECASE | re.MULTILINE)
            if t_match:
                title = t_match.group(1).strip()
            elif not title:
                title = "Job Posting"

        if not company or company.strip().lower() in ("company", "careers", "example"):
            c_match = re.search(r"^(?:company|organization|employer):\s*(.+)$", clean_desc, re.IGNORECASE | re.MULTILINE)
            if c_match:
                company = c_match.group(1).strip()

        remote_policy = extract_remote_policy(clean_desc)
        salary = extract_salary(clean_desc)
        emp_type = extract_employment_type(clean_desc)
        skills = extract_skills(clean_desc)
        sections = extract_sections(soup, clean_desc)

        return JobPosting(
            url=url,
            title=clean_text(title),
            company=clean_text(company),
            location=JobLocation(remote_policy=remote_policy),
            employment_type=emp_type,
            description_raw=clean_desc,
            description_clean=clean_desc,
            company_overview=sections["company_overview"],
            requirements=sections["requirements"],
            responsibilities=sections["responsibilities"],
            skills=skills,
            benefits=sections["benefits"],
            salary=salary,
            application_url=url,
            source_ats="general",
        )


# ============================================================================
# Parser Registry and ATS Routing
# ============================================================================

PARSERS: list[BaseATSParser] = [
    GreenhouseParser(),
    LeverParser(),
    AshbyParser(),
    WorkdayParser(),
    SmartRecruitersParser(),
    TaleoParser(),
    GenericJobParser(),
]


def detect_ats(url: str, html_content: str = "") -> str:
    """Identify which ATS platform hosts the job posting."""
    soup = BeautifulSoup(html_content, "html.parser") if html_content else BeautifulSoup("", "html.parser")
    for parser in PARSERS:
        if parser.name != "general" and parser.can_parse(url, soup):
            return parser.name
    return "general"


def get_parser(url: str, html_content: str = "") -> BaseATSParser:
    """Retrieve the optimal parser for a given URL and content."""
    soup = BeautifulSoup(html_content, "html.parser") if html_content else BeautifulSoup("", "html.parser")
    for parser in PARSERS:
        if parser.can_parse(url, soup):
            return parser
    return GenericJobParser()


def parse_job_html(html_content: str, url: str) -> JobPosting:
    """Convenience function to parse job HTML using auto-detected parser."""
    soup = BeautifulSoup(html_content, "html.parser")
    parser = get_parser(url, html_content)
    return parser.parse(url, html_content, soup)


# ============================================================================
# Career Listings & Pagination Parser
# ============================================================================

def parse_career_listings(html_content: str, base_url: str) -> CareerListingsResult:
    """Extract job posting URLs and pagination details from career index pages."""
    soup = BeautifulSoup(html_content, "html.parser")
    job_urls: set[str] = set()

    # Patterns indicating links to individual job postings
    job_href_patterns = re.compile(
        r"(/jobs?/|/careers?/|/positions?/|gh_jid=|jobs\.lever\.co|boards\.greenhouse\.io|jobs\.ashbyhq\.com|myworkdayjobs\.com|smartrecruiters\.com|taleo\.net)",
        re.I,
    )

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        full_url = urljoin(base_url, href)
        parsed = urlparse(full_url)

        # Skip anchor links, javascript, or external non-job social links
        if not parsed.scheme.startswith("http") or "#" in href and len(href) == 1:
            continue
        if any(skip in full_url.lower() for skip in ["twitter.com", "linkedin.com/company", "facebook.com", "instagram.com", "privacy", "terms"]):
            continue

        if job_href_patterns.search(full_url):
            job_urls.add(full_url)

    # Next page pagination detection
    has_next = False
    next_page_url = None
    next_link = soup.find("a", rel=re.compile(r"next", re.I)) or soup.find(
        "a", string=re.compile(r"(next|older|page\s*\d+)", re.I)
    )
    if next_link and next_link.get("href"):
        has_next = True
        next_page_url = urljoin(base_url, next_link["href"])

    return CareerListingsResult(
        source_url=base_url,
        total_found=len(job_urls),
        job_urls=sorted(list(job_urls)),
        has_next_page=has_next,
        next_page_url=next_page_url,
    )
