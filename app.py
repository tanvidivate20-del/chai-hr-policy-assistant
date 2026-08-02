"""Streamlit frontend for the CHAI HR Policy Q&A Assistant.

Screen 1: question form. Screen 2: answer + citations + feedback.
Only "Country" affects retrieval today — Employee Type, Work Type, Staff Type,
and Risk Designation are captured as metadata on every query_log row for
future use (e.g. risk-designation-aware retrieval), but do not currently
change which documents are searched. See the caption under the dropdowns.
"""

import traceback

import anthropic
import streamlit as st

import config
import db
import generation
import ingest
import retrieval
import verification
from utils import PipelineError, validate_question

st.set_page_config(page_title="CHAI HR Policy Assistant", page_icon="📋", layout="centered")
db.init_db()

COUNTRIES = ["Global", "Kenya", "Mozambique", "India"]
EMPLOYEE_TYPES = ["FTE", "Contractor", "Part-Time", "Intern"]
WORK_TYPES = ["Field Staff", "Non-Field Staff"]
STAFF_TYPES = ["Local Hire", "Expatriate"]
RISK_DESIGNATIONS = ["Standard", "Elevated Risk", "High Risk"]

if "screen" not in st.session_state:
    st.session_state.screen = "form"
if "result" not in st.session_state:
    st.session_state.result = None


def run_pipeline(question, country_label, hr_staff_name, employee_type, work_type, staff_type, risk_designation):
    country_key = country_label.lower()

    retrieval_result = retrieval.search(question, country_key)
    chunks = retrieval_result["chunks"]
    fell_back = retrieval_result["fell_back_to_global"]

    generated = generation.generate_answer(question, chunks, fell_back)
    verdict = verification.verify_answer(generated["answer"], chunks)

    if verdict["is_fully_supported"]:
        status = "answered"
        answer = generated["answer"]
        citations = generated["citations"]
        override_applied = generated["override_detected"]
        override_note = generated["override_note"]
    else:
        status = "not_covered"
        answer = config.NOT_COVERED_MESSAGE
        citations = []
        override_applied = False
        override_note = None

    last_updated = chunks[0]["last_updated_date"] if chunks else None

    query_id = db.log_query(
        hr_staff_name=hr_staff_name,
        country_selected=country_key,
        employee_type=employee_type,
        work_type=work_type,
        staff_type=staff_type,
        risk_designation=risk_designation,
        question=question,
        answer=answer,
        citations=citations,
        override_applied=override_applied,
        status=status,
    )

    return {
        "query_id": query_id,
        "question": question,
        "answer": answer,
        "citations": citations,
        "override_applied": override_applied,
        "override_note": override_note,
        "last_updated": last_updated,
        "status": status,
        "fell_back_to_global": fell_back,
    }


def render_sidebar():
    with st.sidebar:
        st.header("Admin")
        st.caption("Run this after editing any of the policy .md files — no code changes needed.")
        if st.button("🔄 Re-index documents"):
            with st.spinner("Re-parsing documents and rebuilding the search index..."):
                try:
                    indexed = ingest.run_ingestion()
                    retrieval.reset_cache()
                    st.success(f"Re-indexed {len(indexed)} chunks.")
                except Exception as exc:  # noqa: BLE001 - surfaced to the admin, not swallowed
                    st.error(f"Re-indexing failed: {exc}")


def render_form():
    st.title("📋 CHAI HR Policy Assistant")
    st.write("Ask a question about CHAI HR policy and get an answer grounded in the official documents.")

    hr_staff_name = st.text_input("Your name", key="hr_name_input")

    col1, col2 = st.columns(2)
    with col1:
        country = st.selectbox("Country", COUNTRIES, key="country_select")
        work_type = st.selectbox("Work Type", WORK_TYPES, key="work_type_select")
        risk_designation = st.selectbox("Risk Designation", RISK_DESIGNATIONS, key="risk_select")
    with col2:
        employee_type = st.selectbox("Employee Type", EMPLOYEE_TYPES, key="employee_type_select")
        staff_type = st.selectbox("Staff Type", STAFF_TYPES, key="staff_type_select")

    st.caption(
        "Only Country currently affects which documents are searched. Employee Type, "
        "Work Type, Staff Type, and Risk Designation are captured for future use."
    )

    question = st.text_area("Your question", key="question_input", height=100)

    if st.button("Submit", type="primary"):
        if not validate_question(question):
            st.warning("Please enter a question before submitting.")
            return

        try:
            with st.spinner("Searching documents and generating your answer..."):
                result = run_pipeline(
                    question=question.strip(),
                    country_label=country,
                    hr_staff_name=hr_staff_name,
                    employee_type=employee_type,
                    work_type=work_type,
                    staff_type=staff_type,
                    risk_designation=risk_designation,
                )
        except FileNotFoundError:
            st.error(
                "No document index found yet. Click 'Re-index documents' in the "
                "sidebar (or run `python ingest.py`) first."
            )
            return
        except anthropic.APIStatusError as exc:
            st.error(f"The AI service returned an error ({exc.status_code}). Please try again.")
            return
        except anthropic.APIConnectionError:
            st.error("Couldn't reach the AI service — check your internet connection and try again.")
            return
        except PipelineError as exc:
            st.error(str(exc))
            return
        except Exception:  # noqa: BLE001 - last-resort guard so the app never hard-crashes
            # Always log the real traceback — a friendly UI message should
            # never come at the cost of an undiagnosable blank error.
            traceback.print_exc()
            st.error("Something went wrong generating your answer. Please try again.")
            return

        st.session_state.result = result
        st.session_state.screen = "result"
        st.rerun()


def render_result():
    result = st.session_state.result

    if st.button("← Go Back"):
        st.session_state.screen = "form"
        st.session_state.question_input = ""
        st.rerun()

    st.subheader("Question")
    st.write(result["question"])

    st.subheader("Answer")
    st.write(result["answer"])

    if result["status"] == "not_covered":
        # Per spec: verification failed, so show only the not-covered message —
        # no citations block, no override callout.
        render_feedback(result["query_id"])
        return

    if result["citations"]:
        st.subheader("Citations")
        tags = " ".join(
            f"`{c['document']} — {c['section']}`" for c in result["citations"]
        )
        st.markdown(tags)

    if result["override_applied"] and result["override_note"]:
        st.warning(f"⚠️ **Override applies:** {result['override_note']}")

    if result["fell_back_to_global"]:
        st.info("The selected country's supplement didn't cover this topic — showing the global policy instead.")

    if result["last_updated"]:
        st.caption(f"Last updated: {result['last_updated']}")

    render_feedback(result["query_id"])


def render_feedback(query_id):
    st.write("")
    st.caption("Was this answer helpful?")
    col1, col2 = st.columns([1, 10])
    with col1:
        if st.button("👍", key=f"up_{query_id}"):
            db.update_feedback(query_id, "up")
            st.toast("Thanks for the feedback!")
    with col2:
        if st.button("👎", key=f"down_{query_id}"):
            db.update_feedback(query_id, "down")
            st.toast("Thanks for the feedback — we'll use it to improve.")


if __name__ == "__main__":
    render_sidebar()

    if st.session_state.screen == "form":
        render_form()
    else:
        render_result()
