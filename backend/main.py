import re

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import engine, get_db
from models import Base, User, Question, Interview, Answer, VideoAnalysis
from schemas import (
    RegisterRequest,
    LoginRequest,
    StartInterviewRequest,
    SubmitAnswerRequest,
    SaveVideoAnalysisRequest,
    StartChatInterviewRequest,
    ChatAnswerRequest,
)
from auth_utils import hash_password, verify_password, create_access_token


app = FastAPI(title="InterviewIQ API")

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)


COURSE_MAP = {
    "python": "Python Developer",
    "python developer": "Python Developer",
    "ai": "AI ML Intern",
    "ai ml": "AI ML Intern",
    "aiml": "AI ML Intern",
    "machine learning": "AI ML Intern",
    "ml": "AI ML Intern",
    "data analyst": "Data Analyst",
    "data analysis": "Data Analyst",
    "sql": "DBMS",
    "dbms": "DBMS",
    "database": "DBMS",
    "react": "React Developer",
    "frontend": "React Developer",
    "hr": "HR Round",
    "hr round": "HR Round",
}


STOP_WORDS = {
    "stop",
    "finish",
    "end",
    "end interview",
    "submit",
    "done",
    "quit",
    "final result",
    "show result",
}


sample_questions = [
    # Python Beginner
    {
        "role": "Python Developer",
        "difficulty": "Beginner",
        "question_text": "Tell me about yourself.",
        "ideal_answer": "A good answer should introduce your education, skills, projects, and career goal clearly.",
        "expected_keywords": "education, skills, projects, goal",
    },
    {
        "role": "Python Developer",
        "difficulty": "Beginner",
        "question_text": "What is the difference between list and tuple in Python?",
        "ideal_answer": "A list is mutable, while a tuple is immutable. Lists use square brackets and tuples use parentheses.",
        "expected_keywords": "list, tuple, mutable, immutable",
    },
    {
        "role": "Python Developer",
        "difficulty": "Beginner",
        "question_text": "Explain OOP concepts in Python.",
        "ideal_answer": "OOP uses classes and objects. Important concepts are inheritance, polymorphism, encapsulation, and abstraction.",
        "expected_keywords": "class, object, inheritance, polymorphism, encapsulation, abstraction",
    },
    {
        "role": "Python Developer",
        "difficulty": "Beginner",
        "question_text": "What is the difference between break, continue, and pass in Python?",
        "ideal_answer": "break stops the loop, continue skips the current iteration, and pass is a placeholder that does nothing.",
        "expected_keywords": "break, continue, pass, loop, iteration",
    },
    {
        "role": "Python Developer",
        "difficulty": "Beginner",
        "question_text": "What are Python dictionaries?",
        "ideal_answer": "A dictionary stores data in key-value pairs and allows fast lookup using keys.",
        "expected_keywords": "dictionary, key, value, lookup",
    },

    # Python Intermediate
    {
        "role": "Python Developer",
        "difficulty": "Intermediate",
        "question_text": "What are decorators in Python?",
        "ideal_answer": "Decorators are functions that modify or extend the behavior of another function without changing its actual code.",
        "expected_keywords": "decorator, function, modify, behavior, wrapper",
    },
    {
        "role": "Python Developer",
        "difficulty": "Intermediate",
        "question_text": "Explain generators in Python.",
        "ideal_answer": "Generators are functions that use yield to return values one at a time, making them memory efficient.",
        "expected_keywords": "generator, yield, iterator, memory efficient",
    },
    {
        "role": "Python Developer",
        "difficulty": "Intermediate",
        "question_text": "What is exception handling in Python?",
        "ideal_answer": "Exception handling uses try, except, finally, and raise to handle runtime errors safely.",
        "expected_keywords": "try, except, finally, raise, error",
    },
    {
        "role": "Python Developer",
        "difficulty": "Intermediate",
        "question_text": "What is the difference between shallow copy and deep copy?",
        "ideal_answer": "A shallow copy copies references to nested objects, while a deep copy creates independent copies of nested objects.",
        "expected_keywords": "shallow copy, deep copy, reference, nested, independent",
    },

    # Python Advanced
    {
        "role": "Python Developer",
        "difficulty": "Advanced",
        "question_text": "What is the Global Interpreter Lock in Python?",
        "ideal_answer": "The GIL allows only one thread to execute Python bytecode at a time, affecting CPU-bound multithreaded programs.",
        "expected_keywords": "GIL, thread, bytecode, CPU-bound, multithreading",
    },
    {
        "role": "Python Developer",
        "difficulty": "Advanced",
        "question_text": "Explain multiprocessing vs multithreading in Python.",
        "ideal_answer": "Multithreading is useful for I/O-bound tasks, while multiprocessing creates separate processes and is better for CPU-bound tasks.",
        "expected_keywords": "multiprocessing, multithreading, process, thread, CPU-bound, I/O-bound",
    },

    # AI ML
    {
        "role": "AI ML Intern",
        "difficulty": "Beginner",
        "question_text": "What is machine learning?",
        "ideal_answer": "Machine learning is a field where systems learn patterns from data and make predictions or decisions without being explicitly programmed.",
        "expected_keywords": "data, patterns, prediction, model",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Beginner",
        "question_text": "What is supervised learning?",
        "ideal_answer": "Supervised learning uses labeled data to train a model to predict outputs for new inputs.",
        "expected_keywords": "supervised learning, labeled data, input, output, prediction",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Beginner",
        "question_text": "What is unsupervised learning?",
        "ideal_answer": "Unsupervised learning finds hidden patterns in unlabeled data, such as clusters or groups.",
        "expected_keywords": "unsupervised learning, unlabeled data, patterns, clustering",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Beginner",
        "question_text": "What is overfitting?",
        "ideal_answer": "Overfitting happens when a model performs well on training data but poorly on unseen data because it learns noise instead of general patterns.",
        "expected_keywords": "training data, unseen data, noise, generalization",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Intermediate",
        "question_text": "What is the difference between classification and regression?",
        "ideal_answer": "Classification predicts categories or classes, while regression predicts continuous numerical values.",
        "expected_keywords": "classification, regression, classes, continuous, numerical",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Intermediate",
        "question_text": "Explain precision and recall.",
        "ideal_answer": "Precision measures how many predicted positives are correct, while recall measures how many actual positives were detected.",
        "expected_keywords": "precision, recall, positives, correct, detected",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Intermediate",
        "question_text": "What is cross-validation?",
        "ideal_answer": "Cross-validation splits data into multiple folds to evaluate model performance more reliably.",
        "expected_keywords": "cross-validation, folds, train, test, performance",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Advanced",
        "question_text": "What is gradient descent?",
        "ideal_answer": "Gradient descent is an optimization algorithm that updates model parameters to minimize the loss function.",
        "expected_keywords": "gradient descent, optimization, parameters, loss function, minimize",
    },
    {
        "role": "AI ML Intern",
        "difficulty": "Advanced",
        "question_text": "What is the vanishing gradient problem?",
        "ideal_answer": "Vanishing gradients happen when gradients become very small during backpropagation, making deep networks hard to train.",
        "expected_keywords": "vanishing gradient, gradients, backpropagation, deep networks, training",
    },

    # Data Analyst
    {
        "role": "Data Analyst",
        "difficulty": "Beginner",
        "question_text": "What is the difference between SQL WHERE and HAVING?",
        "ideal_answer": "WHERE filters rows before grouping, while HAVING filters groups after aggregation.",
        "expected_keywords": "where, having, rows, groups, aggregation",
    },
    {
        "role": "Data Analyst",
        "difficulty": "Beginner",
        "question_text": "What is data cleaning?",
        "ideal_answer": "Data cleaning is the process of handling missing values, duplicates, incorrect values, and inconsistent formats.",
        "expected_keywords": "missing values, duplicates, incorrect, inconsistent, cleaning",
    },
    {
        "role": "Data Analyst",
        "difficulty": "Intermediate",
        "question_text": "What is the difference between inner join and left join?",
        "ideal_answer": "Inner join returns matching records from both tables, while left join returns all records from the left table and matching records from the right table.",
        "expected_keywords": "inner join, left join, matching, left table, right table",
    },
    {
        "role": "Data Analyst",
        "difficulty": "Intermediate",
        "question_text": "Explain correlation.",
        "ideal_answer": "Correlation measures the relationship between two variables and shows whether they move together positively or negatively.",
        "expected_keywords": "correlation, variables, relationship, positive, negative",
    },

    # DBMS
    {
        "role": "DBMS",
        "difficulty": "Beginner",
        "question_text": "What is DBMS?",
        "ideal_answer": "DBMS is software used to store, manage, retrieve, and organize data efficiently.",
        "expected_keywords": "database, store, manage, retrieve, data",
    },
    {
        "role": "DBMS",
        "difficulty": "Beginner",
        "question_text": "What is a primary key?",
        "ideal_answer": "A primary key uniquely identifies each record in a table and cannot contain duplicate or null values.",
        "expected_keywords": "primary key, unique, record, table, null",
    },
    {
        "role": "DBMS",
        "difficulty": "Beginner",
        "question_text": "What is a foreign key?",
        "ideal_answer": "A foreign key is a field that links one table to the primary key of another table.",
        "expected_keywords": "foreign key, primary key, table, relationship, reference",
    },
    {
        "role": "DBMS",
        "difficulty": "Intermediate",
        "question_text": "What is normalization?",
        "ideal_answer": "Normalization organizes database tables to reduce redundancy and improve data integrity.",
        "expected_keywords": "normalization, redundancy, integrity, tables, organize",
    },
    {
        "role": "DBMS",
        "difficulty": "Intermediate",
        "question_text": "Explain ACID properties.",
        "ideal_answer": "ACID stands for Atomicity, Consistency, Isolation, and Durability, which ensure reliable database transactions.",
        "expected_keywords": "atomicity, consistency, isolation, durability, transaction",
    },

    # React
    {
        "role": "React Developer",
        "difficulty": "Beginner",
        "question_text": "What is React?",
        "ideal_answer": "React is a JavaScript library used to build reusable UI components for web applications.",
        "expected_keywords": "React, JavaScript, library, UI, components",
    },
    {
        "role": "React Developer",
        "difficulty": "Beginner",
        "question_text": "What are components in React?",
        "ideal_answer": "Components are reusable pieces of UI that can receive data through props and manage their own state.",
        "expected_keywords": "components, reusable, UI, props, state",
    },
    {
        "role": "React Developer",
        "difficulty": "Beginner",
        "question_text": "What is the difference between props and state?",
        "ideal_answer": "Props are passed from parent to child and are read-only, while state is managed inside a component and can change.",
        "expected_keywords": "props, state, parent, child, read-only, change",
    },
    {
        "role": "React Developer",
        "difficulty": "Intermediate",
        "question_text": "What is useEffect in React?",
        "ideal_answer": "useEffect is a React hook used to handle side effects such as API calls, timers, and subscriptions.",
        "expected_keywords": "useEffect, hook, side effects, API, dependency",
    },
    {
        "role": "React Developer",
        "difficulty": "Intermediate",
        "question_text": "What is virtual DOM?",
        "ideal_answer": "Virtual DOM is a lightweight copy of the real DOM used by React to update the UI efficiently.",
        "expected_keywords": "virtual DOM, real DOM, update, efficiently, UI",
    },

    # HR
    {
        "role": "HR Round",
        "difficulty": "Beginner",
        "question_text": "Why should we hire you?",
        "ideal_answer": "A good answer should connect your skills, projects, learning ability, and interest in the role.",
        "expected_keywords": "skills, projects, learning, role",
    },
    {
        "role": "HR Round",
        "difficulty": "Beginner",
        "question_text": "What are your strengths?",
        "ideal_answer": "A good answer should mention real strengths with examples, such as problem-solving, consistency, communication, or learning ability.",
        "expected_keywords": "strengths, example, problem-solving, communication, learning",
    },
    {
        "role": "HR Round",
        "difficulty": "Beginner",
        "question_text": "What is your weakness?",
        "ideal_answer": "A good answer should mention a real but manageable weakness and explain how you are improving it.",
        "expected_keywords": "weakness, improving, learning, example, self-awareness",
    },
    {
        "role": "HR Round",
        "difficulty": "Intermediate",
        "question_text": "Tell me about a challenging project you worked on.",
        "ideal_answer": "A good answer should explain the project, problem, your role, solution, and result.",
        "expected_keywords": "project, problem, role, solution, result",
    },
]


