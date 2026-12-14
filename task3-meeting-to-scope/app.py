"""Scope Builder screen.  Run: streamlit run app.py"""
import asyncio

import streamlit as st

from scope import documents, storage
from scope.agents import Team
from scope.llm import LLM

st.set_page_config(page_title="Scope Builder", layout="wide")
st.title("Meeting to Scope of Work")

choice = st.sidebar.selectbox("Project", ["(new project)", *storage.names()])
name = st.sidebar.text_input("New project name", "Demo client") if choice == "(new project)" else choice
project = storage.load(name)

st.subheader("1. Add a meeting transcript")
upload = st.file_uploader("Transcript (.txt)", type=["txt", "md"])
meeting = st.text_input("Meeting name", upload.name if upload else f"Meeting {len(project.versions) + 1}")
text = st.text_area("Or paste it here", height=180)
if st.button("Run the agents", type="primary"):
    transcript = upload.getvalue().decode("utf-8", "replace") if upload else text
    if not transcript.strip():
        st.warning("Add a transcript first.")
    else:
        try:
            with st.spinner("Agents are working..."):
                asyncio.run(Team(LLM()).run(project, meeting, transcript))
            storage.save(project)
            st.rerun()
        except Exception as error:
            st.error(f"Could not finish: {error}")

if not project.versions:
    st.stop()

number = st.selectbox("Version", [v.number for v in project.versions][::-1])
version = project.versions[number - 1]
low, likely, high = documents.hours(version.requirements)
st.subheader(f"2. Review version {number} ({version.status})")
columns = st.columns(3)
columns[0].metric("Likely hours", f"{likely:g}")
columns[1].metric("Range", f"{low:g} to {high:g}")
columns[2].metric("Unclear items", sum(r.certainty == "unclear" for r in version.requirements))

tabs = st.tabs(["Requirements", "Changes", "Tasks", "Scope of work", "Proposal"])
with tabs[0]:
    st.dataframe([{"ID": r.id, "Requirement": r.description, "Status": r.certainty,
                   "Feasibility": r.feasibility, "Change": r.change, "Quote": r.quote,
                   "Quote verified": r.quote_found, "Sources": " ".join(r.sources)}
                  for r in version.requirements], hide_index=True)
tabs[1].markdown(documents.change_report(version))
tabs[2].markdown(documents.task_table(version))
tabs[3].markdown(documents.scope_of_work(project, version))
tabs[4].markdown(documents.proposal(project, version))

st.subheader("3. Human approval")
if version.status == "draft" and number == len(project.versions):
    reviewer = st.text_input("Your name")
    note = st.text_area("Feedback (used in later estimates)")
    yes, no = st.columns(2)
    decision = True if yes.button("Approve") else False if no.button("Reject") else None
    if decision is not None:
        try:
            documents.review(project, number, reviewer, decision, note)
            storage.save(project)
            st.rerun()
        except ValueError as error:
            st.error(str(error))
if version.status == "approved":
    st.success(f"Approved by {version.reviewer} at {version.reviewed_at}")
    st.download_button("Download client proposal", documents.client_copy(project, number),
                       f"proposal-v{number}.md")
else:
    st.info("The client copy is locked until this version is approved.")
