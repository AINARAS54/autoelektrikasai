"""Separate completed work from follow-up questions without treating plans as repairs."""
import re
import unicodedata

def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if not unicodedata.combining(c))

QUESTION = re.compile(r'\b(kaip|kur|kodel|kada|ar|kokiu|kokia|koki|kiek|ka|how|where|why)\b')
DONE = re.compile(r'\b(pakeiciau|sumontavau|idejau|sutaisiau|atnaujinau|pakeistas|pakeista|pakeisti?me|replaced|installed)\b')

def split_intents(text):
    repairs, questions = [], []
    for clause in re.split(r'(?<=[.!?])\s+|\n+|,\s+|\s+ir\s+(?=(?:kaip|kur|ar)\b)', text.strip(), flags=re.I):
        clause = clause.strip()
        if not clause: continue
        n = norm(clause)
        q = QUESTION.search(n)
        if q and DONE.search(n[:q.start()]):
            repairs.append(clause[:q.start()].strip(' ,.;'))
            questions.append(clause[q.start():])
        elif q or clause.endswith('?'):
            questions.append(clause)
        elif DONE.search(n) and not re.search(r'\b(nepakeiciau|dar ne|jei|planuoju|reikia)\b', n):
            repairs.append(clause)
        elif questions:
            questions.append(clause)
    return repairs, questions
