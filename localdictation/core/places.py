"""Place names: countries, capitals, major cities, US states, Canadian provinces.

Two fixes, both run after Whisper:
1. Capitals: "saskatoon" -> "Saskatoon". Only for names that are never everyday words
   in lowercase (so "turkey", "china", "nice", "reading" and friends are left alone).
2. Near-misses: a capitalized word Whisper wrote that is almost a real place, like
   "Kazakstan" or "Reykjavick", becomes the real spelling. To stay safe it needs
   6+ letters, the same first letter, 88%+ similarity, and isn't just a longer or
   shorter form of the name ("Australian" stays "Australian").

Hearing a place correctly in the first place is Whisper's job; add local towns and
people's names to Settings > Words to listen for, which helps Whisper itself.
"""

import difflib
import re

_PLACES = """
Afghanistan, Albania, Algeria, Andorra, Angola, Antigua and Barbuda, Argentina, Armenia,
Australia, Austria, Azerbaijan, Bahamas, Bahrain, Bangladesh, Barbados, Belarus, Belgium,
Belize, Benin, Bhutan, Bolivia, Bosnia and Herzegovina, Botswana, Brazil, Brunei, Bulgaria,
Burkina Faso, Burundi, Cambodia, Cameroon, Canada, Cape Verde, Central African Republic,
Colombia, Comoros, Congo, Costa Rica, Croatia, Cuba, Cyprus, Czechia, Czech Republic,
Denmark, Djibouti, Dominica, Dominican Republic, Ecuador, Egypt, El Salvador,
Equatorial Guinea, Eritrea, Estonia, Eswatini, Ethiopia, Fiji, Finland, France, Gabon,
Gambia, Germany, Ghana, Greece, Grenada, Guatemala, Guinea-Bissau, Guyana, Haiti, Honduras,
Hungary, Iceland, India, Indonesia, Iran, Iraq, Ireland, Israel, Italy, Ivory Coast,
Jamaica, Japan, Kazakhstan, Kenya, Kiribati, Kosovo, Kuwait, Kyrgyzstan, Laos, Latvia,
Lebanon, Lesotho, Liberia, Libya, Liechtenstein, Lithuania, Luxembourg, Madagascar, Malawi,
Malaysia, Maldives, Mali, Malta, Marshall Islands, Mauritania, Mauritius, Mexico,
Micronesia, Moldova, Monaco, Mongolia, Montenegro, Morocco, Mozambique, Myanmar, Namibia,
Nauru, Nepal, Netherlands, New Zealand, Nicaragua, Nigeria, North Korea, North Macedonia,
Norway, Oman, Pakistan, Palau, Palestine, Panama, Papua New Guinea, Paraguay, Peru,
Philippines, Poland, Portugal, Qatar, Romania, Russia, Rwanda, Saint Lucia, Samoa,
San Marino, Saudi Arabia, Senegal, Serbia, Seychelles, Sierra Leone, Singapore, Slovakia,
Slovenia, Solomon Islands, Somalia, South Africa, South Korea, South Sudan, Spain,
Sri Lanka, Sudan, Suriname, Sweden, Switzerland, Syria, Taiwan, Tajikistan, Tanzania,
Thailand, Timor-Leste, Togo, Tonga, Trinidad and Tobago, Tunisia, Turkmenistan, Tuvalu,
Uganda, Ukraine, United Arab Emirates, United Kingdom, United States, Uruguay, Uzbekistan,
Vanuatu, Vatican City, Venezuela, Vietnam, Yemen, Zambia, Zimbabwe, England, Scotland,
Wales, Northern Ireland, Greenland, Puerto Rico, Hong Kong, Macau,

Kabul, Tirana, Algiers, Luanda, Buenos Aires, Yerevan, Canberra, Vienna, Baku, Nassau,
Manama, Dhaka, Bridgetown, Minsk, Brussels, Belmopan, Porto-Novo, Thimphu, Sucre,
La Paz, Sarajevo, Gaborone, Brasilia, Sofia, Ouagadougou, Gitega, Phnom Penh, Yaounde,
Ottawa, Praia, Bangui, N'Djamena, Santiago, Beijing, Bogota, Moroni, Kinshasa,
Brazzaville, San Jose, Yamoussoukro, Zagreb, Havana, Nicosia, Prague, Copenhagen,
Santo Domingo, Quito, Cairo, San Salvador, Malabo, Asmara, Tallinn, Mbabane, Addis Ababa,
Suva, Helsinki, Paris, Libreville, Banjul, Tbilisi, Berlin, Accra, Athens, Guatemala City,
Conakry, Bissau, Georgetown, Port-au-Prince, Tegucigalpa, Budapest, Reykjavik, New Delhi,
Jakarta, Tehran, Baghdad, Dublin, Jerusalem, Rome, Kingston, Tokyo, Amman, Astana,
Nairobi, Tarawa, Pristina, Kuwait City, Bishkek, Vientiane, Riga, Beirut, Maseru, Monrovia,
Tripoli, Vaduz, Vilnius, Antananarivo, Lilongwe, Kuala Lumpur, Bamako, Valletta,
Nouakchott, Port Louis, Mexico City, Chisinau, Ulaanbaatar, Podgorica, Rabat, Maputo,
Naypyidaw, Windhoek, Kathmandu, Amsterdam, Wellington, Managua, Niamey, Abuja, Pyongyang,
Skopje, Oslo, Muscat, Islamabad, Ramallah, Panama City, Port Moresby, Asuncion, Lima,
Manila, Warsaw, Lisbon, Doha, Bucharest, Moscow, Kigali, Riyadh, Dakar, Belgrade,
Victoria, Freetown, Singapore, Bratislava, Ljubljana, Mogadishu, Pretoria, Cape Town,
Seoul, Juba, Madrid, Colombo, Khartoum, Paramaribo, Stockholm, Bern, Damascus, Taipei,
Dushanbe, Dodoma, Bangkok, Dili, Lome, Tunis, Ankara, Ashgabat, Kampala, Kyiv, Kiev,
Abu Dhabi, London, Washington, Montevideo, Tashkent, Caracas, Hanoi, Sanaa, Lusaka,
Harare, Edinburgh, Cardiff, Belfast,

New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, San Antonio, San Diego,
Dallas, Austin, Jacksonville, Fort Worth, Columbus, Charlotte, Indianapolis, San Francisco,
Seattle, Denver, Nashville, Oklahoma City, El Paso, Boston, Portland, Las Vegas, Detroit,
Memphis, Louisville, Baltimore, Milwaukee, Albuquerque, Tucson, Fresno, Sacramento,
Kansas City, Atlanta, Miami, Omaha, Raleigh, Minneapolis, Tulsa, Cleveland, Wichita,
Arlington, New Orleans, Honolulu, Anaheim, Tampa, Pittsburgh, Cincinnati, St. Louis,
Orlando, Salt Lake City, Brooklyn, Manhattan, Queens, Kalamazoo, Tuscaloosa, Chattanooga,
Poughkeepsie, Schenectady, Albany, Syracuse, Buffalo, Spokane, Boise, Anchorage,
Milwaukee, Des Moines, Little Rock, Birmingham, Savannah, Charleston, Knoxville,
Pasadena, Berkeley, Oakland, Palo Alto, Cupertino, Scottsdale, Tallahassee, Gainesville,

Alabama, Alaska, Arizona, Arkansas, California, Colorado, Connecticut, Delaware, Florida,
Georgia, Hawaii, Idaho, Illinois, Indiana, Iowa, Kansas, Kentucky, Louisiana, Maine,
Maryland, Massachusetts, Michigan, Minnesota, Mississippi, Missouri, Montana, Nebraska,
Nevada, New Hampshire, New Jersey, New Mexico, North Carolina, North Dakota, Ohio,
Oklahoma, Oregon, Pennsylvania, Rhode Island, South Carolina, South Dakota, Tennessee,
Texas, Utah, Vermont, Virginia, West Virginia, Wisconsin, Wyoming,

Ontario, Quebec, British Columbia, Alberta, Saskatchewan, Manitoba, Nova Scotia,
New Brunswick, Newfoundland, Prince Edward Island, Yukon, Nunavut, Northwest Territories,
Toronto, Montreal, Vancouver, Calgary, Edmonton, Winnipeg, Halifax, Saskatoon, Regina,
Hamilton, Mississauga, Brampton, Kitchener, Waterloo, Guelph, Kelowna, Victoria,
Queensland, Tasmania, New South Wales, Melbourne, Sydney, Brisbane, Perth, Adelaide,
Hobart, Darwin, Auckland, Christchurch,

Manchester, Liverpool, Leeds, Sheffield, Bristol, Newcastle, Nottingham, Leicester,
Worcester, Gloucester, Cambridge, Oxford, Brighton, Southampton, Glasgow, Aberdeen,
Toronto, Barcelona, Valencia, Seville, Milan, Naples, Venice, Florence, Munich, Hamburg,
Frankfurt, Cologne, Zurich, Geneva, Lyon, Marseille, Rotterdam, Antwerp, Krakow,
Gdansk, Istanbul, Dubai, Mumbai, Bangalore, Chennai, Kolkata, Hyderabad, Karachi, Lahore,
Shanghai, Shenzhen, Guangzhou, Chengdu, Wuhan, Osaka, Kyoto, Yokohama, Busan, Ho Chi Minh City,
Jeddah, Mecca, Medina, Tel Aviv, Casablanca, Marrakech, Lagos, Johannesburg, Durban,
Sao Paulo, Rio de Janeiro, Medellin, Guadalajara, Monterrey, Cancun, Tijuana
"""

