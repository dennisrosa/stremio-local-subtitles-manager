"""Subtitle language detection based on file names.

Stremio's add-on protocol does not tell subtitle providers which language the
viewer wants: the only extra arguments sent are ``videoHash``, ``videoSize``
and ``filename``.  The subtitle file name is therefore the single source of
truth for a track's language, and every route that lists subtitles must use
this module instead of inventing its own heuristics.

Detection is deliberately conservative:

* tokens are matched as whole words, never as substrings
  (``Spartacus`` must not become Spanish, ``Green`` must not become English);
* a language tag is only accepted near the end of the name, where release
  naming puts it (``Movie.2019.1080p.eng.srt``);
* bare ISO codes are only accepted near the end too, so ``It.2017...`` is not
  mistaken for Italian;
* unknown names return ``None``; callers fall back to ``DEFAULT_LANGUAGE``.
"""

from __future__ import annotations

import os
import re
import unicodedata
from typing import Optional

#: Language used when the file name carries no recognisable tag.
DEFAULT_LANGUAGE = "eng"

# Canonical code -> aliases.  Canonical codes are ISO 639-2/B (the codes
# Stremio/OpenSubtitles use: por, eng, fre, ger, ...).  Aliases may be other
# codes (ISO 639-1, ISO 639-2/T), language names in English or Portuguese,
# and common release tags.
_RAW_ALIASES: dict[str, tuple[str, ...]] = {
    "por": ("pt", "pob", "pb", "br", "ptbr", "ptpt", "portuguese", "portugues",
            "brazilian", "brasileiro", "brasil", "brazil"),
    "eng": ("en", "enus", "engb", "enau", "enca", "english", "ingles"),
    "spa": ("es", "esmx", "eses", "esla", "esar", "esp", "spanish", "espanol",
            "castellano", "latino", "latam", "latinoamericano"),
    "fre": ("fr", "frfr", "frca", "truefrench", "vff", "vfq", "vostfr",
            "french", "francais", "frances"),
    "ger": ("de", "dede", "deat", "dech", "deu", "german", "deutsch",
            "alemao"),
    "ita": ("it", "itit", "italian", "italiano"),
    "jpn": ("ja", "jp", "japanese", "japones"),
    "kor": ("ko", "kr", "korean", "coreano"),
    "chi": ("zh", "zhcn", "zhtw", "zhhans", "zhhant", "zho", "chinese",
            "chines", "mandarim", "cantonese"),
    "rus": ("ru", "russian", "russo"),
    "ara": ("ar", "arabic", "arabe"),
    "hin": ("hin", "hindi"),
    "tur": ("tr", "turkish", "turco"),
    "pol": ("pl", "polish", "polones", "polaco"),
    "dut": ("nl", "nlnl", "nld", "dutch", "holandes"),
    "swe": ("sv", "swedish", "sueco"),
    "nor": ("no", "nb", "nn", "norwegian", "noruegues"),
    "dan": ("da", "danish", "dinamarques"),
    "fin": ("fi", "finnish", "finlandes"),
    "cze": ("cs", "ces", "czech", "tcheco"),
    "hun": ("hu", "hungarian", "hungaro"),
    "rum": ("ro", "ron", "romanian", "romeno"),
    "gre": ("el", "ell", "greek", "grego"),
    "heb": ("he", "hebrew", "hebraico"),
    "tha": ("th", "thai", "tailandes"),
    "vie": ("vi", "vietnamese", "vietnamita"),
    "ind": ("id", "indonesian", "indonesio"),
    "ukr": ("uk", "ukrainian", "ucraniano"),
    "hrv": ("hr", "croatian", "croata"),
    "srp": ("sr", "srlatn", "srcyrl", "serbian", "servio"),
    "bul": ("bg", "bulgarian", "bulgaro"),
    "cat": ("ca", "catalan", "catalao"),
    "baq": ("eu", "eus", "basque", "basco"),
    "glg": ("gl", "galician", "galego"),
    "per": ("fa", "fas", "persian", "farsi", "persa"),
    "ben": ("bn", "bengali"),
    "tam": ("ta", "tamil"),
    "tel": ("te", "telugu"),
    "mal": ("ml", "malayalam"),
    "kan": ("kn", "kannada"),
    "mar": ("mr", "marathi"),
    "guj": ("gu", "gujarati"),
    "pan": ("pa", "punjabi"),
    "urd": ("ur", "urdu"),
    "may": ("ms", "msa", "malay", "malaio"),
    "tgl": ("tl", "tagalog", "tagalo"),
    "fil": ("filipino",),
    "swa": ("sw", "swahili"),
    "afr": ("af", "afrikaans"),
    "lat": ("la", "latin", "latim"),
    "epo": ("eo", "esperanto"),
    "ice": ("is", "isl", "icelandic", "islandes"),
    "est": ("et", "estonian", "estoniano"),
    "lav": ("lv", "latvian", "letao"),
    "lit": ("lt", "lithuanian", "lituano"),
    "slo": ("sk", "slk", "slovak", "eslovaco"),
    "slv": ("sl", "slovenian", "esloveno"),
    "alb": ("sq", "sqi", "albanian", "albanes"),
    "mac": ("mk", "mkd", "macedonian", "macedonio"),
    "geo": ("ka", "kat", "georgian", "georgiano"),
    "arm": ("hy", "hye", "armenian", "armenio"),
    "aze": ("az", "azerbaijani", "azerbaijano"),
    "kaz": ("kk", "kazakh", "cazaque"),
    "uzb": ("uz", "uzbek", "uzbeque"),
    "mon": ("mn", "mongolian", "mongol"),
    "nep": ("ne", "nepali", "nepales"),
    "sin": ("si", "sinhala"),
    "khm": ("km", "khmer"),
    "lao": ("lo", "laotian", "laosiano"),
    "bur": ("mya", "burmese", "birmanes"),
    "tib": ("bo", "bod", "tibetan", "tibetano"),
    "wel": ("cy", "cym", "welsh", "gales"),
    "gle": ("ga", "irish", "irlandes"),
    "gla": ("gd", "gaelic", "escoces"),
    "ltz": ("lb", "luxembourgish", "luxemburgues"),
    "mlt": ("mt", "maltese", "maltes"),
    "fao": ("fo", "faroese", "feroes"),
    "zul": ("zu", "zulu"),
    "yor": ("yo", "yoruba", "ioruba"),
    "ibo": ("ig", "igbo"),
    "hau": ("ha", "hausa", "hauca"),
    "bos": ("bs", "bosnian", "bosnio"),
}

