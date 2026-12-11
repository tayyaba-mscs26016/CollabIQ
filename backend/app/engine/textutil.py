"""Small text helpers shared by the NLP, contribution and viva engines.

Handles English and Roman Urdu (Urdu written in Latin letters), which is how most
Pakistani student teams actually type.
"""
from __future__ import annotations

import re
import unicodedata

STOPWORDS = set("""
a an the and or but if then else of to in on at for from by with about as is are was were be been being am
this that these those it its it's i me my we our you your he she they them their his her him us
do does did doing done have has had having can could should would will shall may might must not no yes
so too very just also only than there here what which who whom whose when where why how all any each
few more most other some such own same into over under again further once up down out off
ok okay pls please thanks thank hi hello hey
hai hain ho hy he hy hun hoon tha thi thay the ka ki ke ko se me mein mai main mn ne nay ny bhi bhe b
aur or ya to tu tum ap aap hum ham yeh ye yh woh wo vo is us un in kya kia kyun kese kaise kesy kab
kon kaun kahan kidr idhar udhar na nahi nai ni nhi haan han jee ji acha achha theek thik sahi bas
kar kr karo kro karna krna raha rahi rhe rha rhi wala wali walay le lo do de diya dia gaya gya
maine mene meine mujhe mujhy tumne apne apna apni bana bna banaya diya kiya kia hogaya hogya yar yaar bhai
lunga lungi dena lena wali tak abhi phir phr
guys sab kal aaj parson team src jsx js py tsx ts md txt json lib utils index init add added fix fixed update updated
""".split())

FILLERS = ["um", "umm", "ummm", "uh", "uhh", "er", "erm", "hmm", "like", "basically", "actually",
           "you know", "i mean", "sort of", "kind of", "matlab", "yani", "yaani", "wo", "woh", "acha", "achha"]

_WORD = re.compile(r"[a-z0-9_#+]+(?:'[a-z]+)?")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = text.replace("‎", "").replace("‏", "").replace(" ", " ")
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str) -> list[str]:
    return _WORD.findall(normalize(text))


def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS and len(t) > 2 and not t.isdigit()]


def count_phrase(text: str, phrase: str) -> int:
    return len(re.findall(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", normalize(text)))


def name_key(name: str) -> str:
    """'Ali Raza (Team Lead)' -> 'ali raza'  (letters only, for identity matching)."""
    name = re.sub(r"\(.*?\)|<.*?>", " ", normalize(name))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", name)).strip()
