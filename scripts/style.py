"""The style contract: one prompt and one scorer, shared by the data build and the evaluation.

The scoring rules are plain text checks. They measure whether a post has the
requested shape. They do not measure whether it is true, persuasive or good.
"""
import re

SYSTEM_PROMPT = """You turn a short business brief into one marketing post.

Write the post as exactly four parts, with one blank line between parts:
1. Hook: one line, 12 words or fewer.
2. Body: 2 to 3 short sentences, each 25 words or fewer.
3. Call to action: one sentence that starts with a verb and tells the reader what to do next.
4. Hashtags: exactly 3 hashtags on one line, separated by spaces.

Use only facts from the brief. Do not use em dashes, emojis, headings or labels.
Reply with the post only."""

HOOK_MAX_WORDS = 12
SENTENCE_MAX_WORDS = 25
EM_DASH = "\u2014"
HASHTAG = re.compile(r"(?<!\w)#\w+")

# Verbs that can open a call to action. Deliberately broad so that neither model
# is penalised for wording that differs from the training data.
CTA_VERBS = set("""
add adopt apply arrange ask bake be become begin book borrow bring browse build buy call capture catch
celebrate chat check choose claim clear click collect come connect contact cook create cuddle discover dig dive
donate don't dont download dress drive drop elevate email embark embrace enjoy enrol enroll enquire enter experience
explore feel fill find flash follow gather get gift give go grab hand have head help hire hop indulge inquire invest
invite join keep lace learn leave let lift light listen look make mark measure meet message name open
opt order pack park pass pay pick place plan play pop pre-order preorder protect pull purchase put quote read
receive refresh register relax remember rent request reserve rinse round save savor savour say schedule search
secure see seize select send set share shop show sign skip snag soak sort speak spread start stay step stop
stock store subscribe support swap swing switch take talk taste tell text think touch transform treat try tune turn
unleash unlock unwind update upgrade upload use visit volunteer wait walk watch wear welcome witness work write
""".split())
LEADING_FILLER = re.compile(
    r"^(?:(?:so|then|and|please|simply|just|today|now|hurry|ready|why wait)\b[\s,!?.:]*)+", re.I)


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])[\"')\]]*\s+", text.strip())
    return [p for p in parts if re.search(r"\w", p)]


def words(text):
    return re.findall(r"[^\s]+", text)


def opens_with_verb(sentence):
    s = re.sub(r"^[^\w]+", "", sentence.replace("\u2019", "'"))
    s = LEADING_FILLER.sub("", s) or s
    first = re.match(r"[A-Za-z'-]+", s)
    return bool(first) and first.group(0).lower() in CTA_VERBS


def blocks_of(text):
    return [b.strip() for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]


def format_checks(text):
    """The individual parts of the format rule. All must pass."""
    b = blocks_of(text)
    four = len(b) == 4
    get = lambda i: b[i] if len(b) > i else ""
    body, cta, tags = split_sentences(get(1)), split_sentences(get(2)), get(3)
    return {
        "four_parts": four,
        "hook_one_short_line": four and "\n" not in b[0] and len(words(b[0])) <= HOOK_MAX_WORDS,
        "body_2_to_3_short_sentences": four and 2 <= len(body) <= 3
            and all(len(words(s)) <= SENTENCE_MAX_WORDS for s in body),
        "cta_is_one_sentence": four and len(cta) == 1,
        "hashtags_alone_on_last_line": four and "\n" not in tags
            and bool(tags) and all(re.fullmatch(r"#\w+", t) for t in tags.split()),
    }


def score(text):
    """The four published metrics, plus the format breakdown."""
    fmt = format_checks(text)
    # Everything after the hook, however the post is laid out: missing blank lines
    # should cost a post its format point, not its call to action as well.
    lines = [HASHTAG.sub("", x).strip() for x in text.strip().splitlines() if x.strip()]
    sentences = [s for line in lines[1:] for s in split_sentences(line)]
    if len(lines) == 1:
        sentences = split_sentences(lines[0])[1:]
    return {
        "format_followed": all(fmt.values()),
        "three_hashtags": len(HASHTAG.findall(text)) == 3,
        "call_to_action": any(opens_with_verb(s) for s in sentences),
        "no_em_dashes": EM_DASH not in text,
        "format_detail": fmt,
    }


METRICS = ["format_followed", "three_hashtags", "call_to_action", "no_em_dashes"]
