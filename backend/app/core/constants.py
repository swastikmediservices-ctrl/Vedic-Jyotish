"""Canonical Vedic Astrology (Jyotish) constants and lookup tables."""

from typing import Dict, List, Tuple

# 12 Rashis (Zodiac signs), 30 degrees each
RASHIS: List[Dict[str, object]] = [
    {"id": 1, "sanskrit": "Mesha", "english": "Aries", "lord": "Mars", "element": "Fire"},
    {"id": 2, "sanskrit": "Vrishabha", "english": "Taurus", "lord": "Venus", "element": "Earth"},
    {"id": 3, "sanskrit": "Mithuna", "english": "Gemini", "lord": "Mercury", "element": "Air"},
    {"id": 4, "sanskrit": "Karka", "english": "Cancer", "lord": "Moon", "element": "Water"},
    {"id": 5, "sanskrit": "Simha", "english": "Leo", "lord": "Sun", "element": "Fire"},
    {"id": 6, "sanskrit": "Kanya", "english": "Virgo", "lord": "Mercury", "element": "Earth"},
    {"id": 7, "sanskrit": "Tula", "english": "Libra", "lord": "Venus", "element": "Air"},
    {"id": 8, "sanskrit": "Vrishchika", "english": "Scorpio", "lord": "Mars", "element": "Water"},
    {"id": 9, "sanskrit": "Dhanu", "english": "Sagittarius", "lord": "Jupiter", "element": "Fire"},
    {"id": 10, "sanskrit": "Makara", "english": "Capricorn", "lord": "Saturn", "element": "Earth"},
    {"id": 11, "sanskrit": "Kumbha", "english": "Aquarius", "lord": "Saturn", "element": "Air"},
    {"id": 12, "sanskrit": "Meena", "english": "Pisces", "lord": "Jupiter", "element": "Water"},
]

NAKSHATRA_SPAN = 360.0 / 27.0  # 13°20' = 13.333333333333334°
PADA_SPAN = NAKSHATRA_SPAN / 4.0  # 3°20' = 3.3333333333333335°