# Lowercase forms that are ordinary words (or common first names that shouldn't look like
# places): never auto-capitalize these, and never use them as near-miss targets.
_AMBIGUOUS = {
    "turkey", "china", "chad", "jordan", "nice", "reading", "bath", "mobile", "split", "sale",
    "male", "lima", "guinea", "chile", "niger", "phoenix", "buffalo", "orange", "hull", "derby",
    "independence", "normal", "liberty", "temple", "aurora", "victoria", "georgia", "regina",
    "hamilton", "charlotte", "austin", "columbus", "darwin", "perth", "kingston", "jackson",
    "madison", "lincoln", "florence", "savannah", "berkeley", "arlington", "wellington",
    "cambridge", "oxford", "paris", "sydney", "georgetown", "santiago", "san jose", "sucre",
    "valencia", "victoria", "mali", "oman", "peru", "togo", "cuba", "malta", "wales",
    "washington", "maine", "nevada", "dakar", "doha", "rome", "bern", "kiev", "kyiv",
    "brampton", "regina", "guelph", "waterloo", "medina", "mecca",
}

PLACES = sorted({p.strip() for p in _PLACES.replace("\n", " ").split(",") if p.strip()})
_BY_LOWER = {p.lower(): p for p in PLACES}

_SAFE = [p for p in PLACES if p.lower() not in _AMBIGUOUS]
_ALTERNATION = "|".join(re.escape(p.lower()).replace(r"\ ", r"\s+")
                        for p in sorted(_SAFE, key=len, reverse=True))
