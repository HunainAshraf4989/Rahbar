"""Reply-language policy, chosen inside the existing answering call."""

import re
from typing import Literal

ResponseLanguage = Literal["en", "ur"]

ANSWER_LANGUAGE_POLICY = """
Choose response_language as part of this answering call, for every outcome.
Use en for a question written entirely in English. Write its reply entirely in
English, including clarification and social messages.
Use ur for Urdu, Roman Urdu, or a mix of Urdu and English. Write explanations
in Urdu's Perso-Arabic script, keeping English technical terms in Latin script.
Keep terms such as relay, fuse, coil, voltage and current in English rather than
transliterating those terms into Urdu script.
Do not write Roman Urdu or Devanagari in the reply.
For ur, the actual sentence text and message must contain Urdu letters, even
when the question uses Latin letters. For example, answer 'Yeh relay kya hai?'
with prose like 'relay ایک برقی سوئچ ہے۔', never 'Relay aik barqi switch hai.'
Setting response_language to ur while writing Roman Urdu is invalid output.
Recognize Roman Urdu by its meaning and grammar, not just its Latin letters.
For example, 'Yeh relay fuse se kaise different hai?' requires ur, while
'How is this relay different from a fuse?' requires en. English words such as
'main', 'is' and 'me', names and technical identifiers alone are not Roman Urdu.
For a normal follow-up, use the language of the current question, even if older
conversation used another language. For a clarification reply that completes a
pending original question, consider that original question together with the
reply. An English-only component selection such as 'The relay' must not switch
an Urdu or mixed original question to English. English retrieval queries and
source passages do not determine the reply language.
Do not rewrite the learner's question to implement this policy.
"""


def speech_language(text: str) -> ResponseLanguage:
    """Select speech locale from generated reply text, never from a Roman-Urdu input."""
    return "ur" if re.search(r"[\u0600-\u06ff]", text) else "en"


def validate_reply_language(text: str, language: ResponseLanguage) -> None:
    if speech_language(text) != language:
        raise ValueError("Reply script does not match response_language")
