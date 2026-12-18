let jobsData = [];
let currentUserProfile = null;
let selectedJobForDetail = null;
let todayOnlyFilter = false;

const jobsListEl = document.getElementById("jobsList");
const jobCountEl = document.getElementById("jobCount");
const appliedListEl = document.getElementById("appliedList");
const appliedCountBadgeEl = document.getElementById("appliedCountBadge");
const navAppliedCountEl = document.getElementById("navAppliedCount");
const todayNewCountEl = document.getElementById("todayNewCount");
const activeUserLabelEl = document.getElementById("activeUserLabel");
const syncStatusTextEl = document.getElementById("syncStatusText");

const searchInputEl = document.getElementById("searchInput");
const categoryFilterEl = document.getElementById("categoryFilter");
const experienceFilterEl = document.getElementById("experienceFilter");
const typeFilterEl = document.getElementById("typeFilter");

function esc(v) {
  return String(v || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function splitSkills(val) {
  if (Array.isArray(val)) return val;
  return String(val || "").split(",").map((s) => s.trim()).filter(Boolean);
}

function calculateResumeSuitabilityPercent(job) {
  const jobSkills = splitSkills(job.skills).map((s) => s.toLowerCase());
  const jobText = `${job.title} ${job.category} ${job.experience_level} ${job.description} ${job.responsibilities}`.toLowerCase();

  const userSkillsText = ((currentUserProfile && currentUserProfile.skills) || "").toLowerCase();
  const userExpStatus = ((currentUserProfile && currentUserProfile.experience_status) || "").toLowerCase();
  const userWorkText = ((currentUserProfile && currentUserProfile.work_experience) || "").toLowerCase();
  const userEduText = ((currentUserProfile && currentUserProfile.education) || "").toLowerCase();

  const profilePool = `${userSkillsText} ${userWorkText} ${userEduText}`.trim();
  if (!profilePool) {
    return { percent: 50, note: "Upload resume / save profile for exact match %" };
  }

  let matchedCount = 0;
  const totalChecks = Math.max(jobSkills.length, 4);

  jobSkills.forEach((sk) => {
    if (profilePool.includes(sk) || sk.split(" ").some((w) => w.length > 3 && profilePool.includes(w))) {
      matchedCount += 1;
    }
  });

  if (profilePool.includes("biomedical")) matchedCount += 1;
  if (userExpStatus && (job.experience_level || "").toLowerCase() === userExpStatus) matchedCount += 0.8;

  const rawPct = Math.round((matchedCount / (totalChecks + 1)) * 100);
  const clamped = Math.max(25, Math.min(98, rawPct));
  return { percent: clamped, note: `${clamped}% suited to your profile & resume` };
}

function renderJobs(jobs) {
  jobCountEl.textContent = `Showing ${jobs.length} biomedical job${jobs.length === 1 ? "" : "s"}`;
  if (!jobs || jobs.length === 0) {
    jobsListEl.innerHTML = `<p class="muted-sub">No matching biomedical jobs found. Adjust filters or click "Show All BioMed Jobs".</p>`;
    return;
  }

  jobsListEl.innerHTML = jobs
    .map((job) => {
      const skills = splitSkills(job.skills);
      const suit = calculateResumeSuitabilityPercent(job);
      return `
        <article class="job-card">
          <div>
            <div class="job-top-badges">
              <span class="badge">${esc(job.category)}</span>
              <span class="exp-badge">${esc(job.experience_level || "Experienced")}</span>
              <span class="match-pill">Resume Match: ${suit.percent}%</span>
            </div>
            <h3 class="job-title">${esc(job.title)}</h3>
            <p class="job-company">${esc(job.company)} &bull; ${esc(job.location)} (${esc(job.type)})</p>
            <div class="meta-lines">
              <span><strong>Posted Date:</strong> ${esc(job.posted_at)}</span>
              <span><strong>Deadline:</strong> ${esc(job.deadline || "Open")}</span>
              <span><strong>Source Portal:</strong> ${esc(job.source_website || "BioMedJobs Verified")}</span>
              <span><strong>Salary:</strong> ${esc(job.salary || "Salary Not Disclosed")}</span>
            </div>
            <div class="skill-tags">
              ${skills.slice(0, 5).map((s) => `<span class="skill-tag">${esc(s)}</span>`).join("")}
            </div>
          </div>
          <div class="card-actions">
            <button class="btn btn-outline" type="button" onclick="openJobDetail('${esc(job.id)}')">Full Details &amp; Match %</button>
            <button class="btn btn-primary" type="button" onclick="openApplyModal('${esc(job.id)}')">Apply Now</button>
          </div>
        </article>
      `;
    })
    .join("");
}

function filterAndRender() {
  const q = searchInputEl.value.trim().toLowerCase();
  const cat = categoryFilterEl.value;
  const exp = experienceFilterEl.value;
  const mode = typeFilterEl.value;
  const todayStr = new Date().toISOString().slice(0, 10);

  const filtered = jobsData.filter((job) => {
    if (todayOnlyFilter && String(job.posted_at || "").slice(0, 10) !== todayStr) return false;
    if (cat !== "ALL" && job.category !== cat) return false;
    if (exp !== "ALL" && (job.experience_level || "Experienced") !== exp) return false;
    if (mode !== "ALL" && job.type !== mode) return false;
    if (!q) return true;
    const pool = `${job.title} ${job.company} ${job.location} ${job.skills} ${job.source_website} ${job.description}`.toLowerCase();
    return pool.includes(q);
  });

  renderJobs(filtered);
}

async function fetchJobs() {
  try {
    const res = await fetch("/api/jobs");
    const data = await res.json();
    jobsData = Array.isArray(data.jobs) ? data.jobs : [];
    todayNewCountEl.textContent = String(data.today_new_count ?? 0);
    syncStatusTextEl.textContent = `24/7 Sync: ${data.last_sync || "Active"}`;
    filterAndRender();
  } catch (_e) {
    jobsListEl.innerHTML = `<p class="muted-sub">Loading backend...</p>`;
  }
}

async function fetchAppliedJobs() {
  const emailParam = currentUserProfile && currentUserProfile.email ? `?email=${encodeURIComponent(currentUserProfile.email)}` : "";
  try {
    const res = await fetch(`/api/applications${emailParam}`);
    const data = await res.json();
    const list = Array.isArray(data.applications) ? data.applications : [];
    appliedCountBadgeEl.textContent = `${list.length} Applied`;
    navAppliedCountEl.textContent = String(list.length);

    if (!list.length) {
      appliedListEl.innerHTML = `<p class="muted-sub">You have not applied to any biomedical jobs yet.</p>`;
      return;
    }

    appliedListEl.innerHTML = list
      .map((app) => `
        <div class="applied-card">
          <strong>${esc(app.job_title)}</strong>
          <p class="muted-sub">${esc(app.company)} &bull; Portal: ${esc(app.source_website || "BioMedJobs")}</p>
          <p><strong>Applied On:</strong> ${esc(app.applied_at)} &bull; <strong>Applicant:</strong> ${esc(app.applicant_name)}</p>
        </div>
      `)
      .join("");
  } catch (_e) {}
}

function applyProfileToUI(profile) {
  currentUserProfile = profile;
  if (profile && profile.full_name) {
    activeUserLabelEl.textContent = `${profile.full_name} (${profile.experience_status || "Member"})`;
    document.getElementById("profName").value = profile.full_name || "";
    document.getElementById("profEmail").value = profile.email || "";
    document.getElementById("profAge").value = profile.age || "";
    document.getElementById("profPhone").value = profile.phone || "";
    document.getElementById("profLocation").value = profile.location || "";
    document.getElementById("profEducation").value = profile.education || "";
    document.getElementById("profExpStatus").value = profile.experience_status || "Experienced";
    document.getElementById("profExpYears").value = profile.experience_years || "";
    document.getElementById("profWorkExp").value = profile.work_experience || "";
    document.getElementById("profSkills").value = profile.skills || "";
    document.getElementById("currentResumeLabel").textContent = profile.resume_filename
      ? `Uploaded Resume: ${profile.resume_filename} | Matched Skills: ${profile.skills || "General Biomedical"}`
      : "No resume file uploaded yet.";

    document.getElementById("recruiterSummaryCard").innerHTML = `
      <h4>${esc(profile.full_name)} (Age: ${esc(profile.age || "N/A")})</h4>
      <p><strong>Status:</strong> ${esc(profile.experience_status || "Experienced")} (${esc(profile.experience_years || "N/A")})</p>
      <p><strong>Education:</strong> ${esc(profile.education || "N/A")}</p>
      <p><strong>Location &amp; Contact:</strong> ${esc(profile.location || "N/A")} | ${esc(profile.email || "")} | ${esc(profile.phone || "N/A")}</p>
      <p><strong>Work Experience:</strong> ${esc(profile.work_experience || "N/A")}</p>
      <p><strong>Key Skills:</strong> ${esc(profile.skills || "N/A")}</p>
      <p><strong>Resume Document:</strong> ${esc(profile.resume_filename || "Not Uploaded")}</p>
    `;
  }
  filterAndRender();
  fetchAppliedJobs();
}

async function loadInitialProfile() {
  const savedEmail = localStorage.getItem("biomed_user_email") || "";
  const url = savedEmail ? `/api/profile?email=${encodeURIComponent(savedEmail)}` : "/api/profile";
  try {
    const res = await fetch(url);
    const data = await res.json();
    if (data.profile) applyProfileToUI(data.profile);
  } catch (_e) {}
}

// Job Detail Modal (Before Applying)
const jobDetailModal = document.getElementById("jobDetailModal");
window.openJobDetail = function (jobId) {
  const job = jobsData.find((j) => String(j.id) === String(jobId));
  if (!job) return;
  selectedJobForDetail = job;
  const suit = calculateResumeSuitabilityPercent(job);

  document.getElementById("detailMatchBadge").textContent = `Resume Suitability: ${suit.percent}%`;
  document.getElementById("detailTitle").textContent = job.title;
  document.getElementById("detailSub").textContent = `${job.company} • ${job.location} • ${job.type} • ${job.experience_level || "Experienced"}`;

  document.getElementById("detailBody").innerHTML = `
    <p><strong>Posted On:</strong> ${esc(job.posted_at)} &nbsp;|&nbsp; <strong>Application Deadline:</strong> ${esc(job.deadline || "Open")}</p>
    <p><strong>Source Website / Portal:</strong> ${esc(job.source_website || "BioMedJobs Verified")}</p>
    <p><strong>Salary Details:</strong> ${esc(job.salary || "Salary Not Disclosed")}</p>
    <p><strong>Required Skills:</strong> ${esc(job.skills || "Biomedical Engineering")}</p>
    <div>
      <strong>Full Job Details:</strong>
      <p class="muted-sub" style="margin-top:4px;">${esc(job.description)}</p>
    </div>
    <div>
      <strong>Key Responsibilities:</strong>
      <p class="muted-sub" style="margin-top:4px;">${esc(job.responsibilities)}</p>
    </div>
    <p><strong>Resume Match Assessment:</strong> ${esc(suit.note)}</p>
  `;

  const extLink = document.getElementById("detailExternalLink");
  if (job.source_url && job.source_url.startsWith("http")) {
    extLink.href = job.source_url;
    extLink.classList.remove("hidden");
  } else {
    extLink.classList.add("hidden");
  }

  jobDetailModal.classList.remove("hidden");
};

document.getElementById("closeDetailModalBtn").addEventListener("click", () => jobDetailModal.classList.add("hidden"));
document.getElementById("proceedApplyBtn").addEventListener("click", () => {
  jobDetailModal.classList.add("hidden");
  if (selectedJobForDetail) window.openApplyModal(selectedJobForDetail.id);
});

// Apply Modal
const applyJobModal = document.getElementById("applyJobModal");
const applyFeedbackEl = document.getElementById("applyFeedback");
window.openApplyModal = function (jobId) {
  const job = jobsData.find((j) => String(j.id) === String(jobId));
  if (!job) return;
  document.getElementById("applyJobId").value = job.id;
  document.getElementById("applyModalTitle").textContent = `Apply: ${job.title} (${job.company})`;
  document.getElementById("applicantName").value = (currentUserProfile && currentUserProfile.full_name) || "";
  document.getElementById("applicantEmail").value = (currentUserProfile && currentUserProfile.email) || "";
  document.getElementById("applicantDegree").value = (currentUserProfile && currentUserProfile.education) || "";
  applyFeedbackEl.textContent = "";
  applyJobModal.classList.remove("hidden");
};
document.getElementById("closeApplyModalBtn").addEventListener("click", () => applyJobModal.classList.add("hidden"));

document.getElementById("applyJobForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const job = jobsData.find((j) => String(j.id) === String(document.getElementById("applyJobId").value));
  const payload = {
    job_id: job ? job.id : "",
    job_title: job ? job.title : "",
    company: job ? job.company : "",
    source_website: job ? job.source_website : "BioMedJobs Verified",
    applicant_name: document.getElementById("applicantName").value.trim(),
    applicant_email: document.getElementById("applicantEmail").value.trim(),
    qualification: document.getElementById("applicantDegree").value.trim(),
    cover_note: document.getElementById("applicantNote").value.trim()
  };
  const res = await fetch("/api/apply", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  if (res.ok) {
    if (payload.applicant_email) localStorage.setItem("biomed_user_email", payload.applicant_email.toLowerCase());
    applyFeedbackEl.textContent = `Application submitted! Added to "Jobs You Have Applied For".`;
    await fetchAppliedJobs();
    setTimeout(() => {
      e.target.reset();
      applyJobModal.classList.add("hidden");
    }, 1100);
  }
});

// Profile Modal & Tabs
const profileModal = document.getElementById("profileModal");
document.getElementById("openProfileBtn").addEventListener("click", () => profileModal.classList.remove("hidden"));
document.getElementById("closeProfileModalBtn").addEventListener("click", () => profileModal.classList.add("hidden"));

document.getElementById("candidateTabBtn").addEventListener("click", () => {
  document.getElementById("candidateTabBtn").classList.add("active");
  document.getElementById("recruiterTabBtn").classList.remove("active");
  document.getElementById("candidateProfilePanel").classList.remove("hidden");
  document.getElementById("recruiterProfilePanel").classList.add("hidden");
});

document.getElementById("recruiterTabBtn").addEventListener("click", () => {
  document.getElementById("recruiterTabBtn").classList.add("active");
  document.getElementById("candidateTabBtn").classList.remove("active");
  document.getElementById("recruiterProfilePanel").classList.remove("hidden");
  document.getElementById("candidateProfilePanel").classList.add("hidden");
});

document.getElementById("fullProfileForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fb = document.getElementById("profileFeedback");
  fb.textContent = "Saving profile and scanning resume...";
  const res = await fetch("/api/profile", { method: "POST", body: new FormData(e.target) });
  const data = await res.json();
  if (res.ok && data.profile) {
    localStorage.setItem("biomed_user_email", data.profile.email.toLowerCase());
    applyProfileToUI(data.profile);
    fb.textContent = data.message;
  } else {
    fb.textContent = data.error || "Failed to save profile.";
  }
});

document.getElementById("quickResumeForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fb = document.getElementById("quickFeedback");
  fb.textContent = "Saving profile & scanning resume...";
  const res = await fetch("/api/profile", { method: "POST", body: new FormData(e.target) });
  const data = await res.json();
  if (res.ok && data.profile) {
    localStorage.setItem("biomed_user_email", data.profile.email.toLowerCase());
    applyProfileToUI(data.profile);
    fb.textContent = `${data.message} Detected Skills: ${data.profile.skills}`;
  } else {
    fb.textContent = data.error || "Upload failed.";
  }
});

