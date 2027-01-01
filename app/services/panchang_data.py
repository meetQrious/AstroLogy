from typing import Dict, List, Literal, Tuple

# 15 Shukla Tithis + 15 Krishna Tithis = 30 lunar days
TITHI_NAMES_15: List[str] = [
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
]

TITHI_SHORT_15: List[str] = [
    "Prat.",
    "Dwit.",
    "Trit.",
    "Chat.",
    "Panch.",
    "Shash.",
    "Sapt.",
    "Asht.",
    "Nav.",
    "Dash.",
    "Ekad.",
    "Dwad.",
    "Trayo.",
    "Chatur.",
    "Purnima",
]

# 27 Nitya Yogas (each spans 13°20' of combined sidereal Sun + Moon longitude)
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

# 7 repeating (Chara) Karanas + 4 fixed (Sthira) Karanas
CHARA_KARANAS: List[str] = [
    "Bava",
    "Balava",
    "Kaulava",
    "Taitila",
    "Garaja",
    "Vanija",
    "Vishti (Bhadra)",
]

# 12 Lunar Months (indexed 0 = Chaitra .. 11 = Phalguna)
HINDU_MONTHS: List[str] = [
    "Chaitra",
    "Vaishakha",
    "Jyeshtha",
    "Ashadha",
    "Shravana",
    "Bhadrapada",
    "Ashwin",
    "Kartika",
    "Margashirsha",
    "Pausha",
    "Magha",
    "Phalguna",
]

# Weekday index follows Python datetime.weekday(): Mon=0 .. Sun=6
RAHU_KAAL_SLOT: Dict[int, int] = {
    6: 8,  # Sunday
    0: 2,  # Monday
    1: 7,  # Tuesday
    2: 5,  # Wednesday
    3: 6,  # Thursday
    4: 4,  # Friday
    5: 3,  # Saturday
}

YAMAGANDA_SLOT: Dict[int, int] = {
    6: 5,  # Sunday
    0: 4,  # Monday
    1: 3,  # Tuesday
    2: 2,  # Wednesday
    3: 1,  # Thursday
    4: 7,  # Friday
    5: 6,  # Saturday
}

GULIKA_SLOT: Dict[int, int] = {
    6: 7,  # Sunday
    0: 6,  # Monday
    1: 5,  # Tuesday
    2: 4,  # Wednesday
    3: 3,  # Thursday
    4: 2,  # Friday
    5: 1,  # Saturday
}

# Choghadiya types: name -> (quality, ruling planet)
CHOGHADIYA_META: Dict[str, Tuple[Literal["good", "neutral", "avoid"], str]] = {
    "Amrit": ("good", "Moon"),
    "Shubh": ("good", "Jupiter"),
    "Labh": ("good", "Mercury"),
    "Char": ("neutral", "Venus"),
    "Udveg": ("avoid", "Sun"),
    "Kaal": ("avoid", "Saturn"),
    "Rog": ("avoid", "Mars"),
}

# Standard classical Day Choghadiya sequence (8 slots) per Python weekday (Mon=0..Sun=6)
DAY_CHOGHADIYA: Dict[int, List[str]] = {
    6: ["Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog", "Udveg"],     # Sun
    0: ["Amrit", "Kaal", "Shubh", "Rog", "Udveg", "Char", "Labh", "Amrit"],     # Mon
    1: ["Rog", "Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog"],       # Tue
    2: ["Labh", "Amrit", "Kaal", "Shubh", "Rog", "Udveg", "Char", "Labh"],      # Wed
    3: ["Shubh", "Rog", "Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh"],     # Thu
    4: ["Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog", "Udveg", "Char"],      # Fri
    5: ["Kaal", "Shubh", "Rog", "Udveg", "Char", "Labh", "Amrit", "Kaal"],      # Sat
}

# Standard classical Night Choghadiya sequence (8 slots) per Python weekday (Mon=0..Sun=6)
NIGHT_CHOGHADIYA: Dict[int, List[str]] = {
    6: ["Shubh", "Amrit", "Char", "Rog", "Kaal", "Labh", "Udveg", "Shubh"],     # Sun
    0: ["Char", "Rog", "Kaal", "Labh", "Udveg", "Shubh", "Amrit", "Char"],      # Mon
    1: ["Kaal", "Labh", "Udveg", "Shubh", "Amrit", "Char", "Rog", "Kaal"],      # Tue
    2: ["Udveg", "Shubh", "Amrit", "Char", "Rog", "Kaal", "Labh", "Udveg"],     # Wed
    3: ["Amrit", "Char", "Rog", "Kaal", "Labh", "Udveg", "Shubh", "Amrit"],     # Thu
    4: ["Rog", "Kaal", "Labh", "Udveg", "Shubh", "Amrit", "Char", "Rog"],       # Fri
    5: ["Labh", "Udveg", "Shubh", "Amrit", "Char", "Rog", "Kaal", "Labh"],      # Sat
}

