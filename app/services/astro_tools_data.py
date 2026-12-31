from typing import Dict, List, Literal, Tuple

# ── Feature 2: Kaal Sarp Types (by Rahu House 1..12) ────────────────────────
KAAL_SARP_TYPES: Dict[int, str] = {
    1: "Anant Kaal Sarp",
    2: "Kulik Kaal Sarp",
    3: "Vasuki Kaal Sarp",
    4: "Shankhpal Kaal Sarp",
    5: "Padma Kaal Sarp",
    6: "Mahapadma Kaal Sarp",
    7: "Takshak Kaal Sarp",
    8: "Karkotak Kaal Sarp",
    9: "Shankhchud Kaal Sarp",
    10: "Ghatak Kaal Sarp",
    11: "Vishdhar Kaal Sarp",
    12: "Sheshnag Kaal Sarp",
}

# ── Feature 3: Numerology Lookup Tables ─────────────────────────────────────
CHALDEAN_MAP: Dict[str, int] = {
    "A": 1, "I": 1, "J": 1, "Q": 1, "Y": 1,
    "B": 2, "K": 2, "R": 2,
    "C": 3, "G": 3, "L": 3, "S": 3,
    "D": 4, "M": 4, "T": 4,
    "E": 5, "H": 5, "N": 5, "X": 5,
    "U": 6, "V": 6, "W": 6,
    "O": 7, "Z": 7,
    "F": 8, "P": 8,
}

PYTHAGOREAN_MAP: Dict[str, int] = {
    "A": 1, "J": 1, "S": 1,
    "B": 2, "K": 2, "T": 2,
    "C": 3, "L": 3, "U": 3,
    "D": 4, "M": 4, "V": 4,
    "E": 5, "N": 5, "W": 5,
    "F": 6, "O": 6, "X": 6,
    "G": 7, "P": 7, "Y": 7,
    "H": 8, "Q": 8, "Z": 8,
    "I": 9, "R": 9,
}

NUMBER_PLANET: Dict[int, str] = {
    1: "Sun",
    2: "Moon",
    3: "Jupiter",
    4: "Rahu",
    5: "Mercury",
    6: "Venus",
    7: "Ketu",
    8: "Saturn",
    9: "Mars",
}

# Classic Vedic Numerology friendly / avoid numbers (for Driver 1..9)
NUMBER_COMPATIBILITY: Dict[int, Tuple[List[int], List[int]]] = {
    1: ([1, 2, 3, 5, 9], [6, 8]),
    2: ([1, 2, 3, 5], [4, 8, 9]),
    3: ([1, 2, 3, 5, 9], [6]),
    4: ([1, 5, 6, 7], [2, 4, 8, 9]),
    5: ([1, 2, 3, 5, 6], [8]),
    6: ([3, 5, 6, 7, 8], [1, 2]),
    7: ([1, 3, 4, 5, 6], [2]),
    8: ([3, 5, 6, 7], [1, 2, 4, 8, 9]),
    9: ([1, 2, 3, 5, 9], [4, 8]),
}

# Number metadata: (title, element, summary, strengths, lucky_colors, lucky_days)
NUMBER_TRAITS: Dict[int, Tuple[str, str, str, List[str], List[str], List[str]]] = {
    1: (
        "The Leader",
        "Fire",
        "Independent, ambitious, and driven to initiate new paths.",
        ["Natural leadership", "Original thinking", "Strong willpower"],
        ["Gold", "Saffron", "Warm Orange"],
        ["Sunday", "Monday"],
    ),
    2: (
        "The Peacemaker",
        "Water",
        "Gentle, intuitive, cooperative, and emotionally perceptive.",
        ["Diplomacy", "Empathy", "Creative sensitivity"],
        ["White", "Silver", "Cream"],
        ["Monday", "Friday"],
    ),
    3: (
        "The Mentor",
        "Wood",
        "Wise, expressive, optimistic, and gifted in communication or teaching.",
        ["Clarity of speech", "Big-picture wisdom", "Growth mindset"],
        ["Yellow", "Mustard", "Soft Gold"],
        ["Thursday", "Tuesday"],
    ),
    4: (
        "The Builder",
        "Wood / Earth",
        "Practical, unconventional, resilient, and focused on solid systems.",
        ["Strategic planning", "Technical focus", "Determination"],
        ["Steel Blue", "Grey", "Khaki"],
        ["Saturday", "Sunday"],
    ),
    5: (
        "The Communicator",
        "Earth",
        "Adaptable, quick-witted, commercial, and drawn to freedom and movement.",
        ["Versatility", "Business sense", "Networking"],
        ["Emerald Green", "Mint", "White"],
        ["Wednesday", "Friday"],
    ),
    6: (
        "The Nurturer",
        "Metal",
        "Charming, artistic, family-oriented, and drawn to harmony and comfort.",
        ["Aesthetics", "Warm hospitality", "Balanced judgment"],
        ["Rose Pink", "White", "Light Blue"],
        ["Friday", "Wednesday"],
    ),
    7: (
        "The Seeker",
        "Metal",
        "Analytical, philosophical, private, and guided by deep inner intuition.",
        ["Research ability", "Spiritual depth", "Sharp insight"],
        ["Off-White", "Light Green", "Earth Brown"],
        ["Monday", "Thursday"],
    ),
    8: (
        "The Achiever",
        "Earth",
        "Disciplined, patient, karmic, and built for steady long-term mastery.",
        ["Endurance", "Justice & ethics", "Large-scale execution"],
        ["Royal Indigo", "Navy", "Dark Blue"],
        ["Saturday", "Wednesday"],
    ),
    9: (
        "The Humanitarian",
        "Fire",
        "Courageous, generous, passionate, and motivated by meaningful impact.",
        ["Bold energy", "Protective spirit", "Resilience"],
        ["Coral Red", "Maroon", "Warm Pink"],
        ["Tuesday", "Thursday"],
    ),
}

