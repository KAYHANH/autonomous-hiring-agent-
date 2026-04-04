const state = {
  jobs: [],
  weights: {},
  leaderboard: [],
  totalCandidates: 0,
  selectedJobId: "python-backend-intern",
  selectedCandidate: null,
  interviewSession: null,
};

const elements = {
  statusStrip: document.getElementById("statusStrip"),
  jobSelect: document.getElementById("jobSelect"),
  seedCount: document.getElementById("seedCount"),
  seedButton: document.getElementById("seedButton"),
  rankButton: document.getElementById("rankButton"),
  loadCurrentButton: document.getElementById("loadCurrentButton"),
  weightsPanel: document.getElementById("weightsPanel"),
  leaderboardBody: document.getElementById("leaderboardBody"),
  casefilePanel: document.getElementById("casefilePanel"),
  detectionText: document.getElementById("detectionText"),
  detectionPanel: document.getElementById("detectionPanel"),
  detectButton: document.getElementById("detectButton"),
  snapshotStats: document.getElementById("snapshotStats"),
  startInterviewButton: document.getElementById("startInterviewButton"),
  interviewPanel: document.getElementById("interviewPanel"),
  answerForm: document.getElementById("answerForm"),
  interviewAnswer: document.getElementById("interviewAnswer"),
  hireButton: document.getElementById("hireButton"),
  rejectButton: document.getElementById("rejectButton"),
  jobDetailContent: document.getElementById("jobDetailContent"),
};

function currentJob() {
  return state.jobs.find((job) => job.id === state.selectedJobId) || null;
}

function setStatus(message, tone = "neutral") {
  elements.statusStrip.textContent = message;
  elements.statusStrip.className = "status-strip";
  if (tone === "busy") {
    elements.statusStrip.classList.add("is-busy");
  }
  if (tone === "success") {
    elements.statusStrip.classList.add("is-success");
  }
  if (tone === "error") {
    elements.statusStrip.classList.add("is-error");
  }
}

function formatPercent(value) {
  return `${Math.round(Number(value || 0) * 100)}%`;
}

function formatCompetency(value) {
  return Number(value || 0).toFixed(1);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function apiFetch(path, options = {}) {
  const config = { ...options, headers: { ...(options.headers || {}) } };
  if (config.body && typeof config.body !== "string") {
    config.headers["Content-Type"] = "application/json";
    config.body = JSON.stringify(config.body);
  }

  const response = await fetch(path, config);
  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const data = await response.json();
      message = data.detail || JSON.stringify(data);
    } catch (error) {
      message = await response.text();
    }
    throw new Error(message);
  }
  return response.json();
}

function stageLabel(status) {
  if (status === "shortlisted") {
    return "Qualified";
  }
  if (status === "manual_review") {
    return "Manual review";
  }
  if (status === "screened_out") {
    return "Screened out";
  }
  return "Open";
}

function stageClass(status) {
  if (status === "shortlisted") {
    return "funnel-pill funnel-pass";
  }
  if (status === "manual_review") {
    return "funnel-pill funnel-review";
  }
  if (status === "screened_out") {
    return "funnel-pill funnel-out";
  }
  return "funnel-pill";
}

function verdictLabel(aiDetection) {
  const verdict = aiDetection?.verdict || "review";
  if (verdict === "high_risk" || verdict === "likely_ai") {
    return "High risk";
  }
  if (verdict === "grounded" || verdict === "likely_human") {
    return "Grounded";
  }
  return "Review";
}

function verdictClass(aiDetection) {
  const verdict = aiDetection?.verdict || "review";
  if (verdict === "high_risk" || verdict === "likely_ai") {
    return "ai-pill ai-high";
  }
  if (verdict === "grounded" || verdict === "likely_human") {
    return "ai-pill ai-low";
  }
  return "ai-pill";
}

function renderJobDetails() {
  const job = currentJob();
  if (!job) {
    elements.jobDetailContent.innerHTML = '<p class="muted-copy">No job selected.</p>';
    return;
  }

  elements.jobDetailContent.innerHTML = `
    <p class="muted-copy">${escapeHtml(job.description)}</p>
    <dl class="job-facts">
      <div>
        <dt>Company</dt>
        <dd>${escapeHtml(job.company)}</dd>
      </div>
      <div>
        <dt>Location</dt>
        <dd>${escapeHtml(job.location)} &middot; ${escapeHtml(job.mode)}</dd>
      </div>
      <div>
        <dt>Experience floor</dt>
        <dd>${escapeHtml(job.min_experience_years)} years</dd>
      </div>
      <div>
        <dt>Target skills</dt>
        <dd>${escapeHtml(job.skills.join(", "))}</dd>
      </div>
    </dl>
  `;
}