# Fixed Gregorian National Holidays: (month, day) -> (name, description)
FIXED_HOLIDAYS: Dict[Tuple[int, int], Tuple[str, str]] = {
    (1, 1): ("New Year's Day", "Start of the Gregorian calendar year."),
    (1, 26): ("Republic Day", "Indian national holiday celebrating the Constitution."),
    (8, 15): ("Independence Day", "Indian national holiday celebrating independence."),
    (10, 2): ("Gandhi Jayanti", "Birth anniversary of Mahatma Gandhi."),
    (12, 25): ("Christmas", "Celebration of the birth of Jesus Christ."),
}

# Shastric Vyapti (time-of-day evaluation rule) for each annual lunar festival:
#   "sunrise"   = Udaya Tithi (at local Sunrise)
#   "purvahna"  = Mid-morning (Sunrise + 0.30 * day)
#   "madhyahna" = Midday (Sunrise + 0.50 * day)
#   "aparahna"  = Afternoon (Sunrise + 0.70 * day)
#   "sunset"    = Local Sunset
#   "pradosh"   = Evening twilight (Sunset + 48 min)
#   "moonrise"  = Night/Moonrise (Sunset + 90 min)
#   "nishita"   = Midnight (Sunset + 0.50 * night)
VyaptiRule = Literal[
    "sunrise",
    "purvahna",
    "madhyahna",
    "aparahna",
    "sunset",
    "pradosh",
    "moonrise",
    "nishita",
]

# Major Lunar Festivals keyed by Amanta (lunar_month_idx, tithi_1_to_30)
#   -> (name, category, vyapti_rule, description)
LUNAR_FESTIVALS: Dict[
    Tuple[int, int], Tuple[str, Literal["festival", "vrat"], VyaptiRule, str]
] = {
    (0, 1): (
        "Gudi Padwa / Ugadi / Chaitra Navratri",
        "festival",
        "madhyahna",
        "Hindu New Year (Vikram Samvat) & start of Chaitra Navratri.",
    ),
    (0, 9): (
        "Ram Navami",
        "festival",
        "madhyahna",
        "Birth anniversary of Lord Rama (Madhyahna Navami).",
    ),
    (0, 15): (
        "Hanuman Jayanti",
        "festival",
        "sunrise",
        "Birth anniversary of Lord Hanuman.",
    ),
    (1, 3): (
        "Akshaya Tritiya",
        "festival",
        "madhyahna",
        "Highly auspicious day for new beginnings and gold purchases.",
    ),
    (1, 15): (
        "Buddha Purnima",
        "festival",
        "sunrise",
        "Birth, enlightenment, and Mahaparinirvana of Gautama Buddha.",
    ),
    (3, 15): (
        "Guru Purnima",
        "festival",
        "sunrise",
        "Day honoring spiritual and academic teachers (Gurus).",
    ),
    (4, 5): (
        "Nag Panchami",
        "festival",
        "purvahna",
        "Traditional day honoring serpent deities.",
    ),
    (4, 15): (
        "Raksha Bandhan",
        "festival",
        "sunrise",
        "Festival celebrating the bond between siblings.",
    ),
    (4, 23): (
        "Krishna Janmashtami",
        "festival",
        "nishita",
        "Birth anniversary of Lord Krishna (Nishita Ashtami).",
    ),
    (5, 4): (
        "Ganesh Chaturthi",
        "festival",
        "madhyahna",
        "Birth anniversary of Lord Ganesha (Madhyahna Chaturthi).",
    ),
    (5, 14): (
        "Anant Chaturdashi",
        "festival",
        "sunrise",
        "Ganesh Visarjan and sacred observance of Lord Vishnu.",
    ),
    (5, 30): (
        "Mahalaya / Sarva Pitru Amavasya",
        "vrat",
        "aparahna",
        "Concluding day of Pitru Paksha honoring ancestors.",
    ),
    (6, 1): (
        "Sharad Navratri Begins",
        "festival",
        "madhyahna",
        "Start of the nine sacred nights honoring Goddess Durga.",
    ),
    (6, 8): (
        "Durga Ashtami",
        "festival",
        "sunrise",
        "Eighth day of Sharad Navratri (Maha Ashtami).",
    ),
    (6, 9): (
        "Maha Navami",
        "festival",
        "sunrise",
        "Ninth day of Sharad Navratri honoring Goddess Durga.",
    ),
    (6, 10): (
        "Dussehra (Vijayadashami)",
        "festival",
        "aparahna",
        "Victory of good over evil (Aparahna Dashami).",
    ),
    (6, 15): (
        "Sharad Purnima",
        "festival",
        "moonrise",
        "Sacred harvest full moon night.",
    ),
    (6, 19): (
        "Karwa Chauth",
        "vrat",
        "moonrise",
        "Fasting observance for marital wellbeing (Chandrodaya Chaturthi).",
    ),
    (6, 28): (
        "Dhanteras",
        "festival",
        "pradosh",
        "Auspicious start of Diwali festivities honoring prosperity & health.",
    ),
    (6, 30): (
        "Diwali (Lakshmi Puja)",
        "festival",
        "pradosh",
        "Festival of lights celebrating Goddess Lakshmi and Lord Rama.",
    ),
    (7, 1): (
        "Govardhan Puja / Bestu Varas",
        "festival",
        "sunrise",
        "Govardhan worship and Gujarati New Year.",
    ),
    (7, 2): (
        "Bhai Dooj",
        "festival",
        "sunrise",
        "Celebration of the bond between brothers and sisters.",
    ),
    (7, 6): (
        "Chhath Puja (Sandhya Arghya)",
        "festival",
        "sunset",
        "Ancient festival of gratitude to the Sun God (Surya).",
    ),
    (7, 15): (
        "Dev Deepawali / Kartik Purnima",
        "festival",
        "pradosh",
        "Sacred full moon festival of lights.",
    ),
    (9, 15): (
        "Pausha Purnima",
        "vrat",
        "sunrise",
        "Sacred full moon day of Pausha month.",
    ),
    (10, 5): (
        "Vasant Panchami",
        "festival",
        "purvahna",
        "Festival welcoming spring and honoring Goddess Saraswati.",
    ),
    (10, 29): (
        "Maha Shivaratri",
        "festival",
        "nishita",
        "Great sacred night honoring Lord Shiva (Nishita Chaturdashi).",
    ),
    (11, 15): (
        "Holika Dahan",
        "festival",
        "pradosh",
        "Sacred evening bonfire celebrating triumph of devotion.",
    ),
    (11, 16): (
        "Holi (Dhulandi)",
        "festival",
        "sunrise",
        "Festival of colors celebrated the morning after Holika Dahan.",
    ),
}

