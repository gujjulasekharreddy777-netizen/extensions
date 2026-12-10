from .vision import tokenize

STOP = {"the","a","an","is","it","was","were","what","color","colour","describe","please","tell","me","about","your"}

class VerificationAgent:
    name = "VerificationAgent"
    MAX_ATTEMPTS = 3

    def generate_questions(self, found, lost=None):
        """3–5 questions whose answers live ONLY in secret_details / item facts."""
        secrets = list(found.secret_details or [])
        # enrich from lost owner's declared secrets if finder didn't record them
        if lost and lost.secret_details and len(secrets) < 3:
            secrets = list(lost.secret_details)
        templates = [
            "What distinctive mark, sticker, or damage is on this item?",
            "What is written, engraved, or shown on this item that only the owner would know?",
            "Can you describe the exact colour combination and any pattern on it?",
            "What was inside/with the item when it was lost?",
            "Where exactly did you last have it, and what was around it?",
        ]
        expected = []
        for s in secrets[:5]:
            expected.append(str(s))
        # fallbacks from public-safe facts (still not shown in questions)
        pool = [found.distinctive_marks, found.brand, found.color, found.description]
        i = 0
        while len(expected) < 3 and i < len(pool):
            if pool[i] and pool[i] not in expected: expected.append(pool[i])
            i += 1
        n = min(5, max(3, len(expected)))
        questions = [{"id": f"q{j+1}", "text": templates[j % len(templates)]} for j in range(n)]
        return questions, expected[:n]

    def score_answers(self, expected, answers):
        if not expected or not answers: return 0.0, "rejected"
        scores = []
        for exp, ans in zip(expected, answers):
            et = set(tokenize(str(exp))) - STOP
            at = set(tokenize(str(ans))) - STOP
            if not et: scores.append(0.0); continue
            scores.append(len(et & at) / len(et))
            # partial credit for short numeric/keyword answers
            if scores[-1] == 0 and str(exp).lower().strip() and str(exp).lower().strip() in str(ans).lower():
                scores[-1] = 1.0
        score = round(100 * (sum(scores)/len(scores)) if scores else 0, 1)
        verdict = "verified" if score >= 60 else ("needs-review" if score >= 35 else "rejected")
        return score, verdict