# 27 Nakshatras with Vimshottari lord, Gana, Yoni, and Nadi
NAKSHATRAS: List[Dict[str, object]] = [
    {"id": 1, "name": "Ashwini", "lord": "Ketu", "gana": "Deva", "yoni": "Horse", "nadi": "Adi"},
    {"id": 2, "name": "Bharani", "lord": "Venus", "gana": "Manushya", "yoni": "Elephant", "nadi": "Madhya"},
    {"id": 3, "name": "Krittika", "lord": "Sun", "gana": "Rakshasa", "yoni": "Sheep", "nadi": "Antya"},
    {"id": 4, "name": "Rohini", "lord": "Moon", "gana": "Manushya", "yoni": "Serpent", "nadi": "Antya"},
    {"id": 5, "name": "Mrigashira", "lord": "Mars", "gana": "Deva", "yoni": "Serpent", "nadi": "Madhya"},
    {"id": 6, "name": "Ardra", "lord": "Rahu", "gana": "Manushya", "yoni": "Dog", "nadi": "Adi"},
    {"id": 7, "name": "Punarvasu", "lord": "Jupiter", "gana": "Deva", "yoni": "Cat", "nadi": "Adi"},
    {"id": 8, "name": "Pushya", "lord": "Saturn", "gana": "Deva", "yoni": "Sheep", "nadi": "Madhya"},
    {"id": 9, "name": "Ashlesha", "lord": "Mercury", "gana": "Rakshasa", "yoni": "Cat", "nadi": "Antya"},
    {"id": 10, "name": "Magha", "lord": "Ketu", "gana": "Rakshasa", "yoni": "Rat", "nadi": "Antya"},
    {"id": 11, "name": "Purva Phalguni", "lord": "Venus", "gana": "Manushya", "yoni": "Rat", "nadi": "Madhya"},
    {"id": 12, "name": "Uttara Phalguni", "lord": "Sun", "gana": "Manushya", "yoni": "Cow", "nadi": "Adi"},
    {"id": 13, "name": "Hasta", "lord": "Moon", "gana": "Deva", "yoni": "Buffalo", "nadi": "Adi"},
    {"id": 14, "name": "Chitra", "lord": "Mars", "gana": "Rakshasa", "yoni": "Tiger", "nadi": "Madhya"},
    {"id": 15, "name": "Swati", "lord": "Rahu", "gana": "Deva", "yoni": "Buffalo", "nadi": "Antya"},
    {"id": 16, "name": "Vishakha", "lord": "Jupiter", "gana": "Rakshasa", "yoni": "Tiger", "nadi": "Antya"},
    {"id": 17, "name": "Anuradha", "lord": "Saturn", "gana": "Deva", "yoni": "Deer", "nadi": "Madhya"},
    {"id": 18, "name": "Jyeshtha", "lord": "Mercury", "gana": "Rakshasa", "yoni": "Deer", "nadi": "Adi"},
    {"id": 19, "name": "Mula", "lord": "Ketu", "gana": "Rakshasa", "yoni": "Dog", "nadi": "Adi"},
    {"id": 20, "name": "Purva Ashadha", "lord": "Venus", "gana": "Manushya", "yoni": "Monkey", "nadi": "Madhya"},
    {"id": 21, "name": "Uttara Ashadha", "lord": "Sun", "gana": "Manushya", "yoni": "Mongoose", "nadi": "Antya"},
    {"id": 22, "name": "Shravana", "lord": "Moon", "gana": "Deva", "yoni": "Monkey", "nadi": "Antya"},
    {"id": 23, "name": "Dhanishta", "lord": "Mars", "gana": "Rakshasa", "yoni": "Lion", "nadi": "Madhya"},
    {"id": 24, "name": "Shatabhisha", "lord": "Rahu", "gana": "Rakshasa", "yoni": "Horse", "nadi": "Adi"},
    {"id": 25, "name": "Purva Bhadrapada", "lord": "Jupiter", "gana": "Manushya", "yoni": "Lion", "nadi": "Adi"},
    {"id": 26, "name": "Uttara Bhadrapada", "lord": "Saturn", "gana": "Manushya", "yoni": "Cow", "nadi": "Madhya"},
    {"id": 27, "name": "Revati", "lord": "Mercury", "gana": "Deva", "yoni": "Elephant", "nadi": "Antya"},
]

# Vimshottari Dasha cycle (120 years total)
VIMSHOTTARI_ORDER: List[Tuple[str, int]] = [
    ("Ketu", 7),
    ("Venus", 20),
    ("Sun", 6),
    ("Moon", 10),
    ("Mars", 7),
    ("Rahu", 18),
    ("Jupiter", 16),
    ("Saturn", 19),
    ("Mercury", 17),
]
VIMSHOTTARI_YEARS: Dict[str, int] = dict(VIMSHOTTARI_ORDER)
VIMSHOTTARI_TOTAL_YEARS = 120.0
DAYS_PER_DASHA_YEAR = 365.25

# Panchang: 30 Tithis (1-15 Shukla, 16-30 Krishna)
TITHI_NAMES: List[str] = [
    "Pratipada",
    "Dwitiya",
    "Tritiya",
    "Chaturthi",
    "Panchami",
    "Shashthi",
    "Saptami",
    "Ashtami",
    "Navami",
    "Dashami",
    "Ekadashi",
    "Dwadashi",
    "Trayodashi",
    "Chaturdashi",
    "Purnima",
    "Pratipada",
    "Dwitiya",
    "Tritiya",
    "Chaturthi",
    "Panchami",
    "Shashthi",
    "Saptami",
    "Ashtami",
    "Navami",
    "Dashami",
    "Ekadashi",
    "Dwadashi",
    "Trayodashi",
    "Chaturdashi",
    "Amavasya",
]

