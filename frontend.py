
import hashlib
import html
import uuid

import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000/transcribe"
REQUEST_TIMEOUT = 180

st.set_page_config(
    page_title="Kural AI | Tamil Hospital Voice Support",
    page_icon="🏥",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------
# SESSION MANAGEMENT
# ---------------------------------------------------------

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "result" not in st.session_state:
    st.session_state.result = None

if "audio_id" not in st.session_state:
    st.session_state.audio_id = None

SERVICES = [
    ("Appointments", "Book or ask about a hospital visit."),
    ("Departments", "Find the department you need."),
    ("Doctors", "Ask about doctors and specialists."),
    ("Hospital timings", "Check working and visiting hours."),
    ("Billing", "Understand bills and payment options."),
    ("Insurance", "Ask about cover and cashless services."),
    ("Medical reports", "Learn how to collect your reports."),
    ("Contact", "Get hospital contact information."),
]

# ---------------------------------------------------------
# DESIGN
# ---------------------------------------------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Mukta+Malar:wght@400;500;700;800&display=swap');

.stApp, .stApp h1, .stApp h2, .stApp h3,
.stApp p, .stApp label, .stApp button {
    font-family: 'Mukta Malar', sans-serif;
}

.block-container {
    max-width: 860px;
    padding-top: 3rem;
}

/* HERO */

.hero {
    background: #0F3D4A;
    border-radius: 16px;
    padding: 32px;
    border-bottom: 6px solid #E0A526;
}

.hero h1 {
    color: #FFFFFF !important;
    font-size: 2.2rem;
    margin: 0;
    padding: 0;
}

.hero p {
    color: #E3F2F2 !important;
    font-size: 1.05rem;
    margin: 10px 0 0;
    max-width: 60ch;
}

/* EMERGENCY NOTICE */

.urgent {
    background: #FDEDEA;
    border-left: 5px solid #B83227;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 16px 0 8px;
    color: #6F241D !important;
}

.urgent a {
    color: #B83227 !important;
    font-weight: 800;
}

/* SERVICES */

.services {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    column-gap: 24px;
}

.service {
    border-top: 1px solid #CBD8DE;
    padding: 12px 0 16px;
}

.service b {
    display: block;
    color: #0F3D4A !important;
}

.service span {
    color: #52667A !important;
    font-size: 0.9rem;
}

/* RESULT CARDS */

.result {
    background: #FFFFFF !important;
    border: 1px solid #D5E0E5;
    border-radius: 12px;
    padding: 18px 20px;
    margin-bottom: 12px;
}

.result h4 {
    margin: 0 0 6px;
    padding: 0;
    color: #12706B !important;
    font-size: 0.95rem;
}

.result div {
    color: #172F45 !important;
    font-size: 1.05rem;
    line-height: 1.8;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}

/* FOOTER */

.footer {
    color: #52667A !important;
    text-align: center;
    font-size: 0.85rem;
    border-top: 1px solid #D5E0E5;
    padding-top: 20px;
    margin-top: 32px;
}

/* MAIN BACKGROUND */

.stApp,
[data-testid="stHeader"] {
    background: #F4F7FA !important;
    color: #142B45 !important;
}

.stApp h2,
.stApp h3,
.stApp label,
.stApp label p,
[data-testid="stCaptionContainer"] p,
[data-testid="stWidgetLabel"] p {
    color: #142B45 !important;
}

/* TABS */

[data-testid="stTab"] p,
button[data-baseweb="tab"] p {
    color: #142B45 !important;
    font-weight: 700 !important;
}

/* FILE UPLOADER */

[data-testid="stFileUploaderDropzone"] {
    background: #FFFFFF !important;
    border: 1px solid #9DB3BF !important;
}

[data-testid="stFileUploader"] span,
[data-testid="stFileUploader"] small,
[data-testid="stFileUploader"] p {
    color: #142B45 !important;
}

[data-testid="stFileUploader"] button {
    background: #FFFFFF !important;
    color: #0F3D4A !important;
    border: 1px solid #12706B !important;
}

/* BUTTONS */

.stButton button {
    background: #12706B !important;
    border-color: #12706B !important;
}

.stButton button p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

.stButton button:disabled {
    background: #D5E0E5 !important;
    border-color: #D5E0E5 !important;
}

.stButton button:disabled p {
    color: #3F5366 !important;
}

/* -----------------------------------------------
   ALERT COLOURS - IMPORTANT VISIBILITY FIX
------------------------------------------------ */

/* All Streamlit alert containers */

[data-testid="stAlert"] {
    border-radius: 10px !important;
    padding: 14px 16px !important;
    border: 1px solid #D5E0E5 !important;
}

/* Force alert text and icons to remain visible */

[data-testid="stAlert"] p,
[data-testid="stAlert"] div,
[data-testid="stAlert"] span,
[data-testid="stAlert"] strong,
[data-testid="stAlert"] svg {
    color: #142B45 !important;
    fill: #142B45 !important;
    opacity: 1 !important;
}

/* Warning - Human support escalation */

[data-testid="stAlert"][kind="warning"] {
    background: #FFF1D6 !important;
    border: 1px solid #D99A27 !important;
    border-left: 6px solid #C17A00 !important;
}

[data-testid="stAlert"][kind="warning"] p,
[data-testid="stAlert"][kind="warning"] div,
[data-testid="stAlert"][kind="warning"] span {
    color: #593900 !important;
    font-weight: 600 !important;
}

/* Info - Escalation status */

[data-testid="stAlert"][kind="info"] {
    background: #DDF3F1 !important;
    border: 1px solid #167F7A !important;
    border-left: 6px solid #167F7A !important;
}

[data-testid="stAlert"][kind="info"] p,
[data-testid="stAlert"][kind="info"] div,
[data-testid="stAlert"][kind="info"] span {
    color: #104B48 !important;
    font-weight: 600 !important;
}

/* Error - Emergency */

[data-testid="stAlert"][kind="error"] {
    background: #FDEDEA !important;
    border: 1px solid #D98A80 !important;
    border-left: 6px solid #B83227 !important;
}

[data-testid="stAlert"][kind="error"] p,
[data-testid="stAlert"][kind="error"] div,
[data-testid="stAlert"][kind="error"] span {
    color: #7A211B !important;
    font-weight: 700 !important;
}

/* AUDIO PLAYER */

[data-testid="stAudio"] {
    background: #FFFFFF !important;
    border-radius: 10px !important;
}

</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# BACKEND CONNECTION
# ---------------------------------------------------------

def ask_backend(audio, session_id):
    """Send audio and conversation session ID to FastAPI."""

    files = {
        "file": (
            audio.name,
            audio.getvalue(),
            audio.type or "application/octet-stream",
        )
    }

    form_data = {"session_id": session_id}

    try:
        response = requests.post(
            API_URL,
            files=files,
            data=form_data,
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()
        result = response.json()

    except requests.exceptions.ConnectionError:
        return None, (
            "The voice service is not reachable. "
            "Please try again, or ask at the help desk."
        )

    except requests.exceptions.Timeout:
        return None, (
            "This is taking too long. "
            "Please try a shorter recording."
        )

    except requests.exceptions.HTTPError as error:
        code = error.response.status_code
        return None, (
            f"The voice service could not process this audio "
            f"(error {code}). Please try again."
        )

    except (requests.exceptions.RequestException, ValueError):
        return None, (
            "The voice service sent an unreadable response. "
            "Please try again."
        )

    if not isinstance(result, dict):
        return None, "The voice service sent an unexpected response."

    return result, None


# ---------------------------------------------------------
# RESULT DISPLAY
# ---------------------------------------------------------

def result_card(title, text):
    """Display a safely escaped result card."""

    st.html(
        f'<div class="result">'
        f'<h4>{html.escape(str(title))}</h4>'
        f'<div>{html.escape(str(text))}</div>'
        f'</div>'
    )


@st.cache_data(show_spinner=False, max_entries=50)
def get_speech(text, language):
    """Generate voice audio from the backend."""

    response = requests.post(
        API_URL.replace("/transcribe", "/speak"),
        json={
            "text": text,
            "language": language,
        },
        timeout=30,
    )

    response.raise_for_status()
    return response.content


def show_result(result):
    """Display transcript, answer, escalation and voice output."""

    response_source = result.get("response_source", "")
    escalation_required = result.get("escalation_required", False)

    # Emergency has highest priority.
    if response_source == "emergency_priority":
        st.error(
            "**This may be an emergency. Call 108 or go to the "
            "nearest emergency department now. Do not wait "
            "for an AI response.**",
            icon="🚨",
        )

    # Human support escalation.
    elif escalation_required or response_source == "human_escalation":
        st.warning(
            "Your question needs assistance from hospital support staff. "
            "Please contact the hospital help desk. "
            "If this is urgent, do not wait for a response from Kural AI.",
            icon="👩‍⚕️",
        )

        escalation_status = result.get(
            "escalation_status",
            "pending",
        )

        st.info(
            f"Human support request status: {escalation_status}"
        )

        # Display staff summary if returned by backend.
        handoff = result.get("staff_handoff")

        if handoff:
            with st.expander("Hospital staff handoff details"):
                st.write(handoff.get("summary", ""))
                st.write(
                    "Escalation reasons:",
                    ", ".join(handoff.get("escalation_reasons", [])),
                )

    result_card(
        "Your question",
        result.get("transcript") or "No transcript available.",
    )

    result_card(
        "Kural AI's answer",
        result.get("reply") or "No response available.",
    )

    # Voice response.
    if result.get("reply"):
        try:
            speech = get_speech(
                result["reply"],
                result.get("reply_language") or "ta",
            )

            st.audio(
                speech,
                format="audio/wav",
                autoplay=True,
            )

        except requests.exceptions.RequestException:
            st.caption(
                "Voice reply is unavailable. "
                "Please read the answer above."
            )


# ---------------------------------------------------------
# HEADER
# ---------------------------------------------------------

st.markdown("""
<div class="hero">
<h1>வணக்கம்! Welcome to Kural AI</h1>
<p>Ask your hospital questions by voice, in Tamil or English.</p>
</div>

<div class="urgent">
<b>Medical emergency?</b>
Call <a href="tel:108">108</a> or go to the nearest
emergency department. Do not wait for an AI response.
</div>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# NEW CONVERSATION
# ---------------------------------------------------------

if st.button("Start a new conversation", width="stretch"):
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.result = None
    st.session_state.audio_id = None
    st.rerun()


# ---------------------------------------------------------
# VOICE INPUT
# ---------------------------------------------------------

st.subheader("Ask your question")

record_tab, upload_tab = st.tabs([
    "🎙️ Record",
    "📁 Upload a file",
])

with record_tab:
    st.markdown(
        '<div style="color:#142B45;font-weight:700;font-size:1.1rem">'
        'Press the microphone and speak</div>',
        unsafe_allow_html=True,
    )

    recording = st.audio_input(
        "Press the microphone and speak",
        label_visibility="collapsed",
    )

with upload_tab:
    upload = st.file_uploader(
        "Choose a WAV, MP3 or M4A file",
        type=["wav", "mp3", "m4a"],
    )

    if upload:
        st.audio(upload)


# Uploaded file takes priority.
audio = upload or recording

audio_id = (
    hashlib.sha256(audio.getvalue()).hexdigest()
    if audio
    else None
)

# Clear old result when audio changes.
if st.session_state.audio_id != audio_id:
    st.session_state.audio_id = audio_id
    st.session_state.result = None

if upload and recording:
    st.caption(
        "The uploaded file will be sent. "
        "Remove it to send your recording instead."
    )


# ---------------------------------------------------------
# GET ANSWER
# ---------------------------------------------------------

if st.button(
    "Get answer",
    type="primary",
    width="stretch",
    disabled=audio is None,
):
    with st.spinner("Listening to your question..."):

        result, error = ask_backend(
            audio,
            st.session_state.session_id,
        )

    if error:
        st.session_state.result = None
        st.error(error)

    else:
        st.session_state.result = result


# Display latest answer.
if st.session_state.result is not None:
    show_result(st.session_state.result)


# ---------------------------------------------------------
# HOSPITAL SERVICES
# ---------------------------------------------------------

st.subheader("What you can ask about")

cards = "".join(
    f'<div class="service">'
    f'<b>{html.escape(title)}</b>'
    f'<span>{html.escape(description)}</span>'
    f'</div>'
    for title, description in SERVICES
)

st.markdown(
    f'<div class="services">{cards}</div>',
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# FOOTER
# ---------------------------------------------------------

st.markdown("""
<div class="footer">
<b>Kural AI</b>, Tamil hospital voice support<br>
For administrative information only.
Not a substitute for professional medical advice.
</div>
""", unsafe_allow_html=True)