# Two-token tags such as pt-BR / en-US / es-MX / zh-Hans.  These are joined
# while tokenising and must beat a single-token match at the same position
# (e.g. es-LA must be Spanish, not Latin).
_COMPOUND_KEYS = (
    "ptbr", "ptpt", "enus", "engb", "enau", "enca", "esmx", "eses", "esla",
    "esar", "frfr", "frca", "dede", "deat", "dech", "itit", "zhcn", "zhtw",
    "zhhans", "zhhant", "srlatn", "srcyrl", "nlnl",
)

# Tokens that may follow a language tag without invalidating it.
_TRAILING_TOKENS = frozenset({
    "forced", "sdh", "cc", "hi", "hoh", "full", "normal", "default",
    "closedcaptions", "hearingimpaired", "sub", "subs", "subtitle",
    "subtitles", "traditional", "simplified", "commentary",
})

_SEPARATORS = re.compile(r"[^a-z0-9]+")


def _normalize(value: str) -> str:
    """Accent-insensitive, lowercase, alphanumeric-only form."""
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _SEPARATORS.sub("", ascii_only.casefold())


def _build_aliases() -> dict[str, str]:
    aliases: dict[str, str] = {}
    for code, extra in _RAW_ALIASES.items():
        for alias in (code, *extra):
            key = _normalize(alias)
            if not key:
                continue
            existing = aliases.get(key)
            if existing is not None and existing != code:
                raise ValueError(
                    f"ambiguous language alias {alias!r}: {existing} vs {code}"
                )
            aliases[key] = code
    return aliases


ALIASES: dict[str, str] = _build_aliases()
_COMPOUND_ALIASES: dict[str, str] = {key: ALIASES[key] for key in _COMPOUND_KEYS}