function renderWeights() {
  const entries = Object.entries(state.weights).sort((a, b) => b[1] - a[1]);
  if (!entries.length) {
    elements.weightsPanel.innerHTML = '<p class="muted-copy">Weights are not available yet.</p>';
    return;
  }

  elements.weightsPanel.innerHTML = entries
    .map(
      ([metric, weight]) => `
        <div class="weight-row">
          <header>
            <strong>${escapeHtml(metric.replaceAll("_", " "))}</strong>
            <span>${Number(weight).toFixed(3)}</span>
          </header>
          <div class="weight-track">
            <div class="weight-fill" style="width:${Math.max(6, Number(weight) * 100)}%"></div>
          </div>
        </div>
      `,
    )
    .join("");
}

function renderSnapshot() {
  const rows = [
    {
      label: "Pool",
      value: state.totalCandidates ? `${state.totalCandidates} total` : "empty",
    },
    {
      label: "Top score",
      value: state.leaderboard[0] ? state.leaderboard[0].score.toFixed(2) : "-",
    },
    {
      label: "Selection",
      value: state.selectedCandidate ? state.selectedCandidate.name : "none",
    },
  ];

  elements.snapshotStats.innerHTML = rows
    .map(
      (row) => `
        <div>
          <dt>${escapeHtml(row.label)}</dt>
          <dd>${escapeHtml(row.value)}</dd>
        </div>
      `,
    )
    .join("");
}

function renderLeaderboard() {
  if (!state.leaderboard.length) {
    elements.leaderboardBody.innerHTML = `
      <tr>
        <td colspan="6">
          <div class="empty-state">No ranked candidates yet. Seed the demo pool or refresh the current job.</div>
        </td>
      </tr>
    `;
    return;
  }

  elements.leaderboardBody.innerHTML = state.leaderboard
    .map(
      (candidate) => `
        <tr
          class="leaderboard-row ${state.selectedCandidate?.candidate_id === candidate.candidate_id ? "is-selected" : ""}"
          data-candidate-id="${escapeHtml(candidate.candidate_id)}"
        >
          <td>${candidate.rank_position ?? "-"}</td>
          <td class="candidate-cell">
            <strong>${escapeHtml(candidate.name)}</strong>
            <span>${escapeHtml(candidate.email)}</span>
          </td>
          <td><span class="${stageClass(candidate.status)}">${escapeHtml(stageLabel(candidate.status))}</span></td>
          <td>${escapeHtml(candidate.location || "-")}</td>
          <td class="score-cell">
            <strong>${candidate.score.toFixed(2)}</strong>
            <span>Fit ${formatPercent(candidate.score_breakdown?.skill_match)}</span>
          </td>
          <td><span class="${verdictClass(candidate.ai_detection)}">${escapeHtml(verdictLabel(candidate.ai_detection))}</span></td>
        </tr>
      `,
    )
    .join("");

  document.querySelectorAll(".leaderboard-row").forEach((row) => {
    row.addEventListener("click", () => {
      selectCandidate(row.dataset.candidateId);
    });
  });
}

function renderAuthenticityPanel(result) {
  if (!result) {
    return '<p class="muted-copy">Run analysis to inspect the current text.</p>';
  }

  const heuristics = result.heuristics || {};
  return `
    <h3>${escapeHtml(verdictLabel(result))}</h3>
    <p class="muted-copy">Authenticity confidence: ${formatPercent(result.authenticity_signal)}</p>
    <div class="detection-grid">
      <article>
        <span class="label">Risk score</span>
        <strong>${Number(result.combined_score).toFixed(3)}</strong>
        <p class="muted-copy">${heuristics.unsupported_claims || 0} unsupported claims &middot; ${heuristics.generic_phrase_hits || 0} generic phrases</p>
      </article>
      <article>
        <span class="label">Grounded evidence</span>
        <strong>${heuristics.evidence_hits || 0}</strong>
        <p class="muted-copy">${heuristics.action_word_hits || 0} action words &middot; ${heuristics.concrete_hint_hits || 0} concrete details</p>
      </article>
    </div>
    <p class="muted-copy detector-note">Local heuristics only. GPT-2 stayed disabled after evaluation feedback.</p>
  `;
}

