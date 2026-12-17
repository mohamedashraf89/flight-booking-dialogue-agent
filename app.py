import difflib
import re

import streamlit as st


CITIES = [
    "cairo", "dubai", "london", "paris", "riyadh", "jeddah",
    "istanbul", "doha", "rome", "alexandria",
]
WEEKDAYS = [
    "monday", "tuesday", "wednesday", "thursday",
    "friday", "saturday", "sunday",
]
AIRLINES = {
    "egyptair": "EgyptAir",
    "emirates": "Emirates",
    "qatar": "Qatar Airways",
    "qatar airways": "Qatar Airways",
    "turkish": "Turkish Airlines",
    "turkish airlines": "Turkish Airlines",
    "saudia": "Saudia",
    "air arabia": "Air Arabia",
}
FRAME_HINTS = {
    "flight": ("flight", "fly", "plane", "airport", "from", "airline", "destination"),
    "hotel": ("hotel", "room", "stay", "night", "nights", "stars"),
    "restaurant": ("restaurant", "dinner", "lunch", "cuisine", "table", "people"),
}

FLIGHT_QUESTIONS = {
    "origin": "What city are you leaving from?",
    "dest": "Where are you going?",
    "date": "What day would you like to leave?",
    "time": "What time would you like to leave?",
    "airline": "What is your preferred airline?",
}

HOTEL_QUESTIONS = {
    "city": "In which city do you need a hotel?",
    "nights": "How many nights will you stay?",
    "stars": "How many stars would you prefer?",
}

RESTAURANT_QUESTIONS = {
    "city": "In which city do you need a restaurant?",
    "cuisine": "What cuisine would you prefer?",
    "people": "How many people will be dining?",
}

FLIGHTS = [
    ("EG901", "cairo", "dubai", "friday", "07:30", "EgyptAir", 310),
    ("EK928", "cairo", "dubai", "friday", "14:15", "Emirates", 355),
    ("EK926", "cairo", "dubai", "friday", "19:45", "Emirates", 340),
    ("MS905", "cairo", "dubai", "friday", "21:30", "EgyptAir", 295),
    ("EK930", "cairo", "dubai", "saturday", "10:00", "Emirates", 330),
    ("MS777", "cairo", "london", "friday", "08:15", "EgyptAir", 420),
    ("MS779", "cairo", "london", "saturday", "13:00", "EgyptAir", 405),
    ("QR1301", "cairo", "doha", "friday", "09:00", "Qatar Airways", 260),
    ("QR1303", "cairo", "doha", "friday", "20:30", "Qatar Airways", 275),
    ("TK691", "cairo", "istanbul", "friday", "11:20", "Turkish Airlines", 230),
]

HOTELS = [
    ("Cairo Oasis", "cairo", 3, 4),
    ("Cairo Royal", "cairo", 5, 5),
    ("Dubai Marina Hotel", "dubai", 2, 5),
    ("London Central", "london", 4, 4),
]

RESTAURANTS = [
    ("Nile Kitchen", "cairo", "egyptian", 8),
    ("Little Italy", "cairo", "italian", 12),
    ("Dubai Dine", "dubai", "international", 10),
    ("London Table", "london", "british", 6),
]


def normalize(text):
    text = text.lower().replace("?", " ").replace("!", " ").replace(",", " ").replace(".", " ")
    return re.sub(r"\s+", " ", text).strip()


def hm(value):
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def fmt_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def closest_city(text):
    for city in CITIES:
        if re.search(rf"\b{city}\b", text):
            return city
    words = re.findall(r"[a-z]+", text)
    for word in words:
        if len(word) >= 4:
            matches = difflib.get_close_matches(word, CITIES, n=1, cutoff=0.8)
            if matches:
                return matches[0]
    return None


def parse_time(text, expecting=None):
    match = re.search(
        r"\b(after|before|at|around)?\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
        text,
    )
    if not match:
        if re.search(r"\b(any|anytime|no preference|whatever)\b", text):
            return {"op": "any", "minutes": None}
        if re.search(r"\bmorning\b", text):
            return {"op": "before", "minutes": 720}
        if re.search(r"\bafternoon\b", text):
            return {"op": "after", "minutes": 720}
        if re.search(r"\bevening\b", text):
            return {"op": "after", "minutes": 1080}
        if re.search(r"\bnoon\b", text):
            return {"op": "at", "minutes": 720}
        return None

    op = match.group(1)
    hour = int(match.group(2))
    minute = int(match.group(3) or 0)
    meridiem = match.group(4)

    if not (op or match.group(3) or meridiem or expecting == "time"):
        return None
    if hour > 23:
        return None
    if meridiem == "pm" and hour < 12:
        hour += 12
    elif meridiem == "am" and hour == 12:
        hour = 0
    elif not meridiem and not match.group(3) and 1 <= hour <= 6:
        hour += 12
    return {"op": op if op in ("after", "before") else "at", "minutes": hour * 60 + minute}