_EXACT = re.compile(rf"(?<![\w'-])(?:{_ALTERNATION})(?![\w'-])", re.IGNORECASE)

# Near-miss targets by word count, so "Ho Chi Min City" is compared with 4-word places.
_TARGETS = {}
for _p in _SAFE:
    _TARGETS.setdefault(len(_p.split()), []).append(_p)

_CAP_RUN = re.compile(r"\b[A-Z][\w'’-]*(?:\s+(?:de|of|and|al|la|[A-Z][\w'’-]*))*")


def _fix_case(text):
    def repl(m):
        canonical = _BY_LOWER.get(re.sub(r"\s+", " ", m.group(0).lower()))
        return canonical or m.group(0)
    return _EXACT.sub(repl, text)


def _close_match(words):
    """The real place this run of capitalized words almost spells, or None."""
    phrase = " ".join(words)
    if len(phrase) < 6 or phrase.lower() in _BY_LOWER:
        return None
    best, best_score = None, 0.0
    for place in _TARGETS.get(len(words), []):
        if place[0].lower() != phrase[0].lower():
            continue
        a, b = place.lower(), phrase.lower()
        if a.startswith(b) or b.startswith(a):           # Australian / Australia, etc.
            continue
        score = difflib.SequenceMatcher(None, a, b).ratio()
        if score > best_score:
            best, best_score = place, score
    return best if best_score >= 0.88 else None


def _fix_near_misses(text):
    def repl(m):
        run = m.group(0)
        words = run.split()
        # Try the whole capitalized run, then each single word inside it.
        whole = _close_match(words)
        if whole:
            return whole
        return " ".join(_close_match([w]) or w for w in words)
    return _CAP_RUN.sub(repl, text)


def fix_places(text):
    """'we flew to reykjavick from saskatoon' -> capitals and spellings fixed where safe."""
    return _fix_near_misses(_fix_case(text))
