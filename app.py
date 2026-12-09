
import streamlit as st
import mysql.connector
import os
import json
import pymupdf

from pathlib import Path
from typing import TypedDict, List
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END


# =====================================================
# 1. PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Autonomous AI Recruitment Agent",
    page_icon="🤖",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent
RESUME_FOLDER = BASE_DIR / "resumes"
RESUME_FOLDER.mkdir(exist_ok=True)


# =====================================================
# 2. LOAD ENVIRONMENT VARIABLES
# =====================================================

load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    st.error(
        "Gemini API key not found. "
        "Please check your .env file."
    )
    st.stop()


# =====================================================
# 3. GEMINI MODEL
# =====================================================

llm = ChatGoogleGenerativeAI(
    model="gemini-3.8-flash",
    google_api_key=api_key
)


# =====================================================
# 4. CANDIDATE PROFILE SCHEMA
# =====================================================

class CandidateProfile(BaseModel):

    candidate_name: str = Field(
        description="Full name of the candidate"
    )

    email: str = Field(
        description="Candidate email or Not mentioned"
    )

    phone: str = Field(
        description="Candidate phone number or Not mentioned"
    )

    education: List[str] = Field(
        description="Educational qualifications"
    )

    skills: List[str] = Field(
        description="Technical and professional skills"
    )

    experience: str = Field(
        description="Work experience or Not mentioned"
    )

    projects: List[str] = Field(
        description="Projects mentioned in the resume"
    )

    certifications: List[str] = Field(
        description="Certifications mentioned in the resume"
    )

    summary: str = Field(
        description="Short summary based on resume evidence"
    )


resume_analyzer = llm.with_structured_output(CandidateProfile)


# =====================================================
# 5. MYSQL DATABASE CONNECTION
# =====================================================

def get_connection():

    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv(
            "MYSQL_DATABASE",
            "recruitment_agent_db"
        )
    )


# =====================================================
# 6. DATABASE HELPER FUNCTIONS
# =====================================================

def get_dashboard_stats():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM candidates")
    total_candidates = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM job_descriptions")
    total_jobs = cursor.fetchone()[0]

    cursor.execute(
        "SELECT AVG(match_percentage) FROM recruitment_results"
    )
    average_match = cursor.fetchone()[0]

    cursor.close()
    connection.close()

    return (
        total_candidates,
        total_jobs,
        round(float(average_match or 0), 2)
    )


def get_candidates():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM candidates
        ORDER BY created_at DESC
    """)

    candidates = cursor.fetchall()

    cursor.close()
    connection.close()

    return candidates


def get_matching_results():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            c.candidate_name,
            c.resume_filename,
            j.job_title,
            r.match_percentage,
            r.matched_required_skills,
            r.missing_required_skills,
            r.matched_preferred_skills,
            r.interview_questions
        FROM recruitment_results r
        JOIN candidates c
            ON r.candidate_id = c.candidate_id
        JOIN job_descriptions j
            ON r.job_id = j.job_id
        ORDER BY r.match_percentage DESC
    """)

    results = cursor.fetchall()

    cursor.close()
    connection.close()

    return results


def convert_json(value):

    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return []

    return value if value is not None else []


# =====================================================
# 7. EXTRACT TEXT FROM PDF
# =====================================================

def extract_resume_text(pdf_path):

    document = pymupdf.open(pdf_path)

    extracted_text = ""

    for page in document:
        extracted_text += page.get_text() + "\n"

    document.close()

    return extracted_text

# =====================================================
# 8. AGENT 1 - RESUME ANALYSIS AGENT
# =====================================================

def resume_analysis_agent(state):

    resume_text = state["resume_text"]

    prompt = f"""
    You are an expert Resume Analysis Agent.

    Analyze the resume and extract:

    1. Candidate name
    2. Email
    3. Phone
    4. Education
    5. Technical and professional skills
    6. Work experience
    7. Projects
    8. Certifications
    9. Candidate summary

    Instructions:

    - Use only information present in the resume.
    - Do not invent or assume information.
    - For missing text fields, return "Not mentioned".
    - For missing list fields, return an empty list.
    - Do not make hiring recommendations.

    Resume Content:

    {resume_text}
    """

    profile = resume_analyzer.invoke(prompt)

    state["profile"] = profile.model_dump()

    return state