# Classical Muhurat rule sets (label, favorable tithis 1..15, nakshatra indices 0..26, weekdays)
# Nakshatra indices:
# 0 Ashwini, 1 Bharani, 2 Krittika, 3 Rohini, 4 Mrigashira, 5 Ardra, 6 Punarvasu, 7 Pushya,
# 8 Ashlesha, 9 Magha, 10 P.Phalguni, 11 U.Phalguni, 12 Hasta, 13 Chitra, 14 Swati,
# 15 Vishakha, 16 Anuradha, 17 Jyeshtha, 18 Mula, 19 P.Ashadha, 20 U.Ashadha, 21 Shravana,
# 22 Dhanishta, 23 Shatabhisha, 24 P.Bhadrapada, 25 U.Bhadrapada, 26 Revati
MUHURAT_RULES: Dict[str, Tuple[str, set[int], set[int], set[int]]] = {
    "marriage": (
        "Marriage (Vivah)",
        {1, 2, 3, 5, 6, 7, 8, 10, 11, 12, 13, 15},
        {3, 4, 9, 11, 12, 14, 16, 18, 20, 25, 26},
        {0, 1, 2, 3, 4, 5, 6},  # Muhurta Chintamani permits all 7 weekdays under Shuddhi
    ),
    "griha_pravesh": (
        "Housewarming (Griha Pravesh)",
        {2, 3, 5, 6, 7, 10, 11, 12, 13},
        {3, 4, 11, 13, 16, 20, 25, 26},
        {0, 2, 3, 4, 5},  # Mon, Wed, Thu, Fri, Sat
    ),
    "vehicle": (
        "Vehicle Purchase",
        {1, 2, 3, 5, 6, 7, 10, 11, 12, 13, 15},
        {0, 3, 4, 6, 7, 12, 13, 14, 16, 21, 22, 23, 26},
        {0, 2, 3, 4, 6},  # Mon, Wed, Thu, Fri, Sun
    ),
    "business": (
        "Business / Property",
        {1, 2, 3, 5, 6, 7, 10, 11, 12, 13, 15},
        {0, 3, 4, 6, 7, 11, 12, 13, 14, 16, 20, 21, 22, 25, 26},
        {0, 2, 3, 4},  # Mon, Wed, Thu, Fri
    ),
    "naming": (
        "Naming Ceremony (Namkaran)",
        {1, 2, 3, 5, 6, 7, 10, 11, 12, 13, 15},
        {0, 3, 4, 6, 7, 11, 12, 14, 16, 20, 21, 22, 23, 25, 26},
        {0, 2, 3, 4},  # Mon, Wed, Thu, Fri
    ),
}
