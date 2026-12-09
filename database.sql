
CREATE DATABASE recruitment_agent_db;

USE recruitment_agent_db;


USE recruitment_agent_db;

CREATE TABLE candidates (
    candidate_id INT AUTO_INCREMENT PRIMARY KEY,
    candidate_name VARCHAR(150),
    email VARCHAR(150),
    phone VARCHAR(20),
    education JSON,
    skills JSON,
    experience TEXT,
    projects JSON,
    certifications JSON,
    summary TEXT,
    resume_filename VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE job_descriptions (
    job_id INT AUTO_INCREMENT PRIMARY KEY,
    job_title VARCHAR(150),
    company VARCHAR(150),
    required_education VARCHAR(255),
    experience_required VARCHAR(100),
    required_skills JSON,
    preferred_skills JSON,
    required_project_experience JSON,
    responsibilities JSON,
    job_description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE recruitment_results (
    result_id INT AUTO_INCREMENT PRIMARY KEY,
    candidate_id INT NOT NULL,
    job_id INT NOT NULL,
    match_percentage DECIMAL(5,2),
    matched_required_skills JSON,
    missing_required_skills JSON,
    matched_preferred_skills JSON,
    interview_questions JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (candidate_id)
        REFERENCES candidates(candidate_id),

    FOREIGN KEY (job_id)
        REFERENCES job_descriptions(job_id)
);

USE recruitment_agent_db;

SHOW TABLES;

DESCRIBE candidates;
DESCRIBE job_descriptions;
DESCRIBE recruitment_results;