# =====================================================
# 9. AGENT 2 - JOB MATCHING AND INTERVIEW AGENT
# =====================================================

def job_matching_interview_agent(state):

    profile = state["profile"]
    job = state["job_description"]

    candidate_skills = [
        skill.lower().strip()
        for skill in profile["skills"]
    ]

    required_skills = job["required_skills"]
    preferred_skills = job["preferred_skills"]

    matched_required = [
        skill for skill in required_skills
        if skill.lower().strip() in candidate_skills
    ]

    missing_required = [
        skill for skill in required_skills
        if skill.lower().strip() not in candidate_skills
    ]

    matched_preferred = [
        skill for skill in preferred_skills
        if skill.lower().strip() in candidate_skills
    ]

    required_score = (
        len(matched_required) / len(required_skills) * 100
        if required_skills else 0
    )

    preferred_score = (
        len(matched_preferred) / len(preferred_skills) * 100
        if preferred_skills else 0
    )

    overall_score = (
        required_score * 0.8
    ) + (
        preferred_score * 0.2
    )

    # Generate interview questions

    interview_questions = []

    for skill in matched_required[:3]:
        interview_questions.append(
            f"Explain your knowledge and practical experience in {skill}."
        )

    for skill in missing_required[:2]:
        interview_questions.append(
            f"What do you know about {skill}, and how would you learn it?"
        )

    for project in profile["projects"][:2]:
        interview_questions.append(
            f"Explain your role and contribution in the project: {project}"
        )

    interview_questions.append(
        "Describe a technical challenge you faced and how you solved it."
    )

    state["matching_result"] = {
        "matched_required_skills": matched_required,
        "missing_required_skills": missing_required,
        "matched_preferred_skills": matched_preferred,
        "match_percentage": round(overall_score, 2),
        "interview_questions": interview_questions
    }

    return state


# =====================================================
# 10. CREATE LANGGRAPH WORKFLOW
# =====================================================

class RecruitmentState(TypedDict, total=False):

    resume_text: str
    profile: dict
    job_description: dict
    matching_result: dict


workflow = StateGraph(RecruitmentState)

workflow.add_node(
    "resume_analysis_agent",
    resume_analysis_agent
)

workflow.add_node(
    "job_matching_interview_agent",
    job_matching_interview_agent
)

workflow.add_edge(
    START,
    "resume_analysis_agent"
)

workflow.add_edge(
    "resume_analysis_agent",
    "job_matching_interview_agent"
)

workflow.add_edge(
    "job_matching_interview_agent",
    END
)

recruitment_app = workflow.compile()


# =====================================================
# 11. GET LATEST JOB DESCRIPTION
# =====================================================