def detect_frame(text, current):
    text = normalize(text)
    for frame, hints in FRAME_HINTS.items():
        if any(re.search(rf"\b{re.escape(hint)}\b", text) for hint in hints):
            return frame
    if re.search(r"\b\d+\s*(nights?|stars?)\b", text):
        return "hotel"
    if re.search(r"\b\d+\s*(people|guests|persons)\b", text):
        return "restaurant"
    return current


class FlightDialogueAgent:
    def __init__(self):
        self.frames = {
            "flight": dict.fromkeys(("origin", "dest", "date", "time", "airline")),
            "hotel": dict.fromkeys(("city", "nights", "stars")),
            "restaurant": dict.fromkeys(("city", "cuisine", "people")),
        }
        self.current = "flight"
        self.expecting = None

    def reset(self):
        self.__init__()

    def extract_flight_slots(self, text, expecting=None):
        slots = {}
        origin = re.search(r"\bfrom\s+([a-z]+)\b", text)
        dest = re.search(r"\b(?:to|towards)\s+([a-z]+)\b", text)
        if origin and origin.group(1) in CITIES:
            slots["origin"] = origin.group(1)
        if dest and dest.group(1) in CITIES:
            slots["dest"] = dest.group(1)
        if expecting in ("origin", "dest"):
            city = closest_city(text)
            if city:
                slots[expecting] = city

        for day in WEEKDAYS:
            if re.search(rf"\b{day}\b", text):
                slots["date"] = day
                break

        time_slot = parse_time(text, expecting)
        if time_slot and not (time_slot["op"] == "any" and self.frames[self.current]["time"]):
            slots["time"] = time_slot

        for name in sorted(AIRLINES, key=len, reverse=True):
            if re.search(rf"\b{re.escape(name)}\b", text):
                slots["airline"] = AIRLINES[name]
                break
        if expecting == "airline" and re.search(r"\b(any|anything|no preference|whatever)\b", text):
            slots["airline"] = "any"
        return slots

    def extract_slots(self, text):
        text = normalize(text)
        frame = self.frames[self.current]
        if self.current == "flight":
            found = self.extract_flight_slots(text, self.expecting)
        elif self.current == "hotel":
            found = {}
            city = closest_city(text)
            if city:
                found["city"] = city
            if re.search(r"\b(star|stars)\b", text):
                match = re.search(r"\b([1-5])\s*(?:star|stars)\b", text)
                if match:
                    found["stars"] = int(match.group(1))
            nights = re.search(r"\b(\d+)\s*(?:night|nights)\b", text)
            if nights:
                found["nights"] = int(nights.group(1))
            elif self.expecting == "nights":
                match = re.search(r"\b(\d+)\b", text)
                if match:
                    found["nights"] = int(match.group(1))
        else:
            found = {}
            city = closest_city(text)
            if city:
                found["city"] = city
            cuisines = ("egyptian", "italian", "international", "british", "chinese", "indian")
            for cuisine in cuisines:
                if re.search(rf"\b{cuisine}\b", text):
                    found["cuisine"] = cuisine
                    break
            people = re.search(r"\b(\d+)\s*(?:people|guests|persons)\b", text)
            if people:
                found["people"] = int(people.group(1))
            elif self.expecting == "people":
                match = re.search(r"\b(\d+)\b", text)
                if match:
                    found["people"] = int(match.group(1))

        frame.update({key: value for key, value in found.items() if value is not None})

    def first_missing(self):
        names = {
            "flight": ("origin", "dest", "date", "time", "airline"),
            "hotel": ("city", "nights", "stars"),
            "restaurant": ("city", "cuisine", "people"),
        }
        frame = self.frames[self.current]
        return next((name for name in names[self.current] if frame[name] is None), None)

    def query(self):
        frame = self.frames[self.current]
        if self.current == "flight":
            results = FLIGHTS
            results = [row for row in results if not frame["origin"] or row[1] == frame["origin"]]
            results = [row for row in results if not frame["dest"] or row[2] == frame["dest"]]
            results = [row for row in results if not frame["date"] or row[3] == frame["date"]]
            time_slot = frame["time"]
            if time_slot and time_slot["op"] != "any":
                dep = hm
                if time_slot["op"] == "after":
                    results = [row for row in results if dep(row[4]) >= time_slot["minutes"]]
                elif time_slot["op"] == "before":
                    results = [row for row in results if dep(row[4]) <= time_slot["minutes"]]
                else:
                    results = [
                        row for row in results
                        if abs(dep(row[4]) - time_slot["minutes"]) <= 60
                    ]
            if frame["airline"] and frame["airline"] != "any":
                results = [row for row in results if row[5] == frame["airline"]]

            if not results:
                return "Sorry, no flights match your request."
            lines = ["Flight  Origin  Destination  Day       Time  Airline       Price"]
            lines += [
                f"{row[0]:<7} {row[1]:<7} {row[2]:<12} {row[3]:<9} {row[4]:<5} {row[5]:<13} ${row[6]}"
                for row in results
            ]
            return "\n".join(lines)

        if self.current == "hotel":
            results = [
                row for row in HOTELS
                if row[1] == frame["city"] and row[2] >= frame["nights"] and row[3] >= frame["stars"]
            ]
            if not results:
                return "Sorry, no hotels match your request."
            return "\n".join(
                f"{name} | {city.title()} | {nights}+ nights | {stars} stars"
                for name, city, nights, stars in results
            )

        results = [
            row for row in RESTAURANTS
            if row[1] == frame["city"]
            and row[2] == frame["cuisine"]
            and row[3] >= frame["people"]
        ]
        if not results:
            return "Sorry, no restaurants match your request."
        return "\n".join(
            f"{name} | {city.title()} | {cuisine.title()} | seats {seats}"
            for name, city, cuisine, seats in results
        )

    def reply(self, text):
        text = normalize(text)
        detected = detect_frame(text, self.current)
        if detected != self.current:
            self.current = detected
            self.expecting = None

        self.extract_slots(text)
        missing = self.first_missing()
        if missing is None:
            return self.query()

        questions = {
            "flight": FLIGHT_QUESTIONS,
            "hotel": HOTEL_QUESTIONS,
            "restaurant": RESTAURANT_QUESTIONS,
        }
        self.expecting = missing
        return questions[self.current][missing]