def normalize_course(course: str):
    key = course.strip().lower()
    return COURSE_MAP.get(key, course.strip())


def calculate_keyword_score(user_answer: str, expected_keywords: str):
    if not expected_keywords:
        return 0, [], []

    answer_lower = user_answer.lower()

    keywords = [
        keyword.strip().lower()
        for keyword in expected_keywords.split(",")
        if keyword.strip()
    ]

    found_keywords = []
    missing_keywords = []

    for keyword in keywords:
        if keyword in answer_lower:
            found_keywords.append(keyword)
        else:
            missing_keywords.append(keyword)

    if len(keywords) == 0:
        return 0, found_keywords, missing_keywords

    score = (len(found_keywords) / len(keywords)) * 100
    return round(score, 2), found_keywords, missing_keywords


def calculate_depth_score(user_answer: str):
    word_count = len(user_answer.split())

    if word_count < 10:
        return 25
    elif word_count < 25:
        return 50
    elif word_count < 50:
        return 75
    else:
        return 90


def calculate_communication_score(user_answer: str):
    filler_words = ["um", "uh", "actually", "basically", "like", "you know"]
    answer_lower = user_answer.lower()

    filler_count = 0

    for filler in filler_words:
        pattern = r"\b" + re.escape(filler) + r"\b"
        filler_count += len(re.findall(pattern, answer_lower))

    score = 100 - (filler_count * 10)

    if len(user_answer.split()) < 8:
        score -= 25

    return max(score, 0)