// Post Job Modal
const postJobModal = document.getElementById("postJobModal");
document.getElementById("openPostModalBtn").addEventListener("click", () => postJobModal.classList.remove("hidden"));
document.getElementById("closePostModalBtn").addEventListener("click", () => postJobModal.classList.add("hidden"));

document.getElementById("postJobForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fb = document.getElementById("postJobFeedback");
  const payload = {
    title: document.getElementById("postTitle").value.trim(),
    company: document.getElementById("postCompany").value.trim(),
    location: document.getElementById("postLocation").value.trim(),
    deadline: document.getElementById("postDeadline").value,
    category: document.getElementById("postCategory").value,
    experience_level: document.getElementById("postExpLevel").value,
    type: document.getElementById("postType").value,
    salary: document.getElementById("postSalary").value.trim(),
    source_website: document.getElementById("postSource").value.trim(),
    skills: document.getElementById("postSkills").value.trim(),
    description: document.getElementById("postDescription").value.trim(),
    responsibilities: document.getElementById("postResponsibilities").value.trim()
  };
  const res = await fetch("/api/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const data = await res.json();
  if (res.ok) {
    e.target.reset();
    fb.textContent = "";
    postJobModal.classList.add("hidden");
    await fetchJobs();
  } else {
    fb.textContent = data.error || "Could not publish job.";
  }
});

