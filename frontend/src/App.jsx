import { useEffect, useRef, useState } from "react";
import { FaceLandmarker, FilesetResolver } from "@mediapipe/tasks-vision";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
} from "recharts";
import jsPDF from "jspdf";
import html2canvas from "html2canvas";
import "./App.css";
const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

const INITIAL_VIDEO_METRICS = {
  faceVisibleScore: 0,
  eyeContactScore: 0,
  stabilityScore: 0,
  videoScore: 0,
  framesAnalyzed: 0,
  faceMissingFrames: 0,
  lookingAwayFrames: 0,
  status: "Camera not started",
};

function App() {
  const [screen, setScreen] = useState("login");
  const [user, setUser] = useState(null);

  const [loginData, setLoginData] = useState({ email: "", password: "" });

  const [registerData, setRegisterData] = useState({
    name: "",
    email: "",
    password: "",
    target_role: "Python Developer",
  });

  const [interviewConfig, setInterviewConfig] = useState({
    role: "Python Developer",
    difficulty: "Mixed",
    mode: "Technical",
  });

  const [chatConfig, setChatConfig] = useState({
    course: "Python",
    difficulty: "Mixed",
  });

  const [interview, setInterview] = useState(null);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [answerText, setAnswerText] = useState("");
  const [answerFeedback, setAnswerFeedback] = useState(null);
  const [report, setReport] = useState(null);
  const [historyData, setHistoryData] = useState(null);
  const [loading, setLoading] = useState(false);

  const [chatInterview, setChatInterview] = useState(null);
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState("");

  const [isListening, setIsListening] = useState(false);

  const videoRef = useRef(null);
  const cameraStreamRef = useRef(null);
  const faceLandmarkerRef = useRef(null);
  const animationFrameRef = useRef(null);
  const reportRef = useRef(null);

  const [cameraOn, setCameraOn] = useState(false);
  const [videoMetrics, setVideoMetrics] = useState(INITIAL_VIDEO_METRICS);

  const videoStatsRef = useRef({
    totalFrames: 0,
    visibleFrames: 0,
    missingFrames: 0,
    lookingAwayFrames: 0,
    unstableFrames: 0,
    lastNoseX: null,
    lastNoseY: null,
  });

  useEffect(() => {
    if (cameraOn && videoRef.current && cameraStreamRef.current) {
      videoRef.current.srcObject = cameraStreamRef.current;

      videoRef.current.onloadedmetadata = () => {
        videoRef.current.play();
        startVideoAnalysisLoop();
      };
    }

    return () => {
      if (!cameraOn) cancelVideoAnalysisLoop();
    };
  }, [cameraOn]);

  function resetVideoMetrics() {
    videoStatsRef.current = {
      totalFrames: 0,
      visibleFrames: 0,
      missingFrames: 0,
      lookingAwayFrames: 0,
      unstableFrames: 0,
      lastNoseX: null,
      lastNoseY: null,
    };

    setVideoMetrics(INITIAL_VIDEO_METRICS);
  }

  async function loadFaceLandmarker() {
    if (faceLandmarkerRef.current) return faceLandmarkerRef.current;

    const filesetResolver = await FilesetResolver.forVisionTasks(
      "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@latest/wasm"
    );

    const faceLandmarker = await FaceLandmarker.createFromOptions(
      filesetResolver,
      {
        baseOptions: {
          modelAssetPath:
            "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
          delegate: "GPU",
        },
        runningMode: "VIDEO",
        numFaces: 1,
      }
    );

    faceLandmarkerRef.current = faceLandmarker;
    return faceLandmarker;
  }

  function calculateVideoMetrics() {
    const stats = videoStatsRef.current;

    if (stats.totalFrames === 0) return INITIAL_VIDEO_METRICS;

    const faceVisibleScore = Math.round(
      (stats.visibleFrames / stats.totalFrames) * 100
    );

    const eyeContactScore = Math.round(
      ((stats.visibleFrames - stats.lookingAwayFrames) /
        Math.max(stats.visibleFrames, 1)) *
        100
    );

    const stabilityScore = Math.round(
      ((stats.visibleFrames - stats.unstableFrames) /
        Math.max(stats.visibleFrames, 1)) *
        100
    );

    const videoScore = Math.round(
      faceVisibleScore * 0.45 + eyeContactScore * 0.35 + stabilityScore * 0.2
    );

    let status = "Good camera presence";

    if (faceVisibleScore < 60) status = "Face is not visible enough";
    else if (eyeContactScore < 60) status = "You are looking away too often";
    else if (stabilityScore < 60) status = "Too much head movement";

    return {
      faceVisibleScore,
      eyeContactScore,
      stabilityScore,
      videoScore,
      framesAnalyzed: stats.totalFrames,
      faceMissingFrames: stats.missingFrames,
      lookingAwayFrames: stats.lookingAwayFrames,
      status,
    };
  }

  function startVideoAnalysisLoop() {
    cancelVideoAnalysisLoop();

    const analyze = () => {
      const video = videoRef.current;
      const faceLandmarker = faceLandmarkerRef.current;

      if (
        !video ||
        !faceLandmarker ||
        video.readyState < 2 ||
        video.videoWidth === 0 ||
        video.videoHeight === 0
      ) {
        animationFrameRef.current = requestAnimationFrame(analyze);
        return;
      }

      const result = faceLandmarker.detectForVideo(video, performance.now());

      const stats = videoStatsRef.current;
      stats.totalFrames += 1;

      if (!result.faceLandmarks || result.faceLandmarks.length === 0) {
        stats.missingFrames += 1;
      } else {
        stats.visibleFrames += 1;

        const landmarks = result.faceLandmarks[0];
        const nose = landmarks[1];
        const leftEyeOuter = landmarks[33];
        const rightEyeOuter = landmarks[263];

        const eyeCenterX = (leftEyeOuter.x + rightEyeOuter.x) / 2;
        const eyeCenterY = (leftEyeOuter.y + rightEyeOuter.y) / 2;

        const lookingAway =
          Math.abs(nose.x - eyeCenterX) > 0.08 ||
          Math.abs(nose.y - eyeCenterY) > 0.16;

        if (lookingAway) stats.lookingAwayFrames += 1;

        if (stats.lastNoseX !== null && stats.lastNoseY !== null) {
          const movement =
            Math.abs(nose.x - stats.lastNoseX) +
            Math.abs(nose.y - stats.lastNoseY);

          if (movement > 0.08) stats.unstableFrames += 1;
        }

        stats.lastNoseX = nose.x;
        stats.lastNoseY = nose.y;
      }

      if (stats.totalFrames % 8 === 0) {
        setVideoMetrics(calculateVideoMetrics());
      }

      animationFrameRef.current = requestAnimationFrame(analyze);
    };

    animationFrameRef.current = requestAnimationFrame(analyze);
  }

  function cancelVideoAnalysisLoop() {
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
  }

  function startVoiceInput(target = "normal") {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      alert("Voice recognition is not supported in this browser. Use Google Chrome.");
      return;
    }

    const recognition = new SpeechRecognition();

    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.continuous = false;

    recognition.onstart = () => setIsListening(true);

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;

      if (target === "chat") {
        setChatInput((prev) =>
          prev.trim() ? prev + " " + transcript : transcript
        );
      } else {
        setAnswerText((prev) =>
          prev.trim() ? prev + " " + transcript : transcript
        );
      }
    };

    recognition.onerror = () => {
      alert("Voice recognition failed. Try again.");
      setIsListening(false);
    };

    recognition.onend = () => setIsListening(false);

    recognition.start();
  }

  async function startCamera() {
    try {
      setLoading(true);
      await loadFaceLandmarker();

      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: false,
      });

      cameraStreamRef.current = stream;
      resetVideoMetrics();
      setCameraOn(true);
    } catch (error) {
      console.error(error);
      alert("Camera permission denied, model loading failed, or camera not available.");
    } finally {
      setLoading(false);
    }
  }

  function stopCamera() {
    cancelVideoAnalysisLoop();

    if (cameraStreamRef.current) {
      cameraStreamRef.current.getTracks().forEach((track) => track.stop());
      cameraStreamRef.current = null;
    }

    if (videoRef.current) videoRef.current.srcObject = null;

    setCameraOn(false);
  }

  async function registerUser(e) {
    e.preventDefault();
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(registerData),
      });

      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Registration failed");
        return;
      }

      alert("Registration successful. Now login.");
      setScreen("login");
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  async function loginUser(e) {
    e.preventDefault();
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(loginData),
      });

      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Login failed");
        return;
      }

      setUser(data.user);
      setScreen("dashboard");
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  async function startInterview() {
    if (!user) {
      alert("Please login first");
      return;
    }

    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/start-interview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: user.id,
          role: interviewConfig.role,
          difficulty: interviewConfig.difficulty,
          mode: interviewConfig.mode,
        }),
      });

      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Could not start interview");
        return;
      }

      setInterview(data);
      setCurrentQuestionIndex(0);
      setAnswerText("");
      setAnswerFeedback(null);
      setReport(null);
      resetVideoMetrics();
      setScreen("interview");
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  async function submitAnswer() {
    if (!answerText.trim()) {
      alert("Please type or speak your answer");
      return;
    }

    const currentQuestion = interview.questions[currentQuestionIndex];

    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/submit-answer`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          interview_id: interview.interview_id,
          question_id: currentQuestion.id,
          user_answer: answerText,
        }),
      });

      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Could not submit answer");
        return;
      }

      setAnswerFeedback(data);
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  function nextQuestion() {
    if (currentQuestionIndex < interview.questions.length - 1) {
      setCurrentQuestionIndex(currentQuestionIndex + 1);
      setAnswerText("");
      setAnswerFeedback(null);
    } else {
      getReport();
    }
  }

  async function getReport() {
    setLoading(true);

    try {
      await fetch(`${API_BASE}/save-video-analysis`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          interview_id: interview.interview_id,
          face_visible_score: videoMetrics.faceVisibleScore,
          eye_contact_score: videoMetrics.eyeContactScore,
          stability_score: videoMetrics.stabilityScore,
          video_score: videoMetrics.videoScore,
          frames_analyzed: videoMetrics.framesAnalyzed,
          face_missing_frames: videoMetrics.faceMissingFrames,
          looking_away_frames: videoMetrics.lookingAwayFrames,
          status: videoMetrics.status,
        }),
      });

      const res = await fetch(
        `${API_BASE}/interview-report/${interview.interview_id}`
      );

      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Could not get report");
        return;
      }

      setReport({
        ...data,
        videoMetrics: {
          faceVisibleScore:
            data.video_analysis?.face_visible_score ??
            videoMetrics.faceVisibleScore,
          eyeContactScore:
            data.video_analysis?.eye_contact_score ??
            videoMetrics.eyeContactScore,
          stabilityScore:
            data.video_analysis?.stability_score ?? videoMetrics.stabilityScore,
          videoScore: data.video_analysis?.video_score ?? videoMetrics.videoScore,
          status: data.video_analysis?.status ?? videoMetrics.status,
        },
      });

      stopCamera();
      setScreen("report");
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  async function startChatInterview() {
    if (!user) {
      alert("Please login first");
      return;
    }

    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/start-chat-interview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: user.id,
          course: chatConfig.course,
          difficulty: chatConfig.difficulty,
        }),
      });

      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Could not start chat interview");
        return;
      }

      setChatInterview({
        interview_id: data.interview_id,
        currentQuestion: data.question,
      });

      setChatMessages([
        { sender: "bot", text: data.message },
        { sender: "bot", text: data.question.question_text },
      ]);

      setChatInput("");
      setReport(null);
      setScreen("chat");
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  async function sendChatAnswer(customAnswer = null) {
    const finalAnswer = customAnswer ?? chatInput;

    if (!finalAnswer.trim()) {
      alert("Please type or speak your answer");
      return;
    }

    setLoading(true);

    try {
      const userMessage = { sender: "user", text: finalAnswer };

      const res = await fetch(`${API_BASE}/chat-answer`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          interview_id: chatInterview.interview_id,
          question_id: chatInterview.currentQuestion?.id,
          user_answer: finalAnswer,
        }),
      });

      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Could not submit chat answer");
        return;
      }

      let newMessages = [...chatMessages, userMessage];

      if (data.answer_feedback) {
        newMessages.push({
          sender: "bot",
          text: `Feedback: ${data.answer_feedback.feedback}`,
        });

        newMessages.push({
          sender: "bot",
          text: `Scores → Keyword: ${data.answer_feedback.scores.keyword_score}, Depth: ${data.answer_feedback.scores.depth_score}, Communication: ${data.answer_feedback.scores.communication_score}`,
        });
      }

      if (data.finished) {
        newMessages.push({
          sender: "bot",
          text: data.message,
        });

        newMessages.push({
          sender: "bot",
          text: `Final Score: ${data.report.overall_score}/100 | Readiness: ${data.report.readiness}`,
        });

        setReport(data.report);
        setChatInterview({
          ...chatInterview,
          currentQuestion: null,
        });
      } else {
        newMessages.push({
          sender: "bot",
          text: data.next_question.question_text,
        });

        setChatInterview({
          ...chatInterview,
          currentQuestion: data.next_question,
        });
      }

      setChatMessages(newMessages);
      setChatInput("");
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  async function downloadReportPDF() {
    if (!reportRef.current) {
      alert("Report not found");
      return;
    }

    const canvas = await html2canvas(reportRef.current, {
      scale: 2,
      useCORS: true,
    });

    const imgData = canvas.toDataURL("image/png");
    const pdf = new jsPDF("p", "mm", "a4");

    const pdfWidth = pdf.internal.pageSize.getWidth();
    const pdfHeight = pdf.internal.pageSize.getHeight();

    const imgWidth = pdfWidth;
    const imgHeight = (canvas.height * imgWidth) / canvas.width;

    let heightLeft = imgHeight;
    let position = 0;

    pdf.addImage(imgData, "PNG", 0, position, imgWidth, imgHeight);
    heightLeft -= pdfHeight;

    while (heightLeft > 0) {
      position = heightLeft - imgHeight;
      pdf.addPage();
      pdf.addImage(imgData, "PNG", 0, position, imgWidth, imgHeight);
      heightLeft -= pdfHeight;
    }

    pdf.save("InterviewIQ_Final_Report.pdf");
  }

  async function loadHistory() {
    if (!user) {
      alert("Please login first");
      return;
    }

    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/user-history/${user.id}`);
      const data = await res.json();

      if (!res.ok) {
        alert(data.detail || "Could not load history");
        return;
      }

      setHistoryData(data);
      setScreen("history");
    } catch {
      alert("Backend not connected");
    } finally {
      setLoading(false);
    }
  }

  function logout() {
    stopCamera();
    setUser(null);
    setInterview(null);
    setReport(null);
    setHistoryData(null);
    setChatInterview(null);
    setChatMessages([]);
    setScreen("login");
  }

  return (
    <div className="app">
      <header className="header">
        <h1>InterviewIQ</h1>
        <p>AI-Based Voice, Video and Chatbot Interview Practice System</p>

        {user && (
          <button className="logout-btn" onClick={logout}>
            Logout
          </button>
        )}
      </header>

      {screen === "login" && (
        <div className="card">
          <h2>Login</h2>

          <form onSubmit={loginUser}>
            <input
              type="email"
              placeholder="Email"
              value={loginData.email}
              onChange={(e) =>
                setLoginData({ ...loginData, email: e.target.value })
              }
              required
            />

            <input
              type="password"
              placeholder="Password"
              value={loginData.password}
              onChange={(e) =>
                setLoginData({ ...loginData, password: e.target.value })
              }
              required
            />

            <button type="submit" disabled={loading}>
              {loading ? "Logging in..." : "Login"}
            </button>
          </form>

          <p>
            New user?{" "}
            <span onClick={() => setScreen("register")}>Create account</span>
          </p>
        </div>
      )}

      {screen === "register" && (
        <div className="card">
          <h2>Register</h2>

          <form onSubmit={registerUser}>
            <input
              type="text"
              placeholder="Name"
              value={registerData.name}
              onChange={(e) =>
                setRegisterData({ ...registerData, name: e.target.value })
              }
              required
            />

            <input
              type="email"
              placeholder="Email"
              value={registerData.email}
              onChange={(e) =>
                setRegisterData({ ...registerData, email: e.target.value })
              }
              required
            />

            <input
              type="password"
              placeholder="Password"
              value={registerData.password}
              onChange={(e) =>
                setRegisterData({ ...registerData, password: e.target.value })
              }
              required
            />

            <select
              value={registerData.target_role}
              onChange={(e) =>
                setRegisterData({
                  ...registerData,
                  target_role: e.target.value,
                })
              }
            >
              <option>Python Developer</option>
              <option>AI ML Intern</option>
              <option>Data Analyst</option>
              <option>DBMS</option>
              <option>React Developer</option>
              <option>HR Round</option>
            </select>

            <button type="submit" disabled={loading}>
              {loading ? "Creating..." : "Register"}
            </button>
          </form>

          <p>
            Already have account?{" "}
            <span onClick={() => setScreen("login")}>Login</span>
          </p>
        </div>
      )}

      {screen === "dashboard" && (
        <div className="dashboard">
          <div className="welcome-card">
            <h2>Welcome, {user.name}</h2>
            <p>Choose normal mock interview or chatbot-style continuous interview.</p>
          </div>

          <div className="dashboard-grid">
            <div className="card dashboard-card">
              <h2>Normal Mock Interview</h2>

              <label>Role</label>
              <select
                value={interviewConfig.role}
                onChange={(e) =>
                  setInterviewConfig({
                    ...interviewConfig,
                    role: e.target.value,
                  })
                }
              >
                <option>Python Developer</option>
                <option>AI ML Intern</option>
                <option>Data Analyst</option>
                <option>DBMS</option>
                <option>React Developer</option>
                <option>HR Round</option>
              </select>

              <label>Difficulty</label>
              <select
                value={interviewConfig.difficulty}
                onChange={(e) =>
                  setInterviewConfig({
                    ...interviewConfig,
                    difficulty: e.target.value,
                  })
                }
              >
                <option>Mixed</option>
                <option>Beginner</option>
                <option>Intermediate</option>
                <option>Advanced</option>
              </select>

              <label>Mode</label>
              <select
                value={interviewConfig.mode}
                onChange={(e) =>
                  setInterviewConfig({
                    ...interviewConfig,
                    mode: e.target.value,
                  })
                }
              >
                <option>Technical</option>
                <option>HR</option>
                <option>Project Explanation</option>
              </select>

              <button onClick={startInterview} disabled={loading}>
                {loading ? "Starting..." : "Start Mock Interview"}
              </button>
            </div>

            <div className="card dashboard-card">
              <h2>Chatbot Interview Mode</h2>

              <label>Course / Topic</label>
              <select
                value={chatConfig.course}
                onChange={(e) =>
                  setChatConfig({ ...chatConfig, course: e.target.value })
                }
              >
                <option>Python</option>
                <option>AI ML</option>
                <option>Data Analyst</option>
                <option>DBMS</option>
                <option>React</option>
                <option>HR</option>
              </select>

              <label>Difficulty</label>
              <select
                value={chatConfig.difficulty}
                onChange={(e) =>
                  setChatConfig({ ...chatConfig, difficulty: e.target.value })
                }
              >
                <option>Mixed</option>
                <option>Beginner</option>
                <option>Intermediate</option>
                <option>Advanced</option>
              </select>

              <button onClick={startChatInterview} disabled={loading}>
                {loading ? "Starting..." : "Start Chatbot Interview"}
              </button>

              <button
                type="button"
                className="history-btn"
                onClick={loadHistory}
                disabled={loading}
              >
                View Progress Dashboard
              </button>
            </div>
          </div>
        </div>
      )}

      {screen === "interview" && interview && (
        <div className="interview-layout">
          <div className="question-card">
            <p className="question-count">
              Question {currentQuestionIndex + 1} of {interview.questions.length}
            </p>

            <h2>{interview.questions[currentQuestionIndex].question_text}</h2>

            <textarea
              placeholder="Type your answer here or use voice input..."
              value={answerText}
              onChange={(e) => setAnswerText(e.target.value)}
              rows="8"
              disabled={answerFeedback}
            />

            <div className="interview-actions">
              <button
                type="button"
                className="voice-btn"
                onClick={() => startVoiceInput("normal")}
                disabled={isListening || answerFeedback}
              >
                {isListening ? "Listening..." : "🎙️ Speak Answer"}
              </button>

              <button
                type="button"
                className="camera-btn"
                onClick={cameraOn ? stopCamera : startCamera}
                disabled={loading}
              >
                {cameraOn ? "Stop Camera" : "Start Video AI"}
              </button>
            </div>

            {cameraOn && (
              <div className="camera-box">
                <video ref={videoRef} autoPlay muted playsInline></video>

                <div className="video-ai-panel">
                  <h3>Video AI Analysis</h3>

                  <div className="mini-score-grid">
                    <div>
                      <strong>{videoMetrics.faceVisibleScore}</strong>
                      <p>Face Visible</p>
                    </div>

                    <div>
                      <strong>{videoMetrics.eyeContactScore}</strong>
                      <p>Eye Contact</p>
                    </div>

                    <div>
                      <strong>{videoMetrics.stabilityScore}</strong>
                      <p>Stability</p>
                    </div>

                    <div>
                      <strong>{videoMetrics.videoScore}</strong>
                      <p>Video Score</p>
                    </div>
                  </div>

                  <p className="video-status">{videoMetrics.status}</p>
                </div>
              </div>
            )}

            {!answerFeedback && (
              <button onClick={submitAnswer} disabled={loading}>
                {loading ? "Evaluating..." : "Submit Answer"}
              </button>
            )}
          </div>

          {answerFeedback && (
            <div className="feedback-card">
              <h2>Instant Feedback</h2>

              <div className="score-grid">
                <div>
                  <strong>{answerFeedback.scores.keyword_score}</strong>
                  <p>Keyword Score</p>
                </div>

                <div>
                  <strong>{answerFeedback.scores.depth_score}</strong>
                  <p>Depth Score</p>
                </div>

                <div>
                  <strong>{answerFeedback.scores.communication_score}</strong>
                  <p>Communication</p>
                </div>

                <div>
                  <strong>{answerFeedback.scores.relevance_score}</strong>
                  <p>Relevance</p>
                </div>
              </div>

              <p className="feedback-text">{answerFeedback.feedback}</p>

              <button onClick={nextQuestion}>
                {currentQuestionIndex < interview.questions.length - 1
                  ? "Next Question"
                  : "View Final Report"}
              </button>
            </div>
          )}
        </div>
      )}

      {screen === "chat" && chatInterview && (
        <div className="chat-page">
          <div className="chat-header-card">
            <h2>Chatbot Interview Mode</h2>
            <p>
              Answer continuously. Type <strong>stop</strong> to finish and get
              result.
            </p>
          </div>

          <div className="chat-box">
            {chatMessages.map((msg, index) => (
              <div
                key={index}
                className={msg.sender === "bot" ? "bot-message" : "user-message"}
              >
                {msg.text}
              </div>
            ))}
          </div>

          {chatInterview.currentQuestion ? (
            <div className="chat-input-area">
              <textarea
                rows="4"
                placeholder="Type your answer or speak..."
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
              />

              <div className="interview-actions">
                <button
                  type="button"
                  className="voice-btn"
                  onClick={() => startVoiceInput("chat")}
                  disabled={isListening}
                >
                  {isListening ? "Listening..." : "🎙️ Speak"}
                </button>

                <button onClick={() => sendChatAnswer()} disabled={loading}>
                  {loading ? "Checking..." : "Send Answer"}
                </button>

                <button
                  type="button"
                  className="danger-btn"
                  onClick={() => sendChatAnswer("stop")}
                  disabled={loading}
                >
                  Stop & Get Result
                </button>
              </div>
            </div>
          ) : (
            <div className="chat-result-actions">
              <button onClick={() => setScreen("report")}>View Detailed Report</button>
              <button onClick={() => setScreen("dashboard")}>Back to Dashboard</button>
            </div>
          )}
        </div>
      )}

      {screen === "report" && report && (
        <div className="report" ref={reportRef}>
          <div className="report-header">
            <h2>Final Interview Report</h2>
            <h1>{report.overall_score}/100</h1>
            <p>Readiness: {report.readiness}</p>
          </div>

          {report.videoMetrics && (
            <div className="answer-report">
              <h3>Video Communication Analysis</h3>

              <div className="score-grid">
                <div>
                  <strong>{report.videoMetrics.faceVisibleScore}</strong>
                  <p>Face Visibility</p>
                </div>

                <div>
                  <strong>{report.videoMetrics.eyeContactScore}</strong>
                  <p>Eye Contact Approx.</p>
                </div>

                <div>
                  <strong>{report.videoMetrics.stabilityScore}</strong>
                  <p>Head Stability</p>
                </div>

                <div>
                  <strong>{report.videoMetrics.videoScore}</strong>
                  <p>Video Score</p>
                </div>
              </div>

              <p className="feedback-text">
                {report.videoMetrics.status}. This score is based on webcam face
                visibility, looking-away approximation, and head movement stability.
              </p>
            </div>
          )}

          {report.answers.map((item, index) => (
            <div className="answer-report" key={index}>
              <h3>
                Q{index + 1}. {item.question}
              </h3>

              <p>
                <strong>Your answer:</strong> {item.user_answer}
              </p>

              <div className="score-grid">
                <div>
                  <strong>{item.scores.keyword_score}</strong>
                  <p>Keyword</p>
                </div>

                <div>
                  <strong>{item.scores.depth_score}</strong>
                  <p>Depth</p>
                </div>

                <div>
                  <strong>{item.scores.communication_score}</strong>
                  <p>Communication</p>
                </div>

                <div>
                  <strong>{item.scores.final_answer_score}</strong>
                  <p>Final</p>
                </div>
              </div>

              <p className="feedback-text">{item.feedback}</p>
            </div>
          ))}

          <div className="report-actions">
            <button onClick={downloadReportPDF}>Download PDF Report</button>
            <button onClick={() => setScreen("dashboard")}>Practice Again</button>
          </div>
        </div>
      )}

      {screen === "history" && historyData && (
        <div className="report">
          <div className="report-header">
            <h2>Progress Dashboard</h2>
            <p>Total Interviews: {historyData.total_interviews}</p>
            <h1>{historyData.average_score}/100</h1>
            <p>Average Score</p>
          </div>

          <div className="progress-cards">
            <div>
              <strong>{historyData.best_score}</strong>
              <p>Best Score</p>
            </div>

            <div>
              <strong>{historyData.completed_interviews}</strong>
              <p>Completed Interviews</p>
            </div>

            <div>
              <strong>{historyData.weak_area}</strong>
              <p>Weak Area</p>
            </div>
          </div>

          <div className="answer-report">
            <h3>Score Improvement Graph</h3>

            <div className="chart-box">
              <ResponsiveContainer width="100%" height={300}>
                <LineChart
                  data={[...historyData.history]
                    .reverse()
                    .map((item, index) => ({
                      name: `Test ${index + 1}`,
                      score: item.overall_score,
                      video: item.video_score,
                    }))}
                >
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Line type="monotone" dataKey="score" strokeWidth={3} />
                  <Line type="monotone" dataKey="video" strokeWidth={3} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="answer-report">
            <h3>Weak Area Breakdown</h3>

            <div className="score-grid">
              <div>
                <strong>{historyData.weak_area_scores["Technical Keywords"]}</strong>
                <p>Technical Keywords</p>
              </div>

              <div>
                <strong>{historyData.weak_area_scores["Answer Depth"]}</strong>
                <p>Answer Depth</p>
              </div>

              <div>
                <strong>{historyData.weak_area_scores["Communication"]}</strong>
                <p>Communication</p>
              </div>

              <div>
                <strong>{historyData.weak_area_scores["Video Presence"]}</strong>
                <p>Video Presence</p>
              </div>
            </div>
          </div>

          <div className="answer-report">
            <h3>Previous Interviews</h3>

            {historyData.history.length === 0 ? (
              <p>No interviews found.</p>
            ) : (
              historyData.history.map((item) => (
                <div className="history-item" key={item.interview_id}>
                  <h4>
                    {item.role} - {item.mode}
                  </h4>

                  <p>
                    Score: <strong>{item.overall_score}/100</strong>
                  </p>

                  <p>
                    Keyword: {item.keyword_score} | Depth: {item.depth_score} |
                    Communication: {item.communication_score} | Video:{" "}
                    {item.video_score}
                  </p>
                </div>
              ))
            )}
          </div>

          <button onClick={() => setScreen("dashboard")}>Back to Dashboard</button>
        </div>
      )}
    </div>
  );
}

export default App;