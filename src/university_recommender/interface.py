"""
Streamlit web interface for Uni Recommender
"""
import streamlit as st
from university_recommender.config import settings
from university_recommender.recommendations import (
    ChromaCatalogRetriever, FixtureRetriever,
    NRPClient, StudentPreferences, recommend,
)

def _split_csv(raw: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in raw.split(",") if item.strip())

def main() -> None:
    st.set_page_config(
        page_title="California University Program Recommender",
        page_icon=" 🎓",
        layout="centered",
    )

    st.title(" 🎓 California University Program Recommender")
    st.caption(
        "Conpare official CSU degree requirements and courses tailored ot your academic goals."
    )

    with st.form("preferences_form"):
        major = st.text_input(
            "Preferred Major",
            value="Computer Science",
            placeholder="e.g., Computer Science",
        )

        universities = st.multiselect(
            "Universities to Compare",
            options=["CSU Fullerton", "Cal Poly Pomona"],
            default=["CSU Fullerton", "Cal Poly Pomona"],
        )

        interest_raw = st.text_input(
            "Academic Interests (comma-separated)",
            placeholder="e.g. artificial intelligence, machine learning, cybersecurity"
        )

        goals_raw = st.text_input(
            "Career or Academic Goals (comma-separated)",
            placeholder="e.g., software engineering, hands-on electives, grad school",
        )

        with st.expander("Advanced Settings"):
            courses_per_school = st.slider(
                "Courses retrieved per university", min_value=2, max_value=8, value=4
            )

            use_fixture = st.checkbox(
                "Use offline sameple fixtures (data/raw) instead of ChromaDB",
                value=False,
            )

            submitted = st.form_submit_button("Compare Programs", type="primary")

        if submitted:
            if not major.strip():
                st.error("Please enter a preferred major.")
                return
            if not universities:
                st.error("Please select at least one university.")
                return

            preferences = StudentPreferences(
                interests=_split_csv(interest_raw),
                academic_goals=_split_csv(goals_raw),
                preferred_major=major.strip(),
                universities=tuple(universities),
            )

            retriever = (
                FixtureRetriever(settings.data_raw_dir)
                if use_fixture
                else ChromaCatalogRetriever(courses_per_school=courses_per_school)
            )

            with st.spinner("Searching official catalogs and generating comparison..."):
                try:
                    result = recommend(
                        preferences=preferences,
                        retriever=retriever,
                        llm=NRPClient(),
                    )
                except Exception as exc:
                    st.error(f"Error generating recommendation: {exc}")
                    return

            st.subheader("Program Comparison")
            sources = {}

            if not result.findings:
                st.info("No grounded findings could be generated from the retrieved catalog records.")
            else:
                for finding in result.findings:
                    markers = " ".join(f"`[{c.evidence_id}]`" for c in finding.citations)
                    st.markdown(f"- {finding.text} {markers}")
                    for citation in finding.citations:
                        sources[citation.evidence_id] = citation

            if result.limitations:
                st.subheader("Catalog Limitations")
                for note in result.limitations:
                    st.warning(note)

            if sources:
                st.subheader("Official Catalog Sources")
                for citation in sources.values():
                    if citation.source_url:
                        st.markdown(
                            f"**[{citation.evidence_id}]** {citation.university} - *{citation.title}* "
                            f"({citation.catalog_year}) · [View Catalog Record] ({citation.source_url}) (`{citation.chunk_id}`)"
                        )
                    else:
                        st.markdown(
                            f"**[{citation.evidence_id}]** {citation.university} - *{citation.title}*"
                            f"({citation.catalog_year}) · Local Record (`{citation.chunk_id}`)"
                        )

if __name__ == "__main__":
    main()