function renderDetectionPanel(result) {
  elements.detectionPanel.innerHTML = renderAuthenticityPanel(result);
}

function renderFeatureList(features) {
  return Object.entries(features || {})
    .map(
      ([metric, value]) => `
        <li>
          <strong>${escapeHtml(metric.replaceAll("_", " "))}</strong>
          <small>${formatPercent(value)}</small>
        </li>
      `,
    )
    .join("");
}

function renderCompetencyGrid(summary) {
  if (!summary || !Object.keys(summary).length) {
    return "";
  }

  return `
    <div class="competency-grid">
      ${Object.entries(summary)
        .map(
          ([metric, value]) => `
            <article>
              <span>${escapeHtml(metric.replaceAll("_", " "))}</span>
              <strong>${formatCompetency(value)}</strong>
            </article>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderCasefile() {
  const candidate = state.selectedCandidate;
  if (!candidate) {
    elements.casefilePanel.innerHTML =
      '<p class="muted-copy">Choose a ranked candidate to inspect parsed resume data, funnel fit, and current authenticity signal.</p>';
    return;
  }

  const resume = candidate.parsed_resume || {};
  const projects = resume.projects || [];
  const skills = resume.skills || [];
  const features = candidate.score_breakdown || {};
  const evidenceExamples = resume.evidence_examples || [];
  const funnelNotes = candidate.explanation || [];

  elements.casefilePanel.innerHTML = `
    <h3 class="casefile-name">${escapeHtml(candidate.name)}</h3>
    <p class="identity-line">${escapeHtml(candidate.email)} &middot; ${escapeHtml(candidate.location || "Unknown location")}</p>

    <div class="metric-grid">
      <article>
        <span>Rank</span>
        <strong>${candidate.rank_position ?? "-"}</strong>
      </article>
      <article>
        <span>Score</span>
        <strong>${candidate.score.toFixed(2)}</strong>
      </article>
      <article>
        <span>Funnel stage</span>
        <strong>${escapeHtml(stageLabel(candidate.status))}</strong>
      </article>
      <article>
        <span>Authenticity</span>
        <strong>${escapeHtml(verdictLabel(candidate.ai_detection))}</strong>
      </article>
    </div>

    <section class="stack">
      <span class="label">Summary</span>
      <p>${escapeHtml(resume.summary || "No summary available.")}</p>
    </section>

    <section class="stack">
      <span class="label">Funnel notes</span>
      <ul class="feature-list">
        ${funnelNotes.map((line) => `<li>${escapeHtml(line)}</li>`).join("")}
      </ul>
    </section>

    <section class="stack">
      <span class="label">Feature scores</span>
      <ul class="feature-list">
        ${renderFeatureList(features)}
      </ul>
    </section>

    <section class="stack">
      <span class="label">Evidence highlights</span>
      <ul class="skill-lines">
        ${evidenceExamples.map((line) => `<li>${escapeHtml(line)}</li>`).join("") || "<li>No evidence extracted.</li>"}
      </ul>
    </section>

    <section class="stack">
      <span class="label">Parsed skills</span>
      <ul class="skill-lines">
        ${skills.map((skill) => `<li>${escapeHtml(skill)}</li>`).join("") || "<li>No skills parsed.</li>"}
      </ul>
    </section>

    <section class="stack">
      <span class="label">Projects</span>
      <ol class="project-list">
        ${projects.map((project) => `<li>${escapeHtml(project)}</li>`).join("") || "<li>No projects parsed.</li>"}
      </ol>
    </section>
  `;
}

function renderTranscriptItem(item) {
  const competencyLine = Object.entries(item.competencies || {})
    .map(([name, value]) => `${name.replaceAll("_", " ")} ${formatCompetency(value)}`)
    .join(" | ");
  return `
    <li>
      <strong>Round ${item.round} | Q${item.question_index + 1}</strong>
      <p class="muted-copy">${escapeHtml(item.question)}</p>
      <p>${escapeHtml(item.answer)}</p>
      <small class="muted-copy">Overall ${Number(item.score).toFixed(2)}</small>
      <div class="transcript-metrics">${escapeHtml(competencyLine)}</div>
    </li>
  `;
}

function renderInterview() {
  const session = state.interviewSession;
  const candidate = state.selectedCandidate;

  if (!candidate) {
    elements.interviewPanel.innerHTML = '<p class="muted-copy">Select a candidate to open the interview flow.</p>';
    return;
  }

  if (!session) {
    elements.interviewPanel.innerHTML = `
      <p class="muted-copy">Ready to start the two-round flow for ${escapeHtml(candidate.name)}.</p>
      <div class="question-block">
        <h3>No active session</h3>
        <p class="muted-copy">Use "Start with selected" to open round one and store competency evidence in SQLite.</p>
      </div>
    `;
    return;
  }

  const transcriptHtml = (session.transcript || []).map(renderTranscriptItem).join("");
  const competencySummary = renderCompetencyGrid(session.competency_summary);

  if (session.status === "completed") {
    elements.interviewPanel.innerHTML = `
      <div class="question-block">
        <h3>${escapeHtml(session.decision)}</h3>
        <p class="muted-copy">Final average: ${Number(session.final_average || 0).toFixed(2)}</p>
        <p class="muted-copy">${escapeHtml(session.decision_rationale || "")}</p>
      </div>
      ${competencySummary}
      <ul class="transcript-list">${transcriptHtml}</ul>
    `;
    return;
  }

  const roundAverage = session.round_summary?.average;
  elements.interviewPanel.innerHTML = `
    <div class="question-block">
      <h3>Round ${session.current_round}</h3>
      <p>${escapeHtml(session.next_question || "Next question unavailable.")}</p>
      <p class="muted-copy">Current round average: ${roundAverage ? Number(roundAverage).toFixed(2) : "Not enough answers yet."}</p>
    </div>
    ${competencySummary}
    <ul class="transcript-list">${transcriptHtml || "<li><p class='muted-copy'>No answers stored yet.</p></li>"}</ul>
  `;
}

function selectCandidate(candidateId) {
  const candidate = state.leaderboard.find((entry) => entry.candidate_id === candidateId) || null;
  state.selectedCandidate = candidate;
  state.interviewSession = null;
  renderLeaderboard();
  renderCasefile();
  renderSnapshot();
  renderInterview();

  if (candidate?.parsed_resume?.summary) {
    elements.detectionText.value = candidate.parsed_resume.summary;
  } else if (candidate?.resume_text) {
    elements.detectionText.value = candidate.resume_text;
  }

  renderDetectionPanel(candidate?.ai_detection || null);
}

async function loadJobs() {
  state.jobs = await apiFetch("/mock/internshala/jobs");
  elements.jobSelect.innerHTML = state.jobs
    .map(
      (job) => `<option value="${escapeHtml(job.id)}" ${job.id === state.selectedJobId ? "selected" : ""}>${escapeHtml(job.title)}</option>`,
    )
    .join("");

  if (!state.jobs.some((job) => job.id === state.selectedJobId) && state.jobs[0]) {
    state.selectedJobId = state.jobs[0].id;
    elements.jobSelect.value = state.selectedJobId;
  }

  renderJobDetails();
}

async function loadWeights() {
  state.weights = await apiFetch("/weights");
  renderWeights();
}

async function loadLeaderboard() {
  const data = await apiFetch(`/jobs/${state.selectedJobId}/leaderboard?limit=25`);
  state.leaderboard = data.results || [];
  state.totalCandidates = data.total_candidates || state.leaderboard.length;
  renderLeaderboard();

  if (state.leaderboard.length) {
    const nextId =
      state.selectedCandidate && state.leaderboard.some((item) => item.candidate_id === state.selectedCandidate.candidate_id)
        ? state.selectedCandidate.candidate_id
        : state.leaderboard[0].candidate_id;
    selectCandidate(nextId);
  } else {
    state.selectedCandidate = null;
    state.interviewSession = null;
    renderCasefile();
    renderInterview();
    renderDetectionPanel(null);
  }
  renderSnapshot();
}

async function loadWorkspace() {
  setStatus("Loading current job state.", "busy");
  try {
    renderJobDetails();
    await Promise.all([loadLeaderboard(), loadWeights()]);
    setStatus("Workspace ready.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function seedDemoPool() {
  setStatus("Seeding demo pool and rebuilding rankings. This can take a moment for 1,000 candidates.", "busy");
  try {
    const payload = {
      job_id: state.selectedJobId,
      candidate_count: Number(elements.seedCount.value),
      seed: 7,
    };
    const result = await apiFetch("/demo/bootstrap", { method: "POST", body: payload });
    await loadWorkspace();
    if (result.top_candidate?.candidate_id) {
      selectCandidate(result.top_candidate.candidate_id);
    }
    setStatus(`Seeded ${result.candidate_count} candidates for ${state.selectedJobId}.`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function refreshRanking() {
  setStatus("Refreshing the funnel for the current job.", "busy");
  try {
    await apiFetch(`/jobs/${state.selectedJobId}/rank`, {
      method: "POST",
      body: { limit: 25 },
    });
    await loadWorkspace();
    setStatus("Ranking refreshed.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function startInterview() {
  if (!state.selectedCandidate) {
    setStatus("Pick a candidate before starting the interview flow.", "error");
    return;
  }

  setStatus(`Opening round one for ${state.selectedCandidate.name}.`, "busy");
  try {
    state.interviewSession = await apiFetch("/interviews/start", {
      method: "POST",
      body: {
        job_id: state.selectedJobId,
        candidate_id: state.selectedCandidate.candidate_id,
      },
    });
    renderInterview();
    setStatus("Interview session started.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function submitInterviewAnswer(event) {
  event.preventDefault();
  if (!state.interviewSession) {
    setStatus("Start an interview session first.", "error");
    return;
  }

  const answer = elements.interviewAnswer.value.trim();
  if (!answer) {
    setStatus("Type an answer before submitting.", "error");
    return;
  }

  setStatus("Scoring answer and updating competency signals.", "busy");
  try {
    state.interviewSession = await apiFetch(`/interviews/${state.interviewSession.session_id}/answer`, {
      method: "POST",
      body: { answer },
    });
    elements.interviewAnswer.value = "";
    renderInterview();
    setStatus(
      state.interviewSession.status === "completed" ? "Interview session completed." : "Answer stored. Next question ready.",
      "success",
    );
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function analyzeDetectionText() {
  const text = elements.detectionText.value.trim();
  if (!text) {
    setStatus("Paste or load text before running review.", "error");
    return;
  }

  setStatus("Reviewing grounded evidence and unsupported claims.", "busy");
  try {
    const result = await apiFetch("/detection/analyze", {
      method: "POST",
      body: { text },
    });
    renderDetectionPanel(result);
    setStatus("Authenticity signal updated.", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function updateLearning(outcome) {
  if (!state.selectedCandidate) {
    setStatus("Pick a candidate before applying an outcome.", "error");
    return;
  }

  setStatus(`Recording ${outcome} feedback and adjusting weights.`, "busy");
  try {
    const currentCandidateId = state.selectedCandidate.candidate_id;
    const result = await apiFetch("/learning/update", {
      method: "POST",
      body: {
        outcomes: [
          {
            job_id: state.selectedJobId,
            candidate_id: currentCandidateId,
            outcome,
          },
        ],
      },
    });
    state.weights = result.weights || {};
    renderWeights();
    await loadLeaderboard();
    if (currentCandidateId) {
      selectCandidate(currentCandidateId);
    }
    setStatus(`Learning loop updated from outcome: ${outcome}.`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

function bindEvents() {
  elements.jobSelect.addEventListener("change", async (event) => {
    state.selectedJobId = event.target.value;
    renderJobDetails();
    await loadWorkspace();
  });

  elements.seedButton.addEventListener("click", seedDemoPool);
  elements.rankButton.addEventListener("click", refreshRanking);
  elements.loadCurrentButton.addEventListener("click", loadWorkspace);
  elements.startInterviewButton.addEventListener("click", startInterview);
  elements.answerForm.addEventListener("submit", submitInterviewAnswer);
  elements.detectButton.addEventListener("click", analyzeDetectionText);
  elements.hireButton.addEventListener("click", () => updateLearning("hired"));
  elements.rejectButton.addEventListener("click", () => updateLearning("rejected"));
}

async function bootstrapUi() {
  bindEvents();
  try {
    await loadJobs();
    await loadWorkspace();
  } catch (error) {
    setStatus(error.message, "error");
  }
}

bootstrapUi();
