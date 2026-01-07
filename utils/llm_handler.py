import os
import re
import json
from typing import List, Dict
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError # Added for better error handling

load_dotenv()

class TalentScoutBot:
    EXIT_KEYWORDS = {"exit", "quit", "bye", "terminate"}

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise EnvironmentError("Missing OPENAI_API_KEY in environment variables.")
        
        self.client = OpenAI(api_key=api_key)
        self.state = "GREETING"
        self.candidate = {
            "full_name": None,
            "email": None,
            "phone": None,
            "experience_years": None,
            "desired_position": None,
            "location": None,
            "tech_stack": {"languages": [], "frameworks": [], "databases": [], "tools": []}
        }
        self.current_field = None
        # Backwards-compatible required_fields mapping (legacy callers/tests)
        self.required_fields = {
            "Full Name": None,
            "Email Address": None,
            "Phone Number": None,
            "Years of Experience": None,
            "Desired Position": None,
            "Current Location": None,
            "Tech Stack": None
        }
        self.tech_questions: List[str] = []
        self.tech_answers: Dict[str, str] = {}
        self.tech_index = 0
        self.last_prompted_field = None

    def process_input(self, user_input: str) -> str:
        if self._is_exit(user_input):
            self.state = "END"
            return self._end_message()

        if self.state == "GREETING":
            self.state = "INFO"
            return self._greeting()

        if self.state in ("INFO", "GATHERING"):
            return self._handle_info(user_input)

        if self.state in ("TECH", "TECHNICAL"):
            return self._handle_tech(user_input)

        return self._end_message()

    def _handle_info(self, text: str) -> str:
        # Try regex-based parsing first to cover single-message submissions
        filled, invalids = self._parse_and_fill(text)
        if invalids:
            return "".join(invalids)
        # Also run the lighter extraction pass for fields not covered by parsing
        self._extract_fields(text)
        missing = [k for k, v in self.candidate.items() if v in (None, [], {})]
        # Only prompt specifically for tech stack when all other fields are present
        if not missing:
            # If all other fields are present but tech_stack has no languages, ask for clarification
            if not self.candidate.get('tech_stack') or not self.candidate.get('tech_stack', {}).get('languages'):
                self.state = "GATHERING"
                self.last_prompted_field = 'Tech Stack'
                return ("Before we begin technical questions, could you clarify your **Tech Stack** (languages, frameworks, cloud tools)?")

            self.tech_questions = self._generate_technical_questions()
            if not self.tech_questions:
                # Ask the user to clarify Tech Stack rather than returning a generic error
                self.state = "GATHERING"
                self.last_prompted_field = 'Tech Stack'
                return ("I couldn't generate tailored technical questions from your Tech Stack. "
                        "Could you clarify your **Tech Stack** (languages, frameworks, cloud tools) so I can ask relevant questions?")
            self.state = "TECHNICAL"
            # Ensure tech questions are structured dicts with difficulty and tags for compatibility
            if self.tech_questions and isinstance(self.tech_questions[0], str):
                tech_stack = ", ".join(self.candidate.get('tech_stack', {}).get('languages', []))
                yrs = self.candidate.get('experience_years')
                difficulty = self._difficulty_from_years(yrs)
                structured = []
                for q in self.tech_questions:
                    tags = []
                    for token in [t.strip().lower() for t in tech_stack.split(',') if t.strip()]:
                        if token.split()[0] in q.lower():
                            tags.append(token)
                    structured.append({"question": q, "type": "unknown", "tags": tags, "difficulty": difficulty})
                self.tech_questions = structured

            return f"Great! Let’s move to technical questions.\n\n**Question 1:** {self.tech_questions[0].get('question') if isinstance(self.tech_questions[0], dict) else self.tech_questions[0]}"

        self.current_field = missing[0]
        return self._prompt_for_field(self.current_field)

    def _extract_fields(self, text: str):
        # ... (Your existing regex logic is fine)
        if not self.candidate["email"]:
            match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
            if match: self.candidate["email"] = match.group()

        if not self.candidate["phone"]:
            match = re.search(r"\+?\d[\d\s\-]{7,}\d", text)
            if match: self.candidate["phone"] = match.group()

        if not self.candidate["experience_years"]:
            match = re.search(r"(\d+)\s*(years|yrs)", text, re.I)
            if match: self.candidate["experience_years"] = int(match.group(1))

        if self.current_field and not self.candidate.get(self.current_field):
            if self.current_field == "tech_stack":
                self._parse_tech_stack(text)
            else:
                self.candidate[self.current_field] = text.strip()

    def _parse_tech_stack(self, text: str):
        prompt = (
            "Extract technologies from the text and classify into: "
            "languages, frameworks, databases, and tools. Respond ONLY in valid JSON."
            f"\n\nText: {text}"
        )
        try:
            # FIX: Use gpt-4o-mini and correct completion method
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"}
            )
            self.candidate["tech_stack"] = json.loads(response.choices[0].message.content)
        except Exception as e:
            print(f"Extraction Error: {e}")

    def _generate_technical_questions(self) -> List[str]:
        prompt = f"""
        Role: {self.candidate['desired_position']}
        Experience: {self.candidate['experience_years']} years
        Tech Stack: {json.dumps(self.candidate['tech_stack'])}
        Generate 5 challenging technical questions. Return only a numbered list.
        """
        try:
            # FIX: Correct model and method
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "system", "content": "You are a senior technical interviewer."},
                          {"role": "user", "content": prompt}]
            )
            content = response.choices[0].message.content
            return re.findall(r"\d+\.\s*(.+)", content)
        except OpenAIError as e:
            return [f"Error: {e}"]

    # ... (Keep other helper methods as they were)
    def _is_exit(self, text: str) -> bool:
        return any(word in text.lower() for word in self.EXIT_KEYWORDS)

    def _greeting(self) -> str:
        return "Hello! 👋 Welcome to **TalentScout**!\n\nWhat’s your full name?"

    # --- Compatibility helpers (kept for tests and older callers) ---
    def _difficulty_from_years(self, years):
        try:
            yrs = int(years)
        except Exception:
            return 'medium'
        if yrs <= 1:
            return 'very_easy'
        if yrs <= 3:
            return 'easy'
        if yrs <= 6:
            return 'medium'
        if yrs <= 10:
            return 'hard'
        return 'expert'

    # Removed deterministic local question templates by user request.
    # The bot now relies solely on the LLM to generate technical questions tailored to the candidate's Tech Stack.
    # If the LLM produces nothing usable, the caller will prompt the user to clarify their Tech Stack rather than fall back to local templates.

    def _is_generic_questions(self, text, tech_stack):
        if not text:
            return True
        lower = text.lower()
        tokens = [t.strip().lower() for t in (tech_stack or '').split(',') if t.strip()]
        matched = set()
        for token in tokens:
            key = token.split()[0]
            if key and key in lower:
                matched.add(token)

        generic_indicators = ["describe a complex project", "how do you handle debugging", "explain a challenge"]
        has_generic_only = any(g in lower for g in generic_indicators) and len(matched) == 0

        if len(tokens) >= 2:
            return not (len(matched) >= 2 and not has_generic_only)
        if len(tokens) == 1:
            return not (len(matched) >= 1 and not has_generic_only)
        return True

    def _parse_and_fill(self, text: str):
        filled = []
        invalids = []
        t = text.strip()
        if not t:
            return filled, invalids

        # Years
        years_match = re.search(r'(?P<yrs>\d{1,2})\s*(?:years|yrs|y)\b', t, re.IGNORECASE)
        if years_match and not self.candidate['experience_years']:
            yrs = int(years_match.group('yrs'))
            if 0 <= yrs <= 60:
                self.candidate['experience_years'] = yrs
                filled.append('Years of Experience')
                self.required_fields['Years of Experience'] = yrs
                t = t.replace(years_match.group(0), '')

        # Numeric-only reply as years
        if not self.candidate['experience_years'] and re.fullmatch(r'\d{1,2}', t):
            yrs = int(t)
            if 0 <= yrs <= 60:
                self.candidate['experience_years'] = yrs
                filled.append('Years of Experience')
                self.required_fields['Years of Experience'] = yrs

        # Email
        email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', t)
        if email_match and not self.candidate['email']:
            email = email_match.group(0)
            self.candidate['email'] = email
            filled.append('Email Address')
            self.required_fields['Email Address'] = email

        # Phone
        phone_match = re.search(r'(\+?\d[\d\-\s]{7,}\d)', t)
        if phone_match and not self.candidate['phone']:
            phone = phone_match.group(0)
            phone = re.sub(r'\s+\d+$', '', phone).strip()
            self.candidate['phone'] = phone
            filled.append('Phone Number')
            self.required_fields['Phone Number'] = phone

        # Name (simple heuristic)
        if not self.candidate['full_name']:
            name_match = re.match(r"^\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,4})", t)
            if name_match:
                name = name_match.group(1).strip()
                if len(name.split()) >= 2:
                    self.candidate['full_name'] = name
                    filled.append('Full Name')
                    self.required_fields['Full Name'] = name

        # Desired position
        if ('position' in t.lower() or 'role' in t.lower()) and not self.candidate['desired_position']:
            m = re.search(r'(?:position|role)[:\s-]+([^.,;\n]+)', t, re.IGNORECASE)
            if m:
                self.candidate['desired_position'] = m.group(1).strip()
                filled.append('Desired Position')
                self.required_fields['Desired Position'] = self.candidate['desired_position']

        # Location
        if ('based' in t.lower() or 'located' in t.lower() or 'location' in t.lower()) and not self.candidate['location']:
            m = re.search(r'(?:based in|located in|location[:\s-]+)([^.,;\n]+?)(?:\s+(?:position|role)\b|[.,;\n]|$)', t, re.IGNORECASE)
            if m:
                self.candidate['location'] = m.group(1).strip()
                filled.append('Current Location')
                self.required_fields['Current Location'] = self.candidate['location']

        # Tech stack keywords
        if not self.candidate['tech_stack'] or all(not v for v in self.candidate['tech_stack'].values()):
            tech_keywords = ["python", "java", "javascript", "typescript", "react", "node", "go", "ruby", "c++", "c#", "aws", "docker", "kubernetes", "sql", "postgres", "mysql", "django", "flask", "spring", "angular"]
            found = []
            for kw in tech_keywords:
                # Use lookaround to handle tokens with non-word characters like 'c++'
                pattern = rf"(?<!\w){re.escape(kw)}(?!\w)"
                if re.search(pattern, t, re.IGNORECASE):
                    found.append(kw.capitalize() if len(kw) > 1 else kw)
            if found:
                self.candidate['tech_stack'] = {"languages": found, "frameworks": [], "databases": [], "tools": []}
                filled.append('Tech Stack')
                self.required_fields['Tech Stack'] = ", ".join(found)

        return filled, invalids

    def _next_tech_question(self):
        if self.tech_index < len(self.tech_questions):
            q = self.tech_questions[self.tech_index]
            self.tech_index += 1
            # If structured dict
            if isinstance(q, dict):
                diff = q.get('difficulty', '')
                qtext = q.get('question', '')
                return f"Question {self.tech_index} ({diff}): {qtext}"
            return f"Question {self.tech_index}: {q}"
        return None

    def _prompt_for_field(self, field: str) -> str:
        prompts = {
            "full_name": "Please share your **full name**.",
            "email": "What’s your **email address**?",
            "phone": "Your **phone number**, please.",
            "experience_years": "How many **years of experience** do you have?",
            "desired_position": "What **position(s)** are you applying for?",
            "location": "Where are you currently **located**?",
            "tech_stack": "Please list your **tech stack** (languages, frameworks, etc.)."
        }
        return prompts.get(field, "Tell me more about yourself.")

    def _handle_tech(self, text: str) -> str:
        q = self.tech_questions[self.tech_index]
        # Use the question text as the key to avoid unhashable dicts
        key = q.get('question') if isinstance(q, dict) else q
        self.tech_answers[key] = text
        self.tech_index += 1
        if self.tech_index < len(self.tech_questions):
            next_q = self.tech_questions[self.tech_index]
            next_text = next_q.get('question') if isinstance(next_q, dict) else next_q
            return f"**Question {self.tech_index + 1}:** {next_text}"
        self.state = "END"
        return self._end_message()

    def _end_message(self) -> str:
        return "✅ Thank you! Our team will reach out via email."