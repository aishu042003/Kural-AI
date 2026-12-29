
import hashlib
import html
import uuid

import requests
import streamlit as st


# =========================================================
# KURAL AI - TAMIL HOSPITAL VOICE SUPPORT
# COMPLETE FRONTEND
# =========================================================

API_URL = "http://127.0.0.1:8000/transcribe"
SPEAK_URL = "http://127.0.0.1:8000/speak"

REQUEST_TIMEOUT = 180
TTS_TIMEOUT = 60


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Kural AI | Tamil Hospital Voice Support",
    page_icon="🏥",
    layout="centered",
    initial_sidebar_state="collapsed",
)


# =========================================================
# SESSION STATE
# =========================================================

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "result" not in st.session_state:
    st.session_state.result = None

if "audio_id" not in st.session_state:
    st.session_state.audio_id = None


# =========================================================
# HOSPITAL SERVICES
# =========================================================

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


# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown(
    """
    <style>

    @import url(
        'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Noto+Sans+Tamil:wght@400;500;600;700;800&display=swap'
    );

    :root {
        --navy: #15324B;
        --teal: #087E83;
        --teal-dark: #075E63;
        --background: #F3F7FA;
        --white: #FFFFFF;
        --text: #172B3A;
        --muted: #526575;
        --border: #D6E1E8;
    }

    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background: #F3F7FA !important;
    }

    [data-testid="stHeader"] {
        background: #F3F7FA !important;
    }

    html, body, .stApp {
        font-family: 'Inter', 'Noto Sans Tamil', sans-serif !important;
    }

    .block-container {
        max-width: 880px !important;
        padding-top: 2rem !important;
        padding-bottom: 3rem !important;
    }

    .stApp h1,
    .stApp h2,
    .stApp h3,
    .stApp h4 {
        color: #15324B !important;
        font-weight: 800 !important;
    }

    .stApp p,
    .stApp li {
        color: #263D4F !important;
        font-size: 1rem !important;
        line-height: 1.8 !important;
    }

    /* HERO HEADER */

    .hero {
        background: linear-gradient(
            135deg,
            #15324B 0%,
            #087E83 100%
        );
        border-radius: 18px;
        padding: 34px 30px;
        border-bottom: 5px solid #D6A94B;
        box-shadow: 0 8px 24px rgba(21, 50, 75, 0.12);
        margin-bottom: 20px;
    }

    .hero h1 {
        color: #FFFFFF !important;
        font-size: 2.1rem !important;
        font-weight: 800 !important;
        line-height: 1.6 !important;
        margin: 0;
    }

    .hero p {
        color: #FFFFFF !important;
        font-size: 1.05rem !important;
        font-weight: 500 !important;
        margin: 12px 0 0;
        line-height: 1.8 !important;
    }

    /* EMERGENCY NOTICE */

    .urgent {
        background: #FFF1EF !important;
        border: 1px solid #E6A39C;
        border-left: 6px solid #B42318;
        border-radius: 10px;
        padding: 15px 18px;
        margin: 18px 0 22px;
        color: #741F19 !important;
        font-size: 0.98rem;
        line-height: 1.9 !important;
    }

    .urgent,
    .urgent * {
        color: #741F19 !important;
    }

    .urgent a {
        color: #A51D16 !important;
        font-weight: 800 !important;
        text-decoration: underline;
    }

    /* RESULT CARDS */

    .result {
        background: #FFFFFF !important;
        border: 1px solid #D6E1E8;
        border-left: 5px solid #087E83;
        border-radius: 12px;
        padding: 20px 22px;
        margin: 15px 0;
        box-shadow: 0 3px 12px rgba(21, 50, 75, 0.06);
    }

    .result h4 {
        color: #087E83 !important;
        font-size: 1rem !important;
        font-weight: 800 !important;
        margin: 0 0 10px;
        line-height: 1.7 !important;
    }

    .result-text {
        color: #172B3A !important;
        font-size: 1.08rem !important;
        font-weight: 500 !important;
        line-height: 2 !important;
        white-space: pre-wrap;
        overflow-wrap: anywhere;
    }

    /* STAFF HANDOFF */

    .handoff-card {
        background: #FFFFFF !important;
        border: 1px solid #C9D9E2 !important;
        border-left: 5px solid #087E83 !important;
        border-radius: 12px !important;
        padding: 20px !important;
        margin: 16px 0 !important;
        box-shadow: 0 3px 12px rgba(21, 50, 75, 0.06);
    }

    .handoff-title {
        display: block;
        background: #E6F2F3 !important;
        color: #123B50 !important;
        font-size: 15px !important;
        font-weight: 800 !important;
        padding: 13px 15px !important;
        border-radius: 7px !important;
        margin-bottom: 16px !important;
        line-height: 1.8 !important;
    }

    .handoff-body {
        color: #172B3A !important;
        font-size: 16px !important;
        font-weight: 500 !important;
        line-height: 2 !important;
        overflow-wrap: anywhere;
    }

    .handoff-reasons {
        color: #344B5E !important;
        font-size: 14px !important;
        line-height: 1.9 !important;
        margin-top: 15px !important;
        padding-top: 12px !important;
        border-top: 1px solid #D6E1E8 !important;
        overflow-wrap: anywhere;
    }

    .handoff-reasons strong {
        color: #075E63 !important;
        font-weight: 800 !important;
    }

    /* SERVICE CARDS */

    .services {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 14px;
        margin-top: 12px;
    }

    .service {
        background: #FFFFFF !important;
        border: 1px solid #D6E1E8 !important;
        border-left: 4px solid #087E83 !important;
        border-radius: 10px !important;
        padding: 17px 16px !important;
        min-height: 85px;
        box-shadow: 0 2px 7px rgba(21, 50, 75, 0.04);
    }

    .service b {
        display: block;
        color: #15324B !important;
        font-size: 1rem !important;
        font-weight: 800 !important;
        margin-bottom: 5px;
        line-height: 1.6 !important;
    }

    .service span {
        display: block;
        color: #526575 !important;
        font-size: 0.9rem !important;
        line-height: 1.7 !important;
    }

    /* TABS */

    button[data-baseweb="tab"] {
        color: #344B5E !important;
        font-weight: 700 !important;
        font-size: 1rem !important;
    }

    button[data-baseweb="tab"] p {
        color: #344B5E !important;
        font-weight: 700 !important;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: #087E83 !important;
        border-bottom-color: #087E83 !important;
    }

    button[data-baseweb="tab"][aria-selected="true"] p {
        color: #087E83 !important;
        font-weight: 800 !important;
    }

    /* WIDGET LABELS */

    [data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] label {
        color: #15324B !important;
        font-weight: 700 !important;
    }

    /* FILE UPLOADER */

    [data-testid="stFileUploaderDropzone"] {
        background: #FFFFFF !important;
        border: 1px dashed #7995A5 !important;
        border-radius: 12px !important;
    }

    [data-testid="stFileUploaderDropzone"] * {
        color: #263D4F !important;
    }

    [data-testid="stFileUploaderDropzone"] button {
        background: #E7F3F3 !important;
        border: 1px solid #087E83 !important;
        border-radius: 7px !important;
    }

    [data-testid="stFileUploaderDropzone"] button * {
        color: #075E63 !important;
        font-weight: 700 !important;
    }

    /* INPUT FIELDS */

    .stTextInput input,
    .stTextArea textarea,
    .stNumberInput input {
        color: #172B3A !important;
        background: #FFFFFF !important;
        border: 1px solid #9CB1BE !important;
        border-radius: 8px !important;
        font-size: 1rem !important;
    }

    /* BUTTONS */

    .stButton button {
        background: #087E83 !important;
        color: #FFFFFF !important;
        border: 1px solid #087E83 !important;
        border-radius: 9px !important;
        min-height: 46px;
        font-size: 1rem !important;
        font-weight: 700 !important;
    }

    .stButton button:hover {
        background: #075E63 !important;
        border-color: #075E63 !important;
    }

    .stButton button p {
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }

    /* AUDIO PLAYER */

    [data-testid="stAudio"] {
        background: #FFFFFF !important;
        border: 1px solid #D6E1E8;
        border-radius: 10px;
        padding: 8px;
    }

    /* FOOTER */

    .footer {
        text-align: center;
        color: #526575 !important;
        font-size: 0.88rem !important;
        line-height: 1.9 !important;
        border-top: 1px solid #D6E1E8;
        margin-top: 35px;
        padding-top: 22px;
    }

    .footer b {
        color: #15324B !important;
    }

    /* MOBILE */

    @media (max-width: 600px) {
        .block-container {
            padding: 1.2rem 1rem 2rem !important;
        }

        .hero {
            padding: 25px 20px;
        }

        .hero h1 {
            font-size: 1.65rem !important;
        }

        .services {
            grid-template-columns: 1fr;
        }

        .result {
            padding: 16px;
        }

        .handoff-card {
            padding: 15px !important;
        }
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# BACKEND CONNECTION
# =========================================================

def ask_backend(audio, session_id):
    """Send audio and session ID to FastAPI."""

    files = {
        "file": (
            audio.name,
            audio.getvalue(),
            audio.type or "application/octet-stream",
        )
    }

    form_data = {
        "session_id": session_id
    }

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

    except (
        requests.exceptions.RequestException,
        ValueError,
    ):
        return None, (
            "The voice service sent an unreadable response. "
            "Please try again."
        )

    if not isinstance(result, dict):
        return None, (
            "The voice service sent an unexpected response."
        )

    return result, None


# =========================================================
# RESULT CARD
# =========================================================

def result_card(title, text):
    """Display a safely escaped result card."""

    safe_title = html.escape(str(title))
    safe_text = html.escape(str(text))

    st.html(
        f"""
        <div class="result">
            <h4>{safe_title}</h4>
            <div class="result-text">{safe_text}</div>
        </div>
        """
    )


# =========================================================
# STAFF HANDOFF CARD
# =========================================================

def handoff_card(handoff):
    """Display hospital staff handoff details."""

    summary = html.escape(
        str(handoff.get("summary", ""))
    )

    reasons_list = handoff.get(
        "escalation_reasons",
        [],
    )

    if isinstance(reasons_list, list):
        reasons_text = ", ".join(
            str(item) for item in reasons_list
        )
    else:
        reasons_text = str(reasons_list)

    reasons = html.escape(reasons_text)

    st.html(
        f"""
        <div class="handoff-card">

            <div class="handoff-title">
                HOSPITAL STAFF HANDOFF DETAILS
            </div>

            <div class="handoff-body">
                {summary}
            </div>

            <div class="handoff-reasons">
                <strong>Escalation reasons:</strong>
                {reasons}
            </div>

        </div>
        """
    )


# =========================================================
# SARVAM TEXT-TO-SPEECH
# =========================================================

@st.cache_data(show_spinner=False, max_entries=50)
def get_speech(text, language):
    """Generate Tamil or English voice audio."""

    language = str(language or "ta").lower()

    if language.startswith("en"):
        language = "en"
    else:
        language = "ta"

    response = requests.post(
        SPEAK_URL,
        json={
            "text": str(text),
            "language": language,
        },
        timeout=TTS_TIMEOUT,
    )

    response.raise_for_status()

    return response.content


# =========================================================
# DISPLAY ANSWER
# =========================================================

def show_result(result):
    """Display transcript, answer, escalation and voice output."""

    response_source = result.get(
        "response_source",
        "",
    )

    escalation_required = result.get(
        "escalation_required",
        False,
    )

    # Emergency priority
    if response_source == "emergency_priority":

        st.error(
            "**This may be an emergency. Call 108 or go to "
            "the nearest emergency department now. Do not wait "
            "for an AI response.**",
            icon="🚨",
        )

    # Human support escalation
    elif (
        escalation_required
        or response_source == "human_escalation"
    ):

        st.warning(
            "Your question needs assistance from hospital "
            "support staff. Please contact the hospital "
            "help desk. If this is urgent, do not wait "
            "for a response from Kural AI.",
            icon="👩‍⚕️",
        )

        escalation_status = result.get(
            "escalation_status",
            "pending",
        )

        st.info(
            f"Human support request status: "
            f"{escalation_status}"
        )

        handoff = result.get("staff_handoff")

        if isinstance(handoff, dict):
            handoff_card(handoff)

    # Transcript
    result_card(
        "Your question",
        result.get(
            "transcript",
            "No transcript available.",
        ) or "No transcript available.",
    )

    # Answer
    reply = result.get("reply") or "No response available."

    result_card(
        "Kural AI's answer",
        reply,
    )

    # Voice response
    if result.get("reply"):

        try:
            with st.spinner("Generating voice response..."):

                speech = get_speech(
                    result["reply"],
                    result.get("reply_language") or "ta",
                )

            st.markdown("### 🔊 Listen to the answer")

            st.audio(
                speech,
                format="audio/wav",
            )

        except requests.exceptions.Timeout:

            st.caption(
                "Voice reply took too long. "
                "Please read the answer above."
            )

        except requests.exceptions.RequestException:

            st.caption(
                "Voice reply is unavailable. "
                "Please read the answer above."
            )

        except Exception:

            st.caption(
                "Unable to generate voice reply. "
                "Please read the answer above."
            )


# =========================================================
# HEADER - RENDER HTML DIRECTLY
# =========================================================

st.html(
    """
    <div class="hero">
        <h1>வணக்கம்! Welcome to Kural AI</h1>
        <p>
            Ask your hospital questions by voice,
            in Tamil or English.
        </p>
    </div>

    <div class="urgent">
        <b>Medical emergency?</b><br>
        Call <a href="tel:108">108</a> or go to the nearest
        emergency department. Do not wait for an AI response.
    </div>
    """
)


# =========================================================
# NEW CONVERSATION
# =========================================================

if st.button(
    "Start a new conversation",
    use_container_width=True,
):

    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.result = None
    st.session_state.audio_id = None

    st.rerun()


# =========================================================
# VOICE INPUT
# =========================================================

st.subheader("Ask your question")

record_tab, upload_tab = st.tabs(
    [
        "🎙️ Record",
        "📁 Upload a file",
    ]
)


# =========================================================
# RECORD AUDIO
# =========================================================

with record_tab:

    st.html(
        """
        <div style="
            color:#15324B;
            font-weight:700;
            font-size:1.05rem;
            background:#E6F2F3;
            border-left:4px solid #087E83;
            padding:12px 15px;
            border-radius:8px;
            margin-bottom:10px;
            line-height:1.8;">
            Press the microphone and speak clearly.
        </div>
        """
    )

    recording = st.audio_input(
        "Press the microphone and speak",
        label_visibility="collapsed",
    )


# =========================================================
# UPLOAD AUDIO
# =========================================================

with upload_tab:

    upload = st.file_uploader(
        "Choose a WAV, MP3 or M4A file",
        type=[
            "wav",
            "mp3",
            "m4a",
        ],
    )

    if upload is not None:
        st.audio(upload)


# =========================================================
# SELECT AUDIO
# =========================================================

audio = (
    upload
    if upload is not None
    else recording
)


# =========================================================
# AUDIO HASH
# =========================================================

audio_id = (
    hashlib.sha256(
        audio.getvalue()
    ).hexdigest()
    if audio is not None
    else None
)


# =========================================================
# CLEAR OLD RESULT WHEN AUDIO CHANGES
# =========================================================

if st.session_state.audio_id != audio_id:

    st.session_state.audio_id = audio_id
    st.session_state.result = None


if upload is not None and recording is not None:

    st.caption(
        "The uploaded file will be sent. "
        "Remove it to send your recording instead."
    )


# =========================================================
# GET ANSWER
# =========================================================

st.markdown("---")

if st.button(
    "Get answer",
    type="primary",
    use_container_width=True,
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


# =========================================================
# DISPLAY LATEST ANSWER
# =========================================================

if st.session_state.result is not None:

    st.markdown("---")
    st.subheader("Your response")

    show_result(
        st.session_state.result
    )


# =========================================================
# HOSPITAL SERVICES - RENDER HTML DIRECTLY
# =========================================================

st.markdown("---")
st.subheader("What you can ask about")

cards = "".join(
    f"""
    <div class="service">
        <b>{html.escape(title)}</b>
        <span>{html.escape(description)}</span>
    </div>
    """
    for title, description in SERVICES
)

st.html(
    f"""
    <div class="services">
        {cards}
    </div>
    """
)


# =========================================================
# FOOTER - RENDER HTML DIRECTLY
# =========================================================

st.html(
    """
    <div class="footer">
        <b>Kural AI</b><br>
        Tamil Hospital Voice Support<br>
        For administrative information only.<br>
        Not a substitute for professional medical advice.
    </div>
    """
)