#: Country/region used by the dashboard to render a flag for each canonical
#: language code.  Values follow the ``flag-icons`` notation (ISO 3166-1
#: alpha-2, plus subdivision codes such as ``es-ct``).  ``None`` means the
#: language has no single country and the UI shows a generic globe instead.
LANGUAGE_COUNTRIES: dict[str, Optional[str]] = {
    "por": "br",
    "eng": "us",
    "spa": "es",
    "fre": "fr",
    "ger": "de",
    "ita": "it",
    "jpn": "jp",
    "kor": "kr",
    "chi": "cn",
    "rus": "ru",
    "ara": "sa",
    "hin": "in",
    "tur": "tr",
    "pol": "pl",
    "dut": "nl",
    "swe": "se",
    "nor": "no",
    "dan": "dk",
    "fin": "fi",
    "cze": "cz",
    "hun": "hu",
    "rum": "ro",
    "gre": "gr",
    "heb": "il",
    "tha": "th",
    "vie": "vn",
    "ind": "id",
    "ukr": "ua",
    "hrv": "hr",
    "srp": "rs",
    "bul": "bg",
    "cat": "es-ct",
    "baq": "es-pv",
    "glg": "es-ga",
    "per": "ir",
    "ben": "bd",
    "tam": "in",
    "tel": "in",
    "mal": "in",
    "kan": "in",
    "mar": "in",
    "guj": "in",
    "pan": "in",
    "urd": "pk",
    "may": "my",
    "tgl": "ph",
    "fil": "ph",
    "swa": "ke",
    "afr": "za",
    "lat": None,
    "epo": None,
    "ice": "is",
    "est": "ee",
    "lav": "lv",
    "lit": "lt",
    "slo": "sk",
    "slv": "si",
    "alb": "al",
    "mac": "mk",
    "geo": "ge",
    "arm": "am",
    "aze": "az",
    "kaz": "kz",
    "uzb": "uz",
    "mon": "mn",
    "nep": "np",
    "sin": "lk",
    "khm": "kh",
    "lao": "la",
    "bur": "mm",
    "tib": "cn",
    "wel": "gb-wls",
    "gle": "ie",
    "gla": "gb-sct",
    "ltz": "lu",
    "mlt": "mt",
    "fao": "fo",
    "zul": "za",
    "yor": "ng",
    "ibo": "ng",
    "hau": "ng",
    "bos": "ba",
}


def _tokenize(stem: str) -> list[str]:
    decomposed = unicodedata.normalize("NFKD", stem)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return [token for token in _SEPARATORS.split(ascii_only.casefold()) if token]


def resolve_language(value: str) -> str:
    """Return the canonical code for a language alias, or raise ``ValueError``."""
    code = ALIASES.get(_normalize(value))
    if code is None:
        raise ValueError(f"unknown subtitle language: {value!r}")
    return code


def detect_language(filename: str) -> Optional[str]:
    """Detect the language tag carried by ``filename``.

    Returns a canonical ISO 639-2/B code, or ``None`` when the name has no
    unambiguous tag.
    """
    stem = os.path.splitext(os.path.basename(filename))[0]
    tokens = _tokenize(stem)
    if not tokens:
        return None

    candidates: list[tuple[int, str]] = []

    # Single-token matches.  A tag is valid only when everything after it is
    # known non-language noise, so tags inside the title are ignored.
    for index, token in enumerate(tokens):
        code = ALIASES.get(token)
        if code is None:
            continue
        if len(token) <= 3 and index == 0:
            # Protect titles such as "It", "No" and "Is".
            continue
        if any(tail not in _TRAILING_TOKENS for tail in tokens[index + 1:]):
            continue
        candidates.append((index, code))

    # Compound tags added after singles so they win ties at the same position.
    for index in range(len(tokens) - 1):
        joined = tokens[index] + tokens[index + 1]
        code = _COMPOUND_ALIASES.get(joined)
        if code is None:
            continue
        if any(tail not in _TRAILING_TOKENS for tail in tokens[index + 2:]):
            continue
        candidates.append((index + 1, code))

    if not candidates:
        return None
    candidates.sort(key=lambda candidate: candidate[0])
    return candidates[-1][1]