def get_latest_job_description():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM job_descriptions
        ORDER BY job_id DESC
        LIMIT 1
    """)

    job = cursor.fetchone()

    cursor.close()
    connection.close()

    if job:
        job["required_skills"] = convert_json(
            job["required_skills"]
        )

        job["preferred_skills"] = convert_json(
            job["preferred_skills"]
        )

        job["required_project_experience"] = convert_json(
            job["required_project_experience"]
        )

        job["responsibilities"] = convert_json(
            job["responsibilities"]
        )

    return job


# =====================================================
# 12. SAVE CANDIDATE TO DATABASE
# =====================================================

def save_candidate(profile, filename):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT candidate_id
        FROM candidates
        WHERE resume_filename = %s
    """, (filename,))

    existing_candidate = cursor.fetchone()

    if existing_candidate:

        cursor.close()
        connection.close()

        return existing_candidate[0], False

    cursor.execute("""
        INSERT INTO candidates (
            candidate_name,
            email,
            phone,
            education,
            skills,
            experience,
            projects,
            certifications,
            summary,
            resume_filename
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        profile["candidate_name"],
        profile["email"],
        profile["phone"],
        json.dumps(profile["education"]),
        json.dumps(profile["skills"]),
        profile["experience"],
        json.dumps(profile["projects"]),
        json.dumps(profile["certifications"]),
        profile["summary"],
        filename
    ))

    connection.commit()

    candidate_id = cursor.lastrowid

    cursor.close()
    connection.close()

    return candidate_id, True


# =====================================================
# 13. SAVE MATCHING RESULT TO DATABASE
# =====================================================

def save_matching_result(candidate_id, job_id, result):

    connection = get_connection()
    cursor = connection.cursor()

    # Prevent duplicate results for the same candidate and job.
    cursor.execute("""
        SELECT result_id
        FROM recruitment_results
        WHERE candidate_id = %s AND job_id = %s
    """, (candidate_id, job_id))

    existing_result = cursor.fetchone()

    if existing_result:

        cursor.execute("""
            UPDATE recruitment_results
            SET
                match_percentage = %s,
                matched_required_skills = %s,
                missing_required_skills = %s,
                matched_preferred_skills = %s,
                interview_questions = %s
            WHERE result_id = %s
        """, (
            result["match_percentage"],
            json.dumps(result["matched_required_skills"]),
            json.dumps(result["missing_required_skills"]),
            json.dumps(result["matched_preferred_skills"]),
            json.dumps(result["interview_questions"]),
            existing_result[0]
        ))

    else:

        cursor.execute("""
            INSERT INTO recruitment_results (
                candidate_id,
                job_id,
                match_percentage,
                matched_required_skills,
                missing_required_skills,
                matched_preferred_skills,
                interview_questions
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            candidate_id,
            job_id,
            result["match_percentage"],
            json.dumps(result["matched_required_skills"]),
            json.dumps(result["missing_required_skills"]),
            json.dumps(result["matched_preferred_skills"]),
            json.dumps(result["interview_questions"])
        ))

    connection.commit()

    cursor.close()
    connection.close()


# =====================================================
# 14. MAIN APPLICATION
# =====================================================

st.title("🤖 Autonomous AI Recruitment Agent")

st.write(
    "An AI-powered recruitment system that analyzes resumes, "
    "matches candidates with job descriptions, and generates "
    "interview questions."
)

st.divider()


# =====================================================
# 15. RECRUITMENT DASHBOARD
# =====================================================

st.header("📊 Recruitment Dashboard")

try:

    total_candidates, total_jobs, average_match = (
        get_dashboard_stats()
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Candidates",
        total_candidates
    )

    col2.metric(
        "Job Positions",
        total_jobs
    )

    col3.metric(
        "Average Match",
        f"{average_match}%"
    )

except Exception as error:

    st.error(f"Database connection error: {error}")
    st.stop()


st.divider()


# =====================================================
# 16. UPLOAD AND ANALYZE RESUMES
# =====================================================

st.header("📄 Upload and Analyze Resumes")

uploaded_files = st.file_uploader(
    "Upload candidate resumes (PDF)",
    type=["pdf"],
    accept_multiple_files=True
)

