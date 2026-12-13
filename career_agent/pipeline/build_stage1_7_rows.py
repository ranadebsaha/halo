"""Build Stage 1.7 conversational rows from Stage 1.6 train rows.

Normal students do not paste a bare email or a formal prompt; they
write "hey, I just got this mail, what should I do?" first. The fresh
suite showed the Stage 1.6 model losing its task mode on exactly
those shapes. This builder keeps each sampled train row's source
context and assistant target, and rewrites only the user's opening
in varied conversational English, so the model learns the mode from
the content, not from one fixed cue. A small general-guidance set
covers ordinary chat a student would have. Deterministic (seed 42).
"""
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_contamination import validate_citations, validate_task

SRC = Path("career_agent/.pipeline_runs/stage1-6-fix/dataset/train.jsonl")
OUT_DIR = Path("career_agent/.pipeline_runs/stage1-7-build")
MARKER = "\n\nSOURCE CONTEXT (use only this evidence):\n"

EMAIL_INTROS = [
    "Hey, I just got this email from a recruiter and I'm not fully sure what it means. Can you check it and tell me what I should do next?\n\n",
    "Hi, this mail came to my inbox today. Is this good news? What do I need to do now?\n\n",
    "I received this email about my application. Please tell me what stage I'm at and how I should prepare.\n\n",
    "Can you help me understand this email? I don't want to miss anything important.\n\n",
    "This is the reply I got after applying. What does it mean for me and what should my next step be?\n\n",
    "I just opened this email and I'm a bit nervous. Can you explain what they're saying?\n\n",
]
SELECTION_INTROS = [
    "Guess what, I have some good news and I want to share it properly! Here's the email I received — can you help me write a LinkedIn post and a separate post for X?\n\n",
    "I finally got a positive reply!! I want to post about it. Can you make me one post for LinkedIn and another one for X? Here's the mail:\n\n",
    "Hi, something great happened with my application. Please draft my announcement posts — one for LinkedIn and a different one for X. This is the email:\n\n",
    "I want to share this update with my network but I don't know how to write it. Can you draft a LinkedIn version and an X version? Here's what they sent me:\n\n",
]
CALENDAR_PHRASES = [
    "Hey, I just signed up for {title}. Can you add it to my calendar?",
    "I registered for {title} and I don't want to forget it. Please put it on my calendar.",
    "Can you add {title} to my calendar? I just applied for it.",
    "I got into {title}! Please save it in my calendar so I remember.",
]
LEARNING_INTROS = [
    "Hi, I'm a bit confused about where to even start with this. ",
    "Hey, I need a simple plan, not a huge list. ",
    "I feel behind compared to others, so please keep this practical. ",
]
RESUME_INTROS = [
    "Hi! I recently graduated and honestly I'm feeling a bit lost about jobs. ",
    "Hey, I need some honest advice about my resume. ",
    "Hi, I have been applying but not getting replies, so I want to understand my gaps. ",
]
GENERAL_QA = [
    ("Hi, I'm a final year student and I get very nervous in interviews. How do I even start preparing?",
     "That nervousness is normal, and the fix is practice in small steps rather than one big effort. Start by preparing short spoken answers for three things: a two-minute introduction about yourself, one project you can explain end to end (what you built, what broke, how you fixed it), and why you want this kind of role. Practise saying them out loud once a day instead of reading silently, because interviews test speaking, not reading. In the last two days before an interview, revise your resume line by line and be ready to explain anything written on it. You do not need to sound perfect; clear and honest answers about what you know and what you are learning usually land better than memorised lines."),
    ("Hey, everyone around me is doing internships and I have none. Am I already too late?",
     "You are not too late, but it helps to replace worry with one visible piece of work. Pick one small project you can finish in two to three weeks that matches the roles you want, build it properly, and write about what you learned. A finished small project is stronger evidence than three abandoned big ones. Alongside it, apply consistently rather than in bursts, and keep a simple list of where you applied and what each role asked for — the repeated requirements in that list tell you exactly which skill to build next."),
    ("How do I know if my resume is actually good or not? I keep changing it.",
     "A practical test: for every line on your resume, ask whether you can speak about it for two minutes and whether it shows a result, not just a task. Replace lines like 'worked on a website' with what the website did and what changed because of your work. Keep it to one page at your stage, put your strongest project near the top, and match the words you use to the words in the job descriptions you are applying to — without adding anything you cannot explain. If a senior or mentor can read it in thirty seconds and tell you what role you want, it is doing its job."),
    ("I have a coding test in two days and I don't know how to use the time. Any plan?",
     "Use the two days in blocks instead of random practice. On day one, revise the basics you are most likely to be tested on: arrays, strings, hash maps, and basic sorting or searching, solving a few easy problems of each type slowly enough to understand them. Then do one timed set so you learn how the clock feels. On day two, revise your own projects and resume because test discussions often start there, do one more short timed set, and stop early enough to sleep properly. During the test, read each question fully, write down the approach in a line before coding, and test with the sample input before submitting."),
    ("What should I actually write in a LinkedIn post after getting an internship? I don't want it to sound like showing off.",
     "Keep it short and specific: what the role is, one line on what you hope to learn, and a thank-you to anyone who helped you, like a mentor or the hiring team. You do not need big claims about yourself; naming the team and the kind of work is enough. Avoid posting your offer letter, salary, or anything with personal details on it. A genuine, specific post reads as gratitude, not showing off."),
    ("I'm from a non-CS branch but I want a software job. Where do I start without getting overwhelmed?",
     "Start with one language and go deep enough to build things: for most software roles that means Python or JavaScript, learned by building small projects rather than only watching tutorials. After the basics, learn how the web works at a simple level — what happens when a page loads, what an API is — and build one small application that uses one. Your branch is not the barrier it feels like; recruiters mostly look for proof you can build and explain software, and two or three well-understood projects give you that proof."),
]


