# Flight Booking Dialogue Agent

A small frame-based dialogue agent for travel requests (flights, hotels, restaurants), built with Python and Streamlit.

No LLM and no external API: the agent understands the conversation with regular expressions, a fuzzy city matcher, and a hand-written inventory of flights, hotels and restaurants.

**Live demo:** https://flight-booking-dialogue-agent.streamlit.app

## What it does

You type a request in plain language, for example:

```
You: I need a flight from Cairo to Dubai after 6 pm on Friday
Bot: What is your preferred airline?
You: any
Bot: Flight  Origin  Destination  Day       Time  Airline       Price
     EK926   cairo   dubai        friday    19:45 Emirates      $340
     MS905   cairo   dubai        friday    21:30 EgyptAir      $295
```

It then keeps going for the rest of the trip:

```
You: I also need a hotel in Dubai for 2 nights, 5 stars
Bot: Dubai Marina Hotel | Dubai | 2+ nights | 5 stars
You: Find me a restaurant in Cairo with italian food for 4 people
Bot: Little Italy | Cairo | Italian | seats 12
```

Flights print as a fixed-width table so the columns line up in a monospace font. Hotels and restaurants print as one line each.

## The frame-based approach

The agent is a classic frame (slot-filling) system. There is no model deciding what to do; the control loop is short and readable:

1. **Detect the frame.** Each frame has a list of hint words. "flight", "fly", "airport", "from" point at the flight frame, "hotel", "stay", "nights" at the hotel frame, "restaurant", "dinner", "cuisine" at the restaurant frame. If nothing matches, the current frame stays, which is what lets a bare answer like "friday" or "any" continue the conversation.
2. **Extract slots.** Every turn tries to fill every slot the frame has, not only the one being asked about, so one sentence can fill several slots at once.
3. **Ask for the first empty slot.** If anything is missing, the agent asks the matching question and remembers which slot it is waiting for, so a bare answer can be interpreted correctly.
4. **Answer.** When no slot is empty, the frame is queried against the inventory and the result is returned.

The frames and their slots:

| Frame | Slots |
| --- | --- |
| flight | origin, dest, date, time, airline |
| hotel | city, nights, stars |
| restaurant | city, cuisine, people |

### How slots are read

- **Cities** are matched against a fixed list (Cairo, Dubai, London, Paris, Riyadh, Jeddah, Istanbul, Doha, Rome, Alexandria), with a fuzzy fallback (`difflib`) for typos.
- **Dates** are weekdays only.
- **Times** become a small comparison object: `after`, `before` or `at`, in minutes. "after 6 pm", "before noon", "around 20:00", "morning", "evening" and "any" are all understood. An `at` time matches flights within one hour either side.
- **Airlines** match a name list; "any", "no preference" and "whatever" are accepted as a wildcard.
- **Numbers** fill nights, stars and party size, both from a full sentence ("2 nights, 5 stars") and as a bare answer ("3").

## The data

The inventory lives at the top of `app.py`: 10 flights (Cairo to Dubai, London, Doha and Istanbul), 4 hotels and 4 restaurants. Each row is a plain tuple, so the data is easy to extend.

## Run it locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the local URL Streamlit prints, usually http://localhost:8501.

## The desktop original

The app started as a Tkinter desktop program, kept unchanged in `original/flight_agent_gui.py`:

```bash
python original/flight_agent_gui.py
```

It runs the same `FlightDialogueAgent` class with a Tkinter chat window. The Streamlit app is a port of that program: same constants, same agent class, same reply strings, with the Tkinter window replaced by a chat UI and session state.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit app and the dialogue agent |
| `requirements.txt` | Dependencies |
| `original/flight_agent_gui.py` | The original Tkinter desktop version |
| `.gitignore` | Python and Streamlit ignores |
