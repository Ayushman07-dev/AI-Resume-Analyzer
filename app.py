"""Streamlit dashboard using the original, unchanged CLI analysis engine."""
import json
import tempfile
from pathlib import Path

import streamlit as st
from ai_resume_analyzer import ROLES, analyze, build_report, priority_label, read_resume

HERE = Path(__file__).resolve().parent
FORMATS = ["txt", "pdf", "docx"]
MODES = ["Best-fit roles", "Target role", "Job description", "Role skill catalog"]


def read_upload(upload):
    """Extract uploaded text using the original parser; remove temporary files."""
    suffix = Path(upload.name).suffix.lower()
    if suffix.lstrip(".") not in FORMATS:
        raise ValueError("Choose a TXT, PDF or DOCX file.")
    data = upload.getvalue()
    if len(data) > 10 * 1024 * 1024:
        raise ValueError("Please choose a file smaller than 10 MB.")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / ("document" + suffix)
        path.write_bytes(data)
        return read_resume(str(path))


def show_results(res):
    st.subheader("Analysis results")
    st.caption(f"Analyzed: {res['source']} • {res['generated']}")
    a, b, c = st.columns(3)
    a.metric("ATS score", f"{res['ats']['score']}/100")
    b.metric("Skills detected", len(res["skills"]))
    c.metric("Top role match", f"{res['ranking'][0]['score']}%")
    st.progress(res["ats"]["score"] / 100)
    st.caption("Rule-based estimates, not an employer ATS or a hiring prediction.")
    tabs = st.tabs(["Career matches", "Candidate profile", "Skills", "ATS breakdown", "Skill gap"])
    with tabs[0]:
        for item in res["ranking"]:
            st.write(f"**{item['role']}** — {item['score']}%")
            st.progress(item["score"] / 100)
            with st.expander("View matching and missing skills"):
                st.write("Matched:", ", ".join(item["matched"]) or "None")
                st.write("Missing:", ", ".join(item["missing"]) or "None")
    with tabs[1]:
        p = res["profile"]
        for label, key in [("Name", "name"), ("Email", "email"), ("Phone", "phone"),
                           ("LinkedIn", "linkedin"), ("GitHub", "github")]:
            st.text(f"{label}: {p[key] or 'Not detected'}")
        st.write("Education:", ", ".join(p["education"]) or "Not detected")
        st.write("CGPA/GPA:", p["cgpa"] if p["cgpa"] is not None else "Not detected")
        st.write("Experience years detected:", p["experience_years"])
        st.write("Intern mentions:", p["internships"])
        st.write("Word count:", p["word_count"])
        st.write("Sections:", ", ".join(res["sections_found"]) or "None detected")
    with tabs[2]:
        if not res["skills"]:
            st.info("No known technical skills detected.")
        for category, skills in res["skills_by_category"].items():
            st.markdown(f"**{category}**")
            st.write(", ".join(f"{s} ({res['skills'][s]})" for s in skills))
    with tabs[3]:
        for label, (points, maximum) in res["ats"]["breakdown"].items():
            st.write(f"{label}: {points}/{maximum}")
            st.progress(points / maximum)
        st.subheader("Improvement tips")
        for tip in res["ats"]["tips"]:
            st.write("• " + tip)
        if not res["ats"]["tips"]:
            st.success("No improvement tips from the scoring rules.")
    with tabs[4]:
        target = res["target"]
        if target:
            st.metric(target["name"], f"{target['score']}%")
            st.progress(target["score"] / 100)
            st.write(target["verdict"])
            a, b = st.columns(2)
            a.markdown("**Matched skills**")
            a.write(", ".join(target["matched"]) or "None")
            b.markdown("**Missing skills**")
            b.write(", ".join(target["missing"]) or "None")
            if target["roadmap"]:
                st.subheader("Prioritized learning roadmap")
                st.dataframe(target["roadmap"], hide_index=True)
                high = sum(x["weeks"] for x in target["roadmap"] if x["priority"] == "High")
                total = sum(x["weeks"] for x in target["roadmap"])
                st.caption(f"Estimated sequential learning time: {high} high-priority weeks; {total} total weeks.")
            else:
                st.success("No skill gaps detected for this target.")
        elif res["jd_similarity"] is not None:
            st.info("No recognized technical skills detected in the job description.")
        else:
            st.info("Choose Target role or Job description for a personalized skill gap.")
        if res["jd_similarity"] is not None:
            st.metric("Job description text similarity", f"{res['jd_similarity']}%")
    a, b = st.columns(2)
    a.download_button("Download TXT report", build_report(res), "resume_report.txt", "text/plain")
    b.download_button("Download JSON report", json.dumps(res, indent=2), "resume_report.json", "application/json")
    if st.button("Clear results"):
        st.session_state.pop("result", None)
        st.rerun()


def main():
    st.set_page_config(page_title="AI Resume Analyzer", page_icon="📄", layout="wide")
    st.title("AI Resume Analyzer & Skill Gap Detector")
    st.caption("Career guidance • Ayushman Kumar")
    st.info("Try a sample or redact your resume before uploading. Files are processed on the server; downloads may contain personal information. Scanned PDFs without selectable text are not supported.")
    mode = st.radio("Analysis mode", MODES, horizontal=True)
    if mode == MODES[3]:
        st.subheader("Explore all supported career roles")
        st.caption("High = 3, Medium = 2, Low = 1 (skill matching weights).")
        for name, req in ROLES.items():
            with st.expander(name):
                st.table([{"Skill": s, "Priority": priority_label(w), "Weight": w}
                          for s, w in sorted(req.items(), key=lambda x: (-x[1], x[0]))])
        return
    source = st.radio("Resume source", ["Sample resume", "Weak sample resume", "Upload resume"], horizontal=True)
    upload = st.file_uploader("Resume file", type=FORMATS) if source == "Upload resume" else None
    role = st.selectbox("Target role", list(ROLES)) if mode == MODES[1] else None
    jd = None
    jd_upload = None
    jd_source = None
    if mode == MODES[2]:
        jd_source = st.radio("Job description source", ["Paste text", "Upload file", "Sample job description"], horizontal=True)
        if jd_source == "Paste text":
            jd = st.text_area("Paste job description")
        elif jd_source == "Upload file":
            jd_upload = st.file_uploader("Job description file", type=FORMATS)
    if st.button("Analyze resume", type="primary"):
        st.session_state.pop("result", None)
        try:
            if source == "Upload resume":
                if upload is None:
                    raise ValueError("Upload a resume first.")
                content, name = read_upload(upload), Path(upload.name).name
            else:
                name = "sample_resume.txt" if source == "Sample resume" else "sample_resume_weak.txt"
                content = read_resume(str(HERE / name))
            if len(content.split()) < 30:
                raise ValueError("Resume text is too short or could not be extracted (minimum 30 words).")
            if mode == MODES[2]:
                if jd_source == "Upload file":
                    if jd_upload is None:
                        raise ValueError("Upload a job description first.")
                    jd = read_upload(jd_upload)
                elif jd_source == "Sample job description":
                    jd = read_resume(str(HERE / "sample_job_description.txt"))
                if not (jd or "").strip():
                    raise ValueError("Enter a readable job description.")
            st.session_state.result = analyze(content, source=name, role=role, jd_text=jd)
        except ValueError as exc:
            st.error(str(exc))
        except Exception:
            st.error("The document could not be processed. Check that it is readable, unencrypted, and not corrupted.")
    if res := st.session_state.get("result"):
        show_results(res)


if __name__ == "__main__":
    main()