def generate_feedback(keyword_score, depth_score, communication_score, missing_keywords):
    feedback_parts = []

    if keyword_score < 50:
        feedback_parts.append("Your answer missed important technical points.")
    elif keyword_score < 80:
        feedback_parts.append("Your answer covered some important points but is incomplete.")
    else:
        feedback_parts.append("Your answer covered most of the expected points.")

    if depth_score < 50:
        feedback_parts.append("Your answer is too short. Explain with examples.")
    elif depth_score < 80:
        feedback_parts.append("Your answer has decent depth but can be improved.")
    else:
        feedback_parts.append("Your answer has good explanation depth.")

    if communication_score < 70:
        feedback_parts.append("Avoid filler words and very short answers.")
    else:
        feedback_parts.append("Your communication is clear.")

    if missing_keywords:
        feedback_parts.append("Missing concepts: " + ", ".join(missing_keywords))

    return " ".join(feedback_parts)


def create_followup_question(question, missing_keywords):
    if not missing_keywords:
        return None

    important_terms = ", ".join(missing_keywords[:4])

    return (
        "Follow-up question: Your previous answer missed some important concepts. "
        f"Can you explain these terms clearly with an example: {important_terms}?"
    )


def get_questions_for_role(db: Session, role: str, difficulty: str):
    query = db.query(Question).filter(Question.role == role)

    if difficulty and difficulty.lower() != "mixed":
        query = query.filter(Question.difficulty == difficulty)

    return query.order_by(Question.id.asc()).all()