// Filters & Sync
document.getElementById("searchBtn").addEventListener("click", filterAndRender);
searchInputEl.addEventListener("input", filterAndRender);
categoryFilterEl.addEventListener("change", filterAndRender);
experienceFilterEl.addEventListener("change", filterAndRender);
typeFilterEl.addEventListener("change", filterAndRender);

document.getElementById("todayOnlyBtn").addEventListener("click", (e) => {
  todayOnlyFilter = !todayOnlyFilter;
  e.target.classList.toggle("active", todayOnlyFilter);
  filterAndRender();
});

document.getElementById("resetFiltersBtn").addEventListener("click", () => {
  todayOnlyFilter = false;
  document.getElementById("todayOnlyBtn").classList.remove("active");
  searchInputEl.value = "";
  categoryFilterEl.value = "ALL";
  experienceFilterEl.value = "ALL";
  typeFilterEl.value = "ALL";
  filterAndRender();
});

document.getElementById("syncNowBtn").addEventListener("click", async () => {
  const btn = document.getElementById("syncNowBtn");
  btn.textContent = "Syncing...";
  btn.disabled = true;
  try {
    await fetch("/api/sync-now", { method: "POST" });
    await fetchJobs();
  } finally {
    btn.textContent = "Sync Now";
    btn.disabled = false;
  }
});

(async function init() {
  await loadInitialProfile();
  await fetchJobs();
  await fetchAppliedJobs();
})();
