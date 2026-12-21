"""Built-in spelling and capitals for brands, companies, games and tech terms.

Only names that are never ordinary English words when written in lowercase are fixed
here ("youtube" -> "YouTube"). Names that are also everyday words (Apple, Amazon,
Discord, Steam, Word, Zoom, Slack...) are left to the grammar pass, which can tell
from the sentence whether you meant the company.

Each line: the correct spelling, then any other ways Whisper tends to write it,
separated by "|". The lowercase form of the correct spelling always matches too.
"""

import re

_ENTRIES = """
YouTube | you tube
TikTok | tik tok | tick tock
Instagram | insta gram
Facebook | face book
WhatsApp | whats app | what's app | whatsapp
Snapchat | snap chat
LinkedIn
Pinterest
Reddit
Twitch
Spotify
Netflix
Hulu
Google
Gmail | g mail
YouTube Music
Microsoft
OneDrive
SharePoint | share point
PowerPoint
iPhone | i phone
iPad | i pad
iOS
iPadOS
macOS | mac os
MacBook | mac book
AirPods | air pods
iCloud | i cloud
iMessage | i message
ChatGPT | chat gpt | chat g p t | chatgbt | chat gbt
OpenAI | open ai | open a i
Anthropic
NVIDIA | nvidia | n vidia | envidia
GeForce | ge force
Radeon
AMD
Samsung
Huawei
Xiaomi
Lenovo
ASUS | asus
Logitech | logi tech
Razer
SteelSeries | steel series
HyperX | hyper x
GitHub | git hub
GitLab | git lab
JavaScript | java script
TypeScript | type script
PyTorch | pie torch
TensorFlow | tensor flow
Node.js | node js | nodejs
PostgreSQL | postgres sql | postgre sql
MySQL | my sql
MongoDB | mongo db
Kubernetes
AWS
Salesforce | sales force
Shopify
PayPal | pay pal
Venmo
Airbnb | air bnb
DoorDash | door dash
Uber Eats | uber eats
Starbucks
McDonald's | mcdonalds | mcdonald's | mc donalds
Chick-fil-A | chick fil a | chickfila | chick-fil-a
Walmart | wal mart
Costco
eBay | e bay
Etsy
SpaceX | space x
Figma
Canva
Duolingo
Quizlet
Kahoot
Grammarly
Wikipedia
Bluetooth | blue tooth
Wi-Fi | wifi | wi fi
USB
HDMI
GPU
CPU
SSD
RTX
API
URL
PDF
Valorant | valorent | valor ant
Minecraft | mine craft
Roblox | rob lox | roblocks
Fortnite
Overwatch | over watch
Apex Legends
League of Legends
Counter-Strike | counter strike
PlayStation | play station
Xbox | x box
Nintendo
Pokémon | pokemon | poke mon
Genshin Impact | genshin
GTA
Call of Duty
Epic Games
Riot Games
"""


def _parse(text):
    table = {}
    for line in text.strip().splitlines():
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if not parts:
            continue
        canonical = parts[0]
        for spoken in [canonical.lower()] + [p.lower() for p in parts[1:]]:
            table[spoken] = canonical
    return table


SPOKEN_TO_CANONICAL = _parse(_ENTRIES)

# Longest first, so "youtube music" wins over "youtube". Whole words only; spaces in
# a name match any run of spaces or a hyphen.
_ALTERNATION = "|".join(
    re.escape(s).replace(r"\ ", r"[\s-]+")
    for s in sorted(SPOKEN_TO_CANONICAL, key=len, reverse=True)
)
_PATTERN = re.compile(rf"(?<![\w'-])(?:{_ALTERNATION})(?![\w'-])", re.IGNORECASE)


def _canonical(match):
    spoken = re.sub(r"[\s-]+", " ", match.group(0).lower())
    return SPOKEN_TO_CANONICAL.get(spoken) or SPOKEN_TO_CANONICAL.get(match.group(0).lower(), match.group(0))


def fix_names(text):
    """'i was watching you tube on my iphone' -> 'i was watching YouTube on my iPhone'."""
    return _PATTERN.sub(_canonical, text)


def names_for_prompt():
    """Correct spellings, for the grammar pass to copy exactly."""
    return sorted(set(SPOKEN_TO_CANONICAL.values()), key=str.lower)
