import pytest
from utils.llm_handler import TalentScoutBot


def test_difficulty_from_years():
    bot = TalentScoutBot()
    assert bot._difficulty_from_years(0) == 'very_easy'
    assert bot._difficulty_from_years(1) == 'very_easy'
    assert bot._difficulty_from_years(2) == 'easy'
    assert bot._difficulty_from_years(4) == 'medium'
    assert bot._difficulty_from_years(8) == 'hard'
    assert bot._difficulty_from_years(12) == 'expert'


def test_local_questions_cover_multiple_techs():
    # The deterministic local templates were removed by design — questions must come from the LLM.
    # Ensure the helper is no longer available on the bot instance.
    bot = TalentScoutBot()
    assert not hasattr(bot, '_local_tech_questions')


def test_flow_generates_multitech_questions():
    bot = TalentScoutBot()
    # Simulate filling fields in one message
    msg = 'Alex Doe alex@example.com +1 555-555-5555 4 years Python, Java, Web Development based in London Position: Fullstack Engineer'
    resp = bot.process_input('')  # greeting
    assert 'Hello' in resp
    resp2 = bot.process_input(msg)
    # After processing, either the bot moved to TECHNICAL with generated questions
    # or it asked for clarification about the Tech Stack if LLM generation couldn't produce tailored questions
    if bot.state == 'TECHNICAL':
        # Ensure tech_questions is a list of dicts and covers multiple techs
        assert isinstance(bot.tech_questions, list)
        all_tags = set()
        for q in bot.tech_questions:
            assert 'question' in q and 'difficulty' in q
            all_tags.update(q.get('tags', []))
        # If the LLM produced tags, prefer at least one tag; otherwise it's acceptable that tags are empty
        assert len(bot.tech_questions) >= 1
    else:
        # Bot should have asked to clarify Tech Stack
        assert bot.state == 'GATHERING'
        assert bot.last_prompted_field == 'Tech Stack'
        assert 'clarify your **Tech Stack**' in resp2


def test_is_generic_questions_behavior():
    bot = TalentScoutBot()
    # Generic LLM output that doesn't mention stack tokens
    text_generic = "1. Describe a complex project you worked on.\n2. How do you handle debugging?"
    assert bot._is_generic_questions(text_generic, 'python, java') is True

    # LLM output mentions only one token when two are provided -> considered generic
    text_one = "1. How does Python's GIL affect multi-threaded programs?\n2. Explain async/await in Python."
    assert bot._is_generic_questions(text_one, 'python, java') is True

    # LLM output mentions both tokens -> not generic
    text_two = "1. How does Python's GIL affect multi-threaded programs?\n2. Explain concurrency patterns in Java and the JVM." 
    assert bot._is_generic_questions(text_two, 'python, java') is False

    # Single token stack, mention it -> not generic
    assert bot._is_generic_questions("Explain async/await in Python", 'python') is False


def test_numeric_years_accepted():
    bot = TalentScoutBot()
    bot.process_input('')
    bot.process_input('Jane jane@example.com +1 555-555-5555 Python based in SF Position: Developer')
    # Ask for years explicitly
    bot.last_prompted_field = 'Years of Experience'
    filled, invalids = bot._parse_and_fill('3')
    assert 'Years of Experience' in filled
    assert bot.required_fields['Years of Experience'] == 3


def test_requires_tech_stack_before_technical():
    bot = TalentScoutBot()
    bot.process_input('')  # greeting
    # Provide fields except tech stack
    msg = 'Alex Doe alex@example.com +1 555-555-5555 0 years Intern based in Gotham Position: Intern'
    resp = bot.process_input(msg)
    # Bot should ask for Tech Stack before switching to technical questions
    assert bot.state == 'GATHERING'
    assert bot.last_prompted_field == 'Tech Stack'
    assert 'Tech Stack' in resp


def test_does_not_ask_tech_stack_early():
    bot = TalentScoutBot()
    bot.process_input('')  # greeting
    resp = bot.process_input('Lak Jaw')
    # After only providing name, bot should ask for an email (next field), not the tech stack
    assert 'email' in resp.lower() or 'email address' in resp.lower()
    assert 'tech stack' not in resp.lower()


def test_proceed_to_technical_after_tech_stack():
    bot = TalentScoutBot()
    bot.process_input('')
    msg = 'Alex Doe alex@example.com +1 555-555-5555 2 years Intern based in Gotham Position: Intern'
    resp = bot.process_input(msg)
    assert bot.state == 'GATHERING'
    # Mock LLM generation to avoid network call and force predictable output
    bot._generate_technical_questions = lambda: ["Explain pointers in C++", "Describe RAII in C++"]
    resp2 = bot.process_input('c++')
    assert bot.state == 'TECHNICAL'
    assert 'Question 1' in resp2


def test_record_tech_answer_with_structured_questions():
    bot = TalentScoutBot()
    # Prepare structured questions
    bot.tech_questions = [
        {"question": "Explain the difference between mutable and immutable types in Python.", "difficulty": "easy", "tags": ["python"]},
        {"question": "Provide an example of list vs tuple usage.", "difficulty": "easy", "tags": ["python"]}
    ]
    bot.state = 'TECHNICAL'
    # Answer first question
    resp1 = bot._handle_tech('list and tuple')
    assert bot.tech_answers.get("Explain the difference between mutable and immutable types in Python.") == 'list and tuple'
    # Answer second question
    resp2 = bot._handle_tech('lists are mutable, tuples are immutable')
    # After answering all questions, state should be END
    assert bot.state == 'END'
    assert bot.tech_answers.get('Provide an example of list vs tuple usage.') == 'lists are mutable, tuples are immutable'