def split_user(content: str) -> tuple[str, str]:
    body, _, context = content.partition(MARKER)
    return body, context


def with_context(body: str, context: str) -> str:
    return body + MARKER + context


def main() -> None:
    rows = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    rng = random.Random(42)
    by_task: dict[str, list[dict]] = {}
    for r in rows:
        by_task.setdefault(r["task_type"], []).append(r)

    new: list[dict] = []

    def add(source: dict, task: str, messages: list[dict]) -> None:
        row = {"example_id": f"s17-{task[:4]}-{len(new):04d}", "task_type": task, "messages": messages}
        validate_task(row)
        validate_citations(row)
        new.append(row)

    # Email: conversational opening + the original pasted email.
    for i, r in enumerate(rng.sample(by_task["email_triage"], 90)):
        body, context = split_user(r["messages"][0]["content"])
        intro = EMAIL_INTROS[i % len(EMAIL_INTROS)]
        add(r, "email_triage", [
            {"role": "user", "content": with_context(intro + body, context)},
            {"role": "assistant", "content": r["messages"][1]["content"]},
        ])

    # Selection: conversational opening + the original user text.
    for i, r in enumerate(rng.sample(by_task["selection_celebration"], 60)):
        body, context = split_user(r["messages"][0]["content"])
        intro = SELECTION_INTROS[i % len(SELECTION_INTROS)]
        add(r, "selection_celebration", [
            {"role": "user", "content": with_context(intro + body, context)},
            {"role": "assistant", "content": r["messages"][1]["content"]},
        ])

    # Calendar: natural phrasing built from the event title.
    for i, r in enumerate(rng.sample(by_task["calendar_event"], 50)):
        _, context = split_user(r["messages"][0]["content"])
        payload = json.loads(context)
        title = payload["events"][0]["title"]
        phrase = CALENDAR_PHRASES[i % len(CALENDAR_PHRASES)].format(title=title)
        add(r, "calendar_event", [
            {"role": "user", "content": with_context(phrase, context)},
            {"role": "assistant", "content": r["messages"][1]["content"]},
        ])

    # Learning roadmap: conversational opening + the original ask.
    for i, r in enumerate(rng.sample(by_task["learning_event_roadmap"], 40)):
        body, context = split_user(r["messages"][0]["content"])
        intro = LEARNING_INTROS[i % len(LEARNING_INTROS)]
        add(r, "learning_event_roadmap", [
            {"role": "user", "content": with_context(intro + body, context)},
            {"role": "assistant", "content": r["messages"][1]["content"]},
        ])

    # Resume: greeting + the original first turn; the rest is kept.
    for i, r in enumerate(rng.sample(by_task["resume_diagnostic"], 80)):
        msgs = [dict(m) for m in r["messages"]]
        intro = RESUME_INTROS[i % len(RESUME_INTROS)]
        msgs[0] = {"role": "user", "content": intro + msgs[0]["content"]}
        add(r, "resume_diagnostic", msgs)

    # General guidance: ordinary student chat, grounded context kept,
    # no citations needed in the answer.
    job_rows = by_task["resume_diagnostic"][: len(GENERAL_QA)]
    for (question, answer), r in zip(GENERAL_QA * 10, rng.sample(rows, 60), strict=True):
        _, context = split_user(r["messages"][0]["content"])
        add(r, "general_guidance", [
            {"role": "user", "content": with_context(question, context)},
            {"role": "assistant", "content": answer},
        ])
    assert job_rows  # contexts above come from sampled rows directly

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "new_rows.jsonl"
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in new) + "\n", encoding="utf-8")
    from collections import Counter
    print("new rows:", len(new), Counter(r["task_type"] for r in new))


if __name__ == "__main__":
    main()