# 27 Nitya Yogas
YOGA_NAMES: List[str] = [
    "Vishkambha",
    "Priti",
    "Ayushman",
    "Saubhagya",
    "Shobhana",
    "Atiganda",
    "Sukarma",
    "Dhriti",
    "Shula",
    "Ganda",
    "Vriddhi",
    "Dhruva",
    "Vyaghata",
    "Harshana",
    "Vajra",
    "Siddhi",
    "Vyatipata",
    "Variyan",
    "Parigha",
    "Shiva",
    "Siddha",
    "Sadhya",
    "Shubha",
    "Shukla",
    "Brahma",
    "Indra",
    "Vaidhriti",
]

# 11 Karanas (7 movable + 4 fixed)
MOVABLE_KARANAS: List[str] = [
    "Bava",
    "Balava",
    "Kaulava",
    "Taitila",
    "Garaja",
    "Vanija",
    "Vishti (Bhadra)",
]

# 7 Varas (weekdays, Python weekday() 0=Monday..6=Sunday)
VARA_NAMES: List[Dict[str, str]] = [
    {"sanskrit": "Somavara", "english": "Monday", "lord": "Moon"},
    {"sanskrit": "Mangalavara", "english": "Tuesday", "lord": "Mars"},
    {"sanskrit": "Budhavara", "english": "Wednesday", "lord": "Mercury"},
    {"sanskrit": "Guruvara", "english": "Thursday", "lord": "Jupiter"},
    {"sanskrit": "Shukravara", "english": "Friday", "lord": "Venus"},
    {"sanskrit": "Shanivara", "english": "Saturday", "lord": "Saturn"},
    {"sanskrit": "Ravivara", "english": "Sunday", "lord": "Sun"},
]

# Sanskrit Graha names
GRAHA_SANSKRIT: Dict[str, str] = {
    "Sun": "Surya",
    "Moon": "Chandra",
    "Mars": "Mangala",
    "Mercury": "Budha",
    "Jupiter": "Brihaspati (Guru)",
    "Venus": "Shukra",
    "Saturn": "Shani",
    "Rahu": "Rahu",
    "Ketu": "Ketu",
}

# Ashtakoota tables
# Varna rank by Rashi index (1..12): 4=Brahmin, 3=Kshatriya, 2=Vaishya, 1=Shudra
RASHI_VARNA: Dict[int, Tuple[str, int]] = {
    4: ("Brahmin", 4), 8: ("Brahmin", 4), 12: ("Brahmin", 4),
    1: ("Kshatriya", 3), 5: ("Kshatriya", 3), 9: ("Kshatriya", 3),
    2: ("Vaishya", 2), 6: ("Vaishya", 2), 10: ("Vaishya", 2),
    3: ("Shudra", 1), 7: ("Shudra", 1), 11: ("Shudra", 1),
}

# Vashya category by Rashi index (1..12)
# Note: Sagittarius (first half Manava, second half Chatushpada) & Capricorn (first half Chatushpada, second half Jalachara)
# We support exact degree-based Vashya resolution in matchmaking.py with Rashi fallback.
VASHYA_MATRIX: Dict[Tuple[str, str], float] = {
    ("Chatushpada", "Chatushpada"): 2.0,
    ("Chatushpada", "Manava"): 1.0,
    ("Chatushpada", "Jalachara"): 1.0,
    ("Chatushpada", "Vanachara"): 0.5,
    ("Chatushpada", "Keeta"): 1.0,
    ("Manava", "Chatushpada"): 1.0,
    ("Manava", "Manava"): 2.0,
    ("Manava", "Jalachara"): 0.5,
    ("Manava", "Vanachara"): 0.0,
    ("Manava", "Keeta"): 1.0,
    ("Jalachara", "Chatushpada"): 1.0,
    ("Jalachara", "Manava"): 0.5,
    ("Jalachara", "Jalachara"): 2.0,
    ("Jalachara", "Vanachara"): 1.0,
    ("Jalachara", "Keeta"): 1.0,
    ("Vanachara", "Chatushpada"): 0.0,
    ("Vanachara", "Manava"): 0.0,
    ("Vanachara", "Jalachara"): 1.0,
    ("Vanachara", "Vanachara"): 2.0,
    ("Vanachara", "Keeta"): 0.0,
    ("Keeta", "Chatushpada"): 1.0,
    ("Keeta", "Manava"): 1.0,
    ("Keeta", "Jalachara"): 1.0,
    ("Keeta", "Vanachara"): 0.0,
    ("Keeta", "Keeta"): 2.0,
}