def build_interview_report(interview_id: int, db: Session):
    interview = db.query(Interview).filter(Interview.id == interview_id).first()

    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    answers = db.query(Answer).filter(Answer.interview_id == interview_id).all()

    if not answers:
        return {
            "interview_id": interview.id,
            "role": interview.role,
            "difficulty": interview.difficulty,
            "mode": interview.mode,
            "overall_score": 0,
            "readiness": "Not enough data",
            "total_answers": 0,
            "video_analysis": None,
            "answers": [],
        }

    total_score = 0
    answer_reports = []

    for ans in answers:
        question = db.query(Question).filter(Question.id == ans.question_id).first()

        final_answer_score = round(
            (
                ans.relevance_score
                + ans.keyword_score
                + ans.depth_score
                + ans.communication_score
            )
            / 4,
            2,
        )

        total_score += final_answer_score

        answer_reports.append(
            {
                "question": question.question_text if question else "Question not found",
                "user_answer": ans.user_answer,
                "scores": {
                    "relevance_score": ans.relevance_score,
                    "keyword_score": ans.keyword_score,
                    "depth_score": ans.depth_score,
                    "communication_score": ans.communication_score,
                    "final_answer_score": final_answer_score,
                },
                "feedback": ans.feedback,
            }
        )

    overall_score = round(total_score / len(answers), 2)
    interview.overall_score = overall_score
    db.commit()

    if overall_score >= 80:
        readiness = "Strong"
    elif overall_score >= 60:
        readiness = "Average"
    else:
        readiness = "Needs Improvement"

    video_analysis = (
        db.query(VideoAnalysis)
        .filter(VideoAnalysis.interview_id == interview_id)
        .first()
    )

    video_data = None

    if video_analysis:
        video_data = {
            "face_visible_score": video_analysis.face_visible_score,
            "eye_contact_score": video_analysis.eye_contact_score,
            "stability_score": video_analysis.stability_score,
            "video_score": video_analysis.video_score,
            "frames_analyzed": video_analysis.frames_analyzed,
            "face_missing_frames": video_analysis.face_missing_frames,
            "looking_away_frames": video_analysis.looking_away_frames,
            "status": video_analysis.status,
        }

    return {
        "interview_id": interview.id,
        "role": interview.role,
        "difficulty": interview.difficulty,
        "mode": interview.mode,
        "overall_score": overall_score,
        "readiness": readiness,
        "total_answers": len(answers),
        "video_analysis": video_data,
        "answers": answer_reports,
    }