if uploaded_files:

    st.success(
        f"{len(uploaded_files)} resume(s) uploaded successfully!"
    )

    for file in uploaded_files:
        st.write("📄", file.name)

    if st.button("🤖 Analyze Resumes", type="primary"):

        job = get_latest_job_description()

        if not job:
            st.warning(
                "No job description found. "
                "Please insert a job description into the "
                "job_descriptions table first."
            )
            st.stop()

        progress_bar = st.progress(0)

        for index, file in enumerate(uploaded_files):

            st.subheader(f"Processing: {file.name}")

            try:

                # Save uploaded PDF

                file_path = RESUME_FOLDER / file.name

                with open(file_path, "wb") as f:
                    f.write(file.getbuffer())

                # Extract PDF text

                resume_text = extract_resume_text(file_path)

                if not resume_text.strip():

                    st.warning(
                        f"No readable text found in {file.name}"
                    )

                    progress_bar.progress(
                        (index + 1) / len(uploaded_files)
                    )

                    continue

                # Run both LangGraph agents

                initial_state = {
                    "resume_text": resume_text,
                    "job_description": job
                }

                final_state = recruitment_app.invoke(
                    initial_state
                )

                profile = final_state["profile"]

                matching_result = final_state["matching_result"]

                # Save candidate

                candidate_id, is_new = save_candidate(
                    profile,
                    file.name
                )

                # Save matching result

                save_matching_result(
                    candidate_id,
                    job["job_id"],
                    matching_result
                )

                if is_new:
                    st.success(
                        f"Successfully analyzed: "
                        f"{profile['candidate_name']}"
                    )
                else:
                    st.info(
                        f"{file.name} already existed. "
                        "Its matching result has been updated."
                    )

                # Display candidate profile

                with st.expander(
                    f"Candidate Profile: {profile['candidate_name']}"
                ):

                    st.json(profile)

                # Display matching result

                st.write(
                    "**Job Match Percentage:**",
                    f"{matching_result['match_percentage']}%"
                )

                st.write(
                    "**Matched Required Skills:**",
                    matching_result["matched_required_skills"]
                )

                st.write(
                    "**Missing Required Skills:**",
                    matching_result["missing_required_skills"]
                )

                st.write(
                    "**Matched Preferred Skills:**",
                    matching_result["matched_preferred_skills"]
                )

                st.write("**Interview Questions:**")

                for question in matching_result["interview_questions"]:
                    st.write("•", question)

            except Exception as error:

                st.error(
                    f"Error processing {file.name}: {error}"
                )

            progress_bar.progress(
                (index + 1) / len(uploaded_files)
            )

        st.success("Resume analysis process completed!")

        st.rerun()


st.divider()


# =====================================================
# 17. CANDIDATE DETAILS
# =====================================================

st.header("👥 Candidate Details")

try:

    candidates = get_candidates()

    if candidates:

        for candidate in candidates:

            with st.expander(
                f"👤 {candidate['candidate_name']} "
                f"({candidate['resume_filename']})"
            ):

                st.write("**Email:**", candidate["email"])

                st.write("**Phone:**", candidate["phone"])

                st.write("**Education:**")
                st.write(convert_json(candidate["education"]))

                st.write("**Skills:**")
                st.write(convert_json(candidate["skills"]))

                st.write("**Experience:**")
                st.write(candidate["experience"])

                st.write("**Projects:**")
                st.write(convert_json(candidate["projects"]))

                st.write("**Certifications:**")
                st.write(convert_json(candidate["certifications"]))

                st.write("**Summary:**")
                st.write(candidate["summary"])

    else:

        st.info("No candidates found. Upload resumes to get started.")

except Exception as error:

    st.error(f"Unable to load candidate details: {error}")


st.divider()


# =====================================================
# 18. JOB MATCHING RESULTS
# =====================================================

st.header("🎯 Job Matching Results")

try:

    results = get_matching_results()

    if results:

        for result in results:

            with st.expander(
                f"{result['candidate_name']} - "
                f"{result['match_percentage']}% match"
            ):

                st.write("**Job Position:**", result["job_title"])

                st.metric(
                    "Match Percentage",
                    f"{result['match_percentage']}%"
                )

                st.write(
                    "**Matched Required Skills:**",
                    convert_json(result["matched_required_skills"])
                )

                st.write(
                    "**Missing Required Skills:**",
                    convert_json(result["missing_required_skills"])
                )

                st.write(
                    "**Matched Preferred Skills:**",
                    convert_json(result["matched_preferred_skills"])
                )

                st.write("**Interview Questions:**")

                questions = convert_json(
                    result["interview_questions"]
                )

                for question in questions:
                    st.write("•", question)

    else:

        st.info("No matching results available yet.")

except Exception as error:

    st.error(f"Unable to load matching results: {error}")


# =====================================================
# 19. FOOTER
# =====================================================

st.divider()

st.caption(
    "Autonomous AI Recruitment Agent | "
    "Python • LangGraph • Gemini • MySQL • Streamlit"
)

st.caption(
    "Candidate match scores are decision-support signals only. "
    "Recruiters remain responsible for all hiring decisions."
)