# Natural Planetary Friendship (Naisargika Maitri)
# Values: "Friend", "Neutral", "Enemy"
PLANET_FRIENDSHIP: Dict[str, Dict[str, str]] = {
    "Sun": {
        "Sun": "Friend", "Moon": "Friend", "Mars": "Friend",
        "Mercury": "Neutral", "Jupiter": "Friend", "Venus": "Enemy", "Saturn": "Enemy",
    },
    "Moon": {
        "Sun": "Friend", "Moon": "Friend", "Mars": "Neutral",
        "Mercury": "Friend", "Jupiter": "Neutral", "Venus": "Neutral", "Saturn": "Neutral",
    },
    "Mars": {
        "Sun": "Friend", "Moon": "Friend", "Mars": "Friend",
        "Mercury": "Enemy", "Jupiter": "Friend", "Venus": "Neutral", "Saturn": "Neutral",
    },
    "Mercury": {
        "Sun": "Friend", "Moon": "Enemy", "Mars": "Neutral",
        "Mercury": "Friend", "Jupiter": "Neutral", "Venus": "Friend", "Saturn": "Neutral",
    },
    "Jupiter": {
        "Sun": "Friend", "Moon": "Friend", "Mars": "Friend",
        "Mercury": "Enemy", "Jupiter": "Friend", "Venus": "Enemy", "Saturn": "Neutral",
    },
    "Venus": {
        "Sun": "Enemy", "Moon": "Enemy", "Mars": "Neutral",
        "Mercury": "Friend", "Jupiter": "Neutral", "Venus": "Friend", "Saturn": "Friend",
    },
    "Saturn": {
        "Sun": "Enemy", "Moon": "Enemy", "Mars": "Enemy",
        "Mercury": "Friend", "Jupiter": "Neutral", "Venus": "Friend", "Saturn": "Friend",
    },
}

# Yoni sworn enemies (0 pts) & friendly pairs (3 pts); same=4, neutral=2, unfriendly=1
YONI_ENEMIES: Dict[str, str] = {
    "Horse": "Buffalo", "Buffalo": "Horse",
    "Elephant": "Lion", "Lion": "Elephant",
    "Sheep": "Monkey", "Monkey": "Sheep",
    "Serpent": "Mongoose", "Mongoose": "Serpent",
    "Dog": "Deer", "Deer": "Dog",
    "Cat": "Rat", "Rat": "Cat",
    "Cow": "Tiger", "Tiger": "Cow",
}

YONI_GROUPS: Dict[str, List[str]] = {
    "Horse": ["Deer", "Monkey"],
    "Elephant": ["Cow", "Buffalo"],
    "Sheep": ["Cow", "Deer"],
    "Serpent": ["Cat", "Rat"],
    "Dog": ["Horse", "Monkey"],
    "Cat": ["Deer", "Monkey"],
    "Rat": ["Horse", "Elephant"],
    "Cow": ["Elephant", "Sheep", "Buffalo"],
    "Buffalo": ["Elephant", "Cow"],
    "Tiger": ["Lion", "Dog"],
    "Deer": ["Horse", "Sheep", "Cat"],
    "Monkey": ["Horse", "Dog", "Cat"],
    "Mongoose": ["Rat", "Cat"],
    "Lion": ["Tiger", "Dog"],
}