@app.get("/")
def root():
    return {"message": "InterviewIQ backend is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/db-test")
def db_test():
    return {"message": "Database connected successfully"}


@app.post("/register")
def register_user(user_data: RegisterRequest, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == user_data.email).first()

    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        name=user_data.name,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        target_role=user_data.target_role,
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        return {
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email,
            "target_role": new_user.target_role,
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")


@app.post("/login")
def login_user(login_data: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == login_data.email).first()

    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(login_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(
        data={
            "user_id": user.id,
            "email": user.email,
        }
    )

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "target_role": user.target_role,
        },
    }


@app.post("/seed-questions")
def seed_questions(db: Session = Depends(get_db)):
    added_count = 0

    for q in sample_questions:
        existing_question = (
            db.query(Question)
            .filter(Question.question_text == q["question_text"])
            .first()
        )

        if not existing_question:
            new_question = Question(
                role=q["role"],
                difficulty=q["difficulty"],
                question_text=q["question_text"],
                ideal_answer=q["ideal_answer"],
                expected_keywords=q["expected_keywords"],
            )
            db.add(new_question)
            added_count += 1

    db.commit()

    return {
        "message": "Questions seeded successfully",
        "added_questions": added_count,
    }


@app.get("/questions")
def get_questions(role: str, difficulty: str, db: Session = Depends(get_db)):
    role = normalize_course(role)
    questions = get_questions_for_role(db, role, difficulty)

    return {
        "role": role,
        "difficulty": difficulty,
        "total_questions": len(questions),
        "questions": [
            {
                "id": q.id,
                "question_text": q.question_text,
                "ideal_answer": q.ideal_answer,
                "expected_keywords": q.expected_keywords,
            }
            for q in questions
        ],
    }