# Authentic Lo Shu Grid 3x3 layout: (number, row, col, element)
LO_SHU_LAYOUT: List[Tuple[int, int, int, str]] = [
    (4, 0, 0, "Wood"),
    (9, 0, 1, "Fire"),
    (2, 0, 2, "Earth"),
    (3, 1, 0, "Wood"),
    (5, 1, 1, "Earth"),
    (7, 1, 2, "Metal"),
    (8, 2, 0, "Earth"),
    (1, 2, 1, "Water"),
    (6, 2, 2, "Metal"),
]

# All 8 Classic Lo Shu Planes (Arrows / Raj Yogas)
LO_SHU_PLANES: List[
    Tuple[str, str, Literal["horizontal", "vertical", "diagonal"], List[int], str]
] = [
    (
        "mental",
        "Mental Plane",
        "horizontal",
        [4, 9, 2],
        "Sharp memory, logic, and clarity of thought.",
    ),
    (
        "emotional",
        "Emotional Plane",
        "horizontal",
        [3, 5, 7],
        "Balance of heart, intuition, and spiritual warmth.",
    ),
    (
        "practical",
        "Practical Plane",
        "horizontal",
        [8, 1, 6],
        "Strong execution, financial grounding, and realism.",
    ),
    (
        "thought",
        "Thought Plane",
        "vertical",
        [4, 3, 8],
        "Deep planning, visualization, and creative discipline.",
    ),
    (
        "will",
        "Will Plane",
        "vertical",
        [9, 5, 1],
        "Strong determination, perseverance, and bounce-back power.",
    ),
    (
        "action",
        "Action Plane",
        "vertical",
        [2, 7, 6],
        "Quick decision-making, adaptability, and follow-through.",
    ),
    (
        "golden",
        "Golden Yog (Success)",
        "diagonal",
        [4, 5, 6],
        "Rare wealth, leadership, and steady rise in life.",
    ),
    (
        "silver",
        "Silver Yog (Property)",
        "diagonal",
        [2, 5, 8],
        "Stability, real-estate luck, and grounded family growth.",
    ),
]

MISSING_NUMBER_MEANINGS: Dict[int, Tuple[str, str]] = {
    1: (
        "Self-expression and assertiveness may take extra conscious practice.",
        "Keep a small water fountain/bowl in the North or offer morning sunlight gratitude.",
    ),
    2: (
        "Patience, sensitivity, and teamwork may need deliberate attention.",
        "Stay hydrated, keep calm routines, and wear white/silver occasionally.",
    ),
    3: (
        "Planning and creative confidence can feel scattered at times.",
        "Keep a daily journal and place indoor green plants in the East.",
    ),
    4: (
        "Discipline, organization, and clutter management require steady habits.",
        "Keep workspaces tidy and break big goals into weekly checklists.",
    ),
    5: (
        "Flexibility, balance, and adapting to sudden change can feel harder.",
        "Practice slow breathing daily and favor green tones in your workspace.",
    ),
    6: (
        "Work–life warmth, family connection, or trusting support may need effort.",
        "Prioritize quality family time and wear a metallic watch or crisp white tones.",
    ),
    7: (
        "Inner trust and learning from setbacks can take longer to mature.",
        "Spend 10 quiet minutes reflecting/meditating daily to sharpen intuition.",
    ),
    8: (
        "Financial patience and detail-oriented saving may need structure.",
        "Track expenses monthly and finish pending duties calmly without shortcuts.",
    ),
    9: (
        "Ambition and recognizing others' needs may feel uneven.",
        "Engage in regular physical exercise and small acts of service or charity.",
    ),
}

REPEATED_NUMBER_MEANINGS: Dict[int, str] = {
    1: "Strong communication and independence; avoid stubbornness when repeated 3+ times.",
    2: "Heightened intuition and sensitivity; avoid overthinking moods.",
    3: "Rich imagination and wit; channel energy so ideas actually finish.",
    4: "Hard-working and structured mind; balance routines with rest.",
    5: "Restless drive and adaptability; keep commitments grounded.",
    6: "Deep devotion to family and aesthetics; avoid over-controlling comfort.",
    7: "Strong analytical and spiritual mind; avoid emotional isolation.",
    8: "High endurance and focus on results; remember patience pays best.",
    9: "Intense energy, empathy, and idealism; pace your emotional bandwidth.",
}