st.set_page_config(page_title="Frame-Based Dialogue Agent", layout="centered")
st.markdown(
    """
    <style>
    .stApp {
        background: #f5f7fa;
        color: #172033;
    }

    [data-testid="stAppViewContainer"] .main .block-container {
        max-width: 820px;
        padding: 2.5rem 1.5rem 7rem;
    }

    h1 {
        font-size: clamp(2rem, 4vw, 2.8rem);
        font-weight: 650;
        letter-spacing: -0.04em;
        padding-bottom: 0.1rem;
    }

    [data-testid="stChatMessage"] {
        background: #ffffff;
        border: 1px solid #e5e9f0;
        border-radius: 18px;
        margin-bottom: 0.75rem;
        padding: 0.85rem 1rem;
    }

    [data-testid="stChatMessage"] p {
        line-height: 1.55;
    }

    [data-testid="stChatMessage"] pre {
        background: transparent;
        border: 0;
        margin: 0;
        overflow-x: auto;
        padding: 0;
        white-space: pre;
    }

    [data-testid="stChatInput"] textarea {
        border-color: #d7dee8;
        border-radius: 14px;
    }

    [data-testid="stChatInput"] textarea:focus {
        border-color: #0f83fd;
        box-shadow: 0 0 0 1px #0f83fd;
    }

    @media (max-width: 640px) {
        [data-testid="stAppViewContainer"] .main .block-container {
            padding: 1.5rem 0.8rem 6rem;
        }

        [data-testid="stChatMessage"] {
            border-radius: 14px;
            padding: 0.7rem 0.8rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "agent" not in st.session_state:
    st.session_state.agent = FlightDialogueAgent()
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Hi! I can help with flights, hotels, or restaurants."}
    ]

header, new_chat = st.columns([5, 1], vertical_alignment="center")
with header:
    st.title("Travel Assistant")
with new_chat:
    if st.button("New chat"):
        st.session_state.agent.reset()
        st.session_state.messages = [
            {"role": "assistant", "content": "Hi! I can help with flights, hotels, or restaurants."}
        ]
        st.rerun()

st.caption(f"Current conversation: {st.session_state.agent.current.title()}")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            st.text(message["content"])
        else:
            st.write(message["content"])

prompt = st.chat_input("Type your message...")
if prompt and prompt.strip():
    message = prompt.strip()
    st.session_state.messages.append({"role": "user", "content": message})
    reply = st.session_state.agent.reply(message)
    st.session_state.messages.append({"role": "assistant", "content": reply})
    st.rerun()