@app.post("/start-interview")
def start_interview(data: StartInterviewRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == data.user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    role = normalize_course(data.role)
    questions = get_questions_for_role(db, role, data.difficulty)

    if not questions:
        raise HTTPException(
            status_code=404,
            detail="No questions found. Run /seed-questions first or choose another course.",
        )

    new_interview = Interview(
        user_id=data.user_id,
        role=role,
        difficulty=data.difficulty,
        mode=data.mode,
        overall_score=0,
    )

    db.add(new_interview)
    db.commit()
    db.refresh(new_interview)

    return {
        "message": "Interview started successfully",
        "interview_id": new_interview.id,
        "role": role,
        "difficulty": data.difficulty,
        "mode": data.mode,
        "questions": [
            {
                "id": q.id,
                "question_text": q.question_text,
            }
            for q in questions[:10]
        ],
    }


@app.post("/submit-answer")
def submit_answer(data: SubmitAnswerRequest, db: Session = Depends(get_db)):
    interview = db.query(Interview).filter(Interview.id == data.interview_id).first()

    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    question = db.query(Question).filter(Question.id == data.question_id).first()

    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    keyword_score, found_keywords, missing_keywords = calculate_keyword_score(
        data.user_answer,
        question.expected_keywords,
    )

    depth_score = calculate_depth_score(data.user_answer)
    communication_score = calculate_communication_score(data.user_answer)
    relevance_score = round((keyword_score * 0.6) + (depth_score * 0.4), 2)

    feedback = generate_feedback(
        keyword_score,
        depth_score,
        communication_score,
        missing_keywords,
    )

    new_answer = Answer(
        interview_id=data.interview_id,
        question_id=data.question_id,
        user_answer=data.user_answer,
        relevance_score=relevance_score,
        keyword_score=keyword_score,
        depth_score=depth_score,
        communication_score=communication_score,
        feedback=feedback,
    )

    db.add(new_answer)
    db.commit()
    db.refresh(new_answer)

    return {
        "message": "Answer submitted successfully",
        "question": question.question_text,
        "user_answer": data.user_answer,
        "scores": {
            "relevance_score": relevance_score,
            "keyword_score": keyword_score,
            "depth_score": depth_score,
            "communication_score": communication_score,
        },
        "found_keywords": found_keywords,
        "missing_keywords": missing_keywords,
        "feedback": feedback,
    }


@app.post("/start-chat-interview")
def start_chat_interview(
    data: StartChatInterviewRequest,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == data.user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    role = normalize_course(data.course)
    questions = get_questions_for_role(db, role, data.difficulty)

    if not questions:
        raise HTTPException(
            status_code=404,
            detail="No questions found. Run /seed-questions first or choose another course.",
        )

    new_interview = Interview(
        user_id=data.user_id,
        role=role,
        difficulty=data.difficulty,
        mode="Chatbot",
        overall_score=0,
    )

    db.add(new_interview)
    db.commit()
    db.refresh(new_interview)

    first_question = questions[0]

    return {
        "message": f"Chat interview started for {role}. Answer the question. Type 'stop' anytime to finish.",
        "interview_id": new_interview.id,
        "course": role,
        "difficulty": data.difficulty,
        "question": {
            "id": first_question.id,
            "question_text": first_question.question_text,
        },
    }


@app.post("/chat-answer")
def chat_answer(data: ChatAnswerRequest, db: Session = Depends(get_db)):
    interview = db.query(Interview).filter(Interview.id == data.interview_id).first()

    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    clean_answer = data.user_answer.strip().lower()

    if clean_answer in STOP_WORDS:
        report = build_interview_report(data.interview_id, db)
        return {
            "finished": True,
            "message": "Interview stopped. Final result generated.",
            "report": report,
        }

    if not data.question_id:
        raise HTTPException(status_code=400, detail="question_id is required")

    question = db.query(Question).filter(Question.id == data.question_id).first()

    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    previous_attempts_for_same_question = (
        db.query(Answer)
        .filter(
            Answer.interview_id == data.interview_id,
            Answer.question_id == data.question_id,
        )
        .count()
    )

    keyword_score, found_keywords, missing_keywords = calculate_keyword_score(
        data.user_answer,
        question.expected_keywords,
    )

    depth_score = calculate_depth_score(data.user_answer)
    communication_score = calculate_communication_score(data.user_answer)
    relevance_score = round((keyword_score * 0.6) + (depth_score * 0.4), 2)

    feedback = generate_feedback(
        keyword_score,
        depth_score,
        communication_score,
        missing_keywords,
    )

    new_answer = Answer(
        interview_id=data.interview_id,
        question_id=data.question_id,
        user_answer=data.user_answer,
        relevance_score=relevance_score,
        keyword_score=keyword_score,
        depth_score=depth_score,
        communication_score=communication_score,
        feedback=feedback,
    )

    db.add(new_answer)
    db.commit()
    db.refresh(new_answer)

    answer_feedback = {
        "question": question.question_text,
        "scores": {
            "relevance_score": relevance_score,
            "keyword_score": keyword_score,
            "depth_score": depth_score,
            "communication_score": communication_score,
        },
        "found_keywords": found_keywords,
        "missing_keywords": missing_keywords,
        "feedback": feedback,
    }

    should_ask_followup = (
        keyword_score < 60
        and missing_keywords
        and previous_attempts_for_same_question == 0
    )

    if should_ask_followup:
        followup_text = create_followup_question(question, missing_keywords)

        return {
            "finished": False,
            "message": "Your answer needs improvement. Asking one follow-up question.",
            "answer_feedback": answer_feedback,
            "next_question": {
                "id": question.id,
                "question_text": followup_text,
                "is_followup": True,
            },
        }

    answered_question_ids = [
        ans.question_id
        for ans in db.query(Answer)
        .filter(Answer.interview_id == data.interview_id)
        .all()
    ]

    all_questions = get_questions_for_role(db, interview.role, interview.difficulty)

    next_question = None

    for q in all_questions:
        if q.id not in answered_question_ids:
            next_question = q
            break

    if not next_question:
        report = build_interview_report(data.interview_id, db)
        return {
            "finished": True,
            "message": "All available questions completed. Final result generated.",
            "answer_feedback": answer_feedback,
            "report": report,
        }

    return {
        "finished": False,
        "message": "Answer evaluated. Here is your next question.",
        "answer_feedback": answer_feedback,
        "next_question": {
            "id": next_question.id,
            "question_text": next_question.question_text,
            "is_followup": False,
        },
    }


@app.post("/save-video-analysis")
def save_video_analysis(
    data: SaveVideoAnalysisRequest,
    db: Session = Depends(get_db),
):
    interview = db.query(Interview).filter(Interview.id == data.interview_id).first()

    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    existing_analysis = (
        db.query(VideoAnalysis)
        .filter(VideoAnalysis.interview_id == data.interview_id)
        .first()
    )

    if existing_analysis:
        existing_analysis.face_visible_score = data.face_visible_score
        existing_analysis.eye_contact_score = data.eye_contact_score
        existing_analysis.stability_score = data.stability_score
        existing_analysis.video_score = data.video_score
        existing_analysis.frames_analyzed = data.frames_analyzed
        existing_analysis.face_missing_frames = data.face_missing_frames
        existing_analysis.looking_away_frames = data.looking_away_frames
        existing_analysis.status = data.status

        db.commit()
        db.refresh(existing_analysis)

        return {
            "message": "Video analysis updated successfully",
            "video_score": existing_analysis.video_score,
        }

    new_analysis = VideoAnalysis(
        interview_id=data.interview_id,
        face_visible_score=data.face_visible_score,
        eye_contact_score=data.eye_contact_score,
        stability_score=data.stability_score,
        video_score=data.video_score,
        frames_analyzed=data.frames_analyzed,
        face_missing_frames=data.face_missing_frames,
        looking_away_frames=data.looking_away_frames,
        status=data.status,
    )

    db.add(new_analysis)
    db.commit()
    db.refresh(new_analysis)

    return {
        "message": "Video analysis saved successfully",
        "video_score": new_analysis.video_score,
    }


@app.get("/interview-report/{interview_id}")
def interview_report(interview_id: int, db: Session = Depends(get_db)):
    return build_interview_report(interview_id, db)


@app.get("/user-history/{user_id}")
def user_history(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    interviews = (
        db.query(Interview)
        .filter(Interview.user_id == user_id)
        .order_by(Interview.created_at.desc())
        .all()
    )

    history = []

    total_score_sum = 0
    completed_count = 0

    all_keyword_scores = []
    all_depth_scores = []
    all_communication_scores = []
    all_video_scores = []

    for interview in interviews:
        answers = db.query(Answer).filter(Answer.interview_id == interview.id).all()

        video_analysis = (
            db.query(VideoAnalysis)
            .filter(VideoAnalysis.interview_id == interview.id)
            .first()
        )

        if answers:
            avg_keyword = round(sum(a.keyword_score for a in answers) / len(answers), 2)
            avg_depth = round(sum(a.depth_score for a in answers) / len(answers), 2)
            avg_communication = round(
                sum(a.communication_score for a in answers) / len(answers),
                2,
            )
        else:
            avg_keyword = 0
            avg_depth = 0
            avg_communication = 0

        video_score = video_analysis.video_score if video_analysis else 0

        if interview.overall_score:
            total_score_sum += interview.overall_score
            completed_count += 1

        all_keyword_scores.append(avg_keyword)
        all_depth_scores.append(avg_depth)
        all_communication_scores.append(avg_communication)

        if video_score:
            all_video_scores.append(video_score)

        history.append(
            {
                "interview_id": interview.id,
                "role": interview.role,
                "difficulty": interview.difficulty,
                "mode": interview.mode,
                "overall_score": interview.overall_score,
                "keyword_score": avg_keyword,
                "depth_score": avg_depth,
                "communication_score": avg_communication,
                "video_score": video_score,
                "created_at": interview.created_at.isoformat()
                if interview.created_at
                else None,
            }
        )

    average_score = (
        round(total_score_sum / completed_count, 2)
        if completed_count > 0
        else 0
    )

    best_score = max(
        [i.overall_score for i in interviews if i.overall_score],
        default=0,
    )

    weak_areas = {
        "Technical Keywords": round(
            sum(all_keyword_scores) / len(all_keyword_scores),
            2,
        )
        if all_keyword_scores
        else 0,
        "Answer Depth": round(
            sum(all_depth_scores) / len(all_depth_scores),
            2,
        )
        if all_depth_scores
        else 0,
        "Communication": round(
            sum(all_communication_scores) / len(all_communication_scores),
            2,
        )
        if all_communication_scores
        else 0,
        "Video Presence": round(
            sum(all_video_scores) / len(all_video_scores),
            2,
        )
        if all_video_scores
        else 0,
    }

    weak_area = min(weak_areas, key=weak_areas.get) if weak_areas else "Not enough data"

    return {
        "user_id": user.id,
        "name": user.name,
        "total_interviews": len(interviews),
        "completed_interviews": completed_count,
        "average_score": average_score,
        "best_score": best_score,
        "weak_area": weak_area,
        "weak_area_scores": weak_areas,
        "history": history,
    }