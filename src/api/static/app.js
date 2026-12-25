const $ = (selector) => document.querySelector(selector);

const state = {
  course: null,
  availableCourses: [],
  cycles: [],
  editingCycleId: null,
  activeCycleId: null,
  authenticatedUser: null,
  viewAs: "administrador",
  teachers: [],
  editingTeacherId: null,
  studentAccounts: [],
  studentCourses: [],
  selectedStudentCourse: null,
  studentPortalView: "courses",
  appView: "daily",
  liveRankingCourseId: null,
  liveRankingTimer: null,
  liveRankingData: null,
  liveRankingPeriod: "apertura",
  courseView: "attendance",
  selectedEvaluationId: null,
  groupPlans: [],
  materials: [],
  gradeCycleId: null,
  gradeCourseId: null,
  gradeMatrix: null,
  caceriaMatrix: null,
  gradeSubsection: "individual",
  activeGroupPlanId: null,
  groupPlanDraft: null,
  groupPlanEditing: false,
  draftGroups: [],
  teacherGroupMode: null,
  teacherCurrentGroup: null,
  groupMaxSize: 4,
  draggedStudentId: null,
  session: null,
  proposal: null,
  sessionAttendanceSnapshot: new Set(),
  students: [],
  managementStudents: [],
  role: "profesor",
  present: new Set(),
  roundEligibleStudentIds: new Set(),
  excludedGroupKeys: new Set(),
  lastSelectedStudentIds: new Set(),
  replacementEnabled: true,
  methods: [],
  metrics: null,
  participationPending: false,
  participationDecisionRunId: null,
  toastTimer: null,
  visualTimer: null,
  ballMachine: null,
  stageFlow: null,
  expoTimer: null,
  audioContext: null,
  exposureTimeSettings: null,
  selectedExpositions: [],
  pendingSelectedCandidate: null,
  // HU-A5 a HU-A7 / HU-C2: árbol universidad → facultad → especialidad.
  institutions: [],
  // HU-C4: curso que se está editando en "Gestión de cursos".
  editingCourseId: null,
};

const selectionAnimationDuration = 5500;
const visualPalette = ["#df795e", "#f3c86a", "#2f6fe0", "#8ec5f5", "#1e3a8a", "#e7a9a0"];
const EXPO_WARNING_RATIO = 0.2;
const HOURGLASS = { neckTop: 88, bottomY: 156, bulb: 64 };

const elements = {
  apiDot: $("#api-dot"),
  apiStatus: $("#api-status"),
  loginScreen: $("#login-screen"),
  appShell: $("#app-shell"),
  loginForm: $("#login-form"),
  loginSubmit: $("#login-submit"),
  loginError: $("#login-error"),
  passwordChangeForm: $("#password-change-form"),
  passwordChangeError: $("#password-change-error"),
  passwordChangeSubmit: $("#password-change-submit"),
  courseTitle: $("#course-title"),
  courseMeta: $("#course-meta"),
  pageEyebrow: $("#page-eyebrow"),
  breadcrumbCourse: $("#breadcrumb-course"),
  todayLabel: $("#today-label"),
  emptyState: $("#empty-state"),
  workspace: $("#workspace"),
  academicSetupPage: $("#academic-setup-page"),
  cyclesSetupPage: $("#cycles-setup-page"),
  teacherManagementPage: $("#teacher-management-page"),
  courseCreationPage: $("#course-creation-page"),
  studentAccountsPage: $("#student-accounts-page"),
  studentPortal: $("#student-portal"),
  studentCoursesViewButton: $("#student-courses-view-button"),
  studentHistoryViewButton: $("#student-history-view-button"),
  studentReviewViewButton: $("#student-review-view-button"),
  dailyViewButton: $("#daily-view-button"),
  gradesViewButton: $("#grades-view-button"),
  cyclesViewButton: $("#cycles-view-button"),
  teachersViewButton: $("#teachers-view-button"),
  studentAccountsViewButton: $("#student-accounts-view-button"),
  coursesViewButton: $("#courses-view-button"),
  enrollmentViewButton: $("#enrollment-view-button"),
  recentCourses: $("#recent-courses"),
  activeCycle: $("#active-cycle"),
  courseCreationCycle: $("#course-creation-cycle"),
  dailyCycle: $("#daily-cycle"),
  dailyCourse: $("#daily-course"),
  enrollmentCourse: $("#enrollment-course"),
  courseIdInput: $("#course-id-input"),
  studentList: $("#student-list"),
  listEmpty: $("#list-empty"),
  toggleAll: $("#toggle-all-button"),
  markSessionPresent: $("#mark-session-present-button"),
  startRound: $("#start-round-button"),
  runButton: $("#run-button"),
  selectionNote: $("#selection-note"),
  methodSelect: $("#method-select"),
  tauField: $("#tau-field"),
  resultPanel: $("#result-panel"),
  selectionStage: $("#selection-stage"),
  stageClose: $("#stage-close"),
  toast: $("#toast"),
  dialog: $("#student-dialog"),
  editDialog: $("#edit-dialog"),
  temporaryPasswordDialog: $("#temporary-password-dialog"),
  sessionFormView: $("#session-form-view"),
  sessionActiveView: $("#session-active-view"),
  sessionTopic: $("#session-topic"),
  rosterFile: $("#roster-file"),
  importButton: $("#import-button"),
  importResult: $("#import-result"),
  attendanceView: $("#attendance-view"),
  managementView: $("#management-view"),
  setupCourseEmpty: $("#setup-course-empty"),
  attendanceTab: $("#attendance-tab"),
  participationsTab: $("#participations-tab"),
  groupsTab: $("#groups-tab"),
  materialsTab: $("#materials-tab"),
  materialsView: $("#materials-view"),
  materialUploadForm: $("#material-upload-form"),
  materialFile: $("#material-file"),
  materialSession: $("#material-session"),
  materialStatus: $("#material-status"),
  courseMaterialList: $("#course-material-list"),
  uploadMaterialButton: $("#upload-material-button"),
  exposureSettingsForm: $("#exposure-settings-form"),
  exposureMinMinutes: $("#exposure-minutes-min"),
  exposureMaxMinutes: $("#exposure-minutes-max"),
  exposureMinScore: $("#exposure-score-min"),
  exposureMaxScore: $("#exposure-score-max"),
  exposureSettingsStatus: $("#exposure-settings-status"),
  saveExposureSettings: $("#save-exposure-settings"),
  gradesView: $("#grades-view"),
  gradeCycle: $("#grade-cycle"),
  gradeCourse: $("#grade-course"),
  gradeAnalysisNote: $("#grade-analysis-note"),
  gradeMatrixScroll: $("#grade-matrix-scroll"),
  gradeMatrixHead: $("#grade-matrix-head"),
  gradeMatrixBody: $("#grade-matrix-body"),
  gradeLegend: $("#grade-legend"),
  gradeDetailDialog: $("#grade-detail-dialog"),
  gradeDetailTitle: $("#grade-detail-title"),
  gradeDetailSubtitle: $("#grade-detail-subtitle"),
  gradeDetailSummary: $("#grade-detail-summary"),
  gradeDetailList: $("#grade-detail-list"),
  adminStudentList: $("#admin-student-list"),
  participationsView: $("#participations-view"),
  participationHistoryBody: $("#participation-history-body"),
  participationHistoryEmpty: $("#participation-history-empty"),
  courseEvaluationForm: $("#course-evaluation-form"),
  courseEvaluationTitle: $("#course-evaluation-title"),
  courseEvaluationList: $("#course-evaluation-list"),
  courseEvaluationEmpty: $("#course-evaluation-empty"),
  courseEvaluationRoster: $("#course-evaluation-roster"),
  groupsView: $("#groups-view"),
  groupPlanSelect: $("#group-plan-select"),
  groupEditor: $("#group-editor"),
  groupEditorNote: $("#group-editor-note"),
  editGroupPlanButton: $("#edit-group-plan-button"),
  cancelGroupEditsButton: $("#cancel-group-edits-button"),
  groupValidationMessage: $("#group-validation-message"),
  groupSetupMethod: $("#group-setup-method"),
  groupMethodSelect: $("#group-method-select"),
  groupGenerationForm: $("#group-generation-form"),
  autoGroupPlanName: $("#auto-group-plan-name"),
  groupMaxSize: $("#group-max-size"),
  groupPlanName: $("#group-plan-name"),
  manualGroupPlanName: $("#manual-group-plan-name"),
  manualGroupSetup: $("#manual-group-setup"),
  manualGroupCount: $("#manual-group-count"),
  manualGroupSizePreview: $("#manual-group-size-preview"),
  prepareManualGroupsButton: $("#prepare-manual-groups-button"),
  teacherGroupSetup: $("#teacher-group-setup"),
  teacherGroupPlanName: $("#teacher-group-plan-name"),
  teacherGroupWorkspace: $("#teacher-group-workspace"),
  generateGroupsButton: $("#generate-groups-button"),
  addGroupButton: $("#add-group-button"),
  groupPlanNameField: $(".group-plan-name-field"),
  saveGroupPlanButton: $("#save-group-plan-button"),
  deleteGroupPlanButton: $("#delete-group-plan-button"),
  activeRole: $("#active-role"),
  sidebarUser: $("#sidebar-user"),
  teacherAssignmentCard: $("#teacher-assignment-card"),
  assignmentTeacher: $("#assignment-teacher"),
  assignmentCourseList: $("#assignment-course-list"),
  saveAssignmentsButton: $("#save-assignments-button"),
  createTeacherForm: $("#create-teacher-form"),
  teacherRegistrationCourseFields: $("#teacher-registration-course-fields"),
  createTeacherCourseList: $("#create-teacher-course-list"),
  createTeacherSubmit: $("#create-teacher-submit"),
  teacherDirectoryList: $("#teacher-directory-list"),
  teacherManagementHome: $("#teacher-management-home"),
  registerTeacherButton: $("#register-teacher-button"),
  cancelTeacherRegistration: $("#cancel-teacher-registration"),
  studentAccountList: $("#student-account-list"),
  studentAccountForm: $("#create-student-account-form"),
  studentCourseIndex: $("#student-course-index"),
  studentCourseDetail: $("#student-course-detail"),
  studentWeeks: $("#student-weeks"),
  studentCoursesView: $("#student-courses-view"),
  studentHistoryView: $("#student-history-view"),
  studentReviewView: $("#student-review-view"),
  studentHuntHistoryList: $("#student-hunt-history-list"),
  studentHuntHistoryEmpty: $("#student-hunt-history-empty"),
  studentReviewForm: $("#student-review-form"),
  studentReviewParticipation: $("#student-review-participation"),
  studentReviewList: $("#student-review-list"),
  studentReviewEmpty: $("#student-review-empty"),
  courseReviewRequestList: $("#course-review-request-list"),
  courseReviewRequestEmpty: $("#course-review-request-empty"),
  institutionsViewButton: $("#institutions-view-button"),
  institutionsPage: $("#institutions-page"),
  studentActivityViewButton: $("#student-activity-view-button"),
  studentActivityView: $("#student-activity-view"),
  liveRankingViewButton: $("#live-ranking-view-button"),
  liveRankingPage: $("#live-ranking-page"),
  liveRankingDescription: $("#live-ranking-description"),
  liveRankingBack: $("#live-ranking-back"),
  liveRankingCourse: $("#live-ranking-course"),
  liveRankingRefresh: $("#live-ranking-refresh"),
  liveRankingTabs: $("#live-ranking-tabs"),
  liveRankingStatus: $("#live-ranking-status"),
  liveRankingPosition: $("#live-ranking-position"),
  liveRankingPositionPhase: $("#live-ranking-position-phase"),
  liveRankingPositionMessage: $("#live-ranking-position-message"),
  liveRankingStudentPeriods: $("#live-ranking-student-periods"),
  liveRankingScroll: $("#live-ranking-scroll"),
  liveRankingChart: $("#live-ranking-chart"),
  liveRankingEmpty: $("#live-ranking-empty"),
  quickTab: $("#quick-tab"),
  quickView: $("#quick-view"),
};

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

async function api(path, options = {}) {
  const isForm = options.body instanceof FormData;
  const response = await fetch(path, {
    ...options,
    // Con FormData el navegador fija el Content-Type (con su boundary).
    headers: { ...(isForm ? {} : { "Content-Type": "application/json" }), ...(options.headers || {}) },
  });
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/")) {
      showLogin("La sesión expiró. Inicia sesión nuevamente.");
    }
    const detail = Array.isArray(body?.detail)
      ? body.detail.map((item) => item.msg).join("; ")
      : body?.detail;
    const failure = new Error(detail || `Error ${response.status}: no se pudo completar la solicitud.`);
    failure.status = response.status; // sin `status`, el servidor no respondió
    throw failure;
  }
  return body;
}

function showLogin(message = "") {
  stopExpoTimer();
  state.authenticatedUser = null;
  state.course = null;
  state.materials = [];
  renderCourseMaterials();
  state.availableCourses = [];
  state.cycles = [];
  state.teachers = [];
  state.students = [];
  state.managementStudents = [];
  state.session = null;
  state.proposal = null;
  state.groupPlans = [];
  state.excludedGroupKeys = new Set();
  state.activeGroupPlanId = null;
  state.groupPlanEditing = false;
  state.draftGroups = [];
  state.teacherGroupMode = null;
  state.teacherCurrentGroup = null;
  state.exposureTimeSettings = null;
  if (typeof resetQuickActivities === "function") resetQuickActivities(false);
  state.appView = "daily";
  elements.appShell.classList.remove("student-mode");
  elements.loginScreen.hidden = false;
  elements.appShell.hidden = true;
  $("#login-title").textContent = "Iniciar sesión";
  elements.loginForm.hidden = false;
  elements.passwordChangeForm.hidden = true;
  elements.passwordChangeError.hidden = true;
  elements.loginError.textContent = message;
  elements.loginError.hidden = !message;
  $("#login-password").value = "";
}

function showPasswordChange() {
  elements.loginScreen.hidden = false;
  elements.appShell.hidden = true;
  $("#login-title").textContent = "Configurar contraseña";
  elements.loginForm.hidden = true;
  elements.passwordChangeForm.hidden = false;
  elements.passwordChangeError.hidden = true;
  $("#new-password").value = "";
  $("#confirm-new-password").value = "";
  $("#new-password").focus();
}

async function loadAuthenticatedData(user) {
  if (user.must_change_password) {
    showPasswordChange();
    return;
  }
  state.authenticatedUser = user;
  state.viewAs = user.role === "administrador" ? "administrador" : "docente";
  if (user.role !== "estudiante") elements.activeRole.value = state.viewAs;
  elements.loginScreen.hidden = true;
  elements.appShell.hidden = false;
  if (user.role === "estudiante") {
    state.appView = "studentPortal";
    // HU-Q5: si el estudiante llegó desde el enlace del QR, abre directamente
    // la vista para unirse a la actividad.
    state.studentPortalView =
      typeof pendingJoinCode === "function" && (pendingJoinCode() || pendingLiveActivity()) ? "activity" : "courses";
    setAppView(state.appView);
    try {
      state.studentCourses = await api("/student/courses");
      renderStudentPortal();
    } catch (error) {
      notify(`No se pudieron cargar tus cursos: ${error.message}`, true);
    }
    return;
  }
  setAppView(state.appView);
  try {
    const [methods, courses, cycles, institutions] = await Promise.all([
      api("/methods"),
      api("/courses"),
      api("/cycles"),
      api("/institutions").catch(() => []),
    ]);
    state.methods = methods.methods;
    state.availableCourses = courses;
    state.cycles = cycles;
    state.institutions = institutions;
    if (typeof renderInstitutionViews === "function") renderInstitutionViews();
    renderMethodOptions();
    renderRecentCourses();
    renderCycles();
    if (user.role === "administrador") {
      [state.teachers, state.studentAccounts] = await Promise.all([
        api("/admin/teachers"),
        api("/admin/students"),
      ]);
      renderTeacherAssignments();
      renderStudentAccounts();
    } else {
      state.teachers = [];
      state.studentAccounts = [];
    }
    setAppView(state.appView);
  } catch (error) {
    notify(`No se pudieron cargar los datos de la cuenta: ${error.message}`, true);
  }
}

function renderTeacherAssignments() {
  if (!elements.assignmentTeacher || !elements.assignmentCourseList) return;
  const courseOptions = state.availableCourses.length
    ? state.availableCourses.map((course) => `
        <label class="assignment-course">
          <input type="checkbox" value="${course.id}" />
          <span>${escapeHtml(course.name)} <small>#${course.id}</small></span>
        </label>
      `).join("")
    : '<p class="form-note">Crea un curso antes de asignarlo a un docente.</p>';
  elements.createTeacherCourseList.innerHTML = courseOptions;
  elements.createTeacherSubmit.disabled = false;
  filterCourseOptions($("#create-teacher-course-search"), elements.createTeacherCourseList);
  elements.teacherDirectoryList.innerHTML = state.teachers.length
    ? state.teachers.map((teacher) => {
        const courses = state.availableCourses
          .filter((course) => teacher.course_ids.includes(course.id))
          .map((course) => course.name);
        return `<details class="teacher-directory-item">
          <summary class="teacher-directory-summary">
            <span><strong>${escapeHtml(teacher.last_names ? `${teacher.last_names}, ${teacher.first_names}` : teacher.full_name)} ${teacher.active === false ? '<em class="teacher-status is-inactive">Deshabilitado</em>' : '<em class="teacher-status">Activo</em>'}</strong><small>${escapeHtml(teacher.username)} · DNI ${escapeHtml(teacher.dni || "Sin registrar")}</small></span>
            <span class="teacher-details-toggle" aria-hidden="true">＋</span>
          </summary>
          <div class="teacher-directory-details">
            <span>Identificación: ${escapeHtml(teacher.dni || "No registrado")}</span>
            <span>Teléfono: ${escapeHtml(teacher.phone_number || "No registrado")}</span>
            <span>Correo: ${escapeHtml(teacher.email || "No registrado")}</span>
            <span>Cursos: ${escapeHtml(courses.join(", ") || "Sin cursos")}</span>
            <div class="teacher-directory-actions">
              <button class="button button-quiet" type="button" data-edit-teacher="${teacher.id}">
                Modificar datos
              </button>
              ${teacher.active === false
                ? `<button class="button button-quiet" type="button" data-toggle-teacher="${teacher.id}" data-next-active="true">Habilitar</button>`
                : `<button class="button button-quiet" type="button" data-toggle-teacher="${teacher.id}" data-next-active="false">Deshabilitar</button>
                   <button class="button button-quiet" type="button" data-reset-teacher="${teacher.id}">Restablecer contraseña</button>`}
            </div>
          </div>
        </details>`;
      }).join("")
    : '<p class="form-note">Todavía no hay docentes registrados.</p>';
  const selectedTeacherId = Number(elements.assignmentTeacher.value) || null;
  const activeTeachers = state.teachers.filter((teacher) => teacher.active !== false);
  elements.assignmentTeacher.innerHTML = `<option value="">Selecciona un docente</option>${activeTeachers
    .map((teacher) => `<option value="${teacher.id}">${escapeHtml(teacher.full_name)} · ${escapeHtml(teacher.username)}</option>`)
    .join("")}`;
  if (selectedTeacherId && activeTeachers.some((teacher) => teacher.id === selectedTeacherId)) {
    elements.assignmentTeacher.value = String(selectedTeacherId);
  }
  const teacher = state.teachers.find(
    (item) => item.id === Number(elements.assignmentTeacher.value),
  );
  elements.assignmentCourseList.innerHTML = teacher
    ? state.availableCourses.map((course) => `
        <label class="assignment-course">
          <input type="checkbox" value="${course.id}" ${
            teacher.course_ids.includes(course.id) ? "checked" : ""
          } />
          <span>${escapeHtml(course.name)} <small>#${course.id}</small></span>
        </label>
      `).join("")
    : `<p class="form-note">${
        activeTeachers.length
          ? "Selecciona un docente para configurar sus cursos."
          : "No hay cuentas docentes activas. Registra o habilita un docente."
      }</p>`;
  filterCourseOptions($("#assignment-course-search"), elements.assignmentCourseList);
  elements.saveAssignmentsButton.disabled = !teacher || teacher.active === false;
}

function renderStudentAccounts() {
  if (!elements.studentAccountList) return;
  $("#student-account-count").textContent = state.studentAccounts.length;
  elements.studentAccountList.innerHTML = state.studentAccounts.map((student) => {
    const courses = state.availableCourses
      .filter((course) => student.course_ids.includes(course.id))
      .map((course) => course.name);
    return `<article class="student-account-row">
      <div>
        <strong>${escapeHtml(student.full_name)}</strong>
        <span>${escapeHtml(student.email || "Sin correo")}</span>
        <span>Usuario: ${escapeHtml(student.username)}</span>
        <span>Cursos: ${escapeHtml(courses.join(", ") || "Sin matrículas")}</span>
      </div>
      <button class="button button-quiet" type="button" data-reset-student-account="${student.id}">
        Restablecer contraseña
      </button>
    </article>`;
  }).join("");
  $("#student-account-empty").hidden = state.studentAccounts.length > 0;
}

function renderStudentPortal() {
  const groups = new Map();
  state.studentCourses.forEach((course) => {
    const key = course.cycle_id ?? "uncycled";
    if (!groups.has(key)) groups.set(key, { name: course.cycle_name || "Sin ciclo académico", courses: [] });
    groups.get(key).courses.push(course);
  });
  elements.studentCourseIndex.innerHTML = [...groups.entries()].map(([cycleId, group]) => `
    <section class="student-cycle-group">
      <div class="student-cycle-heading">
        <h2>${escapeHtml(group.name)}</h2>
        <span>${group.courses.length} curso${group.courses.length === 1 ? "" : "s"}</span>
      </div>
      <div class="student-course-cards">
        ${group.courses.map((course) => `
          <button class="student-course-card" type="button" data-open-student-course="${course.course_id}">
            <span class="student-course-icon" aria-hidden="true">▦</span>
            <span><strong>${escapeHtml(course.course_name)}</strong><small>Ver sesiones del curso</small></span>
            <span aria-hidden="true">→</span>
          </button>
        `).join("")}
      </div>
    </section>
  `).join("");
  $("#student-courses-empty").hidden = state.studentCourses.length > 0;
  elements.studentCourseIndex.hidden = state.studentCourses.length === 0;
  elements.studentCourseDetail.hidden = true;
}

function setStudentPortalView(view) {
  const views = {
    courses: elements.studentCoursesView,
    history: elements.studentHistoryView,
    activity: elements.studentActivityView,
  };
  if (!views[view]) return;
  state.studentPortalView = view;
  elements.studentReviewView.hidden = true;
  elements.studentReviewViewButton.hidden = true;
  Object.entries(views).forEach(([name, section]) => {
    section.hidden = name !== view;
  });
  [
    [elements.studentCoursesViewButton, "courses"],
    [elements.studentHistoryViewButton, "history"],
    [elements.studentActivityViewButton, "activity"],
  ].forEach(([button, name]) => {
    const active = name === view;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  if (view === "history") loadStudentHuntHistory();
  if (view === "activity" && typeof openStudentActivityView === "function") openStudentActivityView();
}

async function openStudentCourse(event) {
  const button = event.target.closest("[data-open-student-course]");
  if (!button) return;
  const course = state.studentCourses.find(
    (item) => item.course_id === Number(button.dataset.openStudentCourse),
  );
  if (!course) return;
  state.selectedStudentCourse = course;
  button.disabled = true;
  try {
    const response = await api(`/student/courses/${course.course_id}/weeks`);
    $("#student-detail-title").textContent = course.course_name;
    $("#student-detail-cycle").textContent = course.cycle_name || "Sin ciclo académico";
    renderStudentWeeks(response);
    elements.studentCourseIndex.hidden = true;
    elements.studentCourseDetail.hidden = false;
  } catch (error) {
    notify(error.message, true);
  } finally {
    button.disabled = false;
  }
}

function renderStudentWeeks(data) {
  elements.studentWeeks.innerHTML = data.weeks.map((week) => `
    <section class="student-week-card">
      <h3>Semana ${week.week_number}</h3>
      ${week.sessions.length
        ? `<ul>${week.sessions.map((session) => `
            <li>
              <strong>${escapeHtml(session.topic || session.label || "Sesión de clase")}</strong>
              <span>${session.session_date
                ? new Date(`${session.session_date}T00:00:00`).toLocaleDateString("es", { dateStyle: "long" })
                : "Sin fecha registrada"}</span>
            </li>`).join("")}</ul>`
        : '<p class="form-note">No hay sesiones registradas.</p>'}
    </section>
  `).join("");
  const unassigned = data.unassigned_sessions || [];
  const container = $("#student-unassigned-sessions");
  container.hidden = unassigned.length === 0;
  container.innerHTML = unassigned.length ? `
    <h3>${data.cycle_starts_on ? "Sesiones fuera de las 16 semanas" : "Sesiones del curso"}</h3>
    <p class="form-note">${data.cycle_starts_on
      ? "Estas sesiones no tienen fecha o están fuera del periodo del ciclo."
      : "Este curso no tiene un ciclo con fecha de inicio configurada, por eso no se agrupan por semana."}</p>
    <ul>${unassigned.map((session) => `
      <li>${escapeHtml(session.topic || session.label || "Sesión de clase")} · ${
        session.session_date
          ? new Date(`${session.session_date}T00:00:00`).toLocaleDateString("es")
          : "sin fecha"
      }</li>`).join("")}</ul>` : "";
}

function renderLiveRanking(data) {
  const isStudent = data.view === "student";
  elements.liveRankingTabs.hidden = isStudent;
  elements.liveRankingPosition.hidden = !isStudent;
  elements.liveRankingScroll.hidden = true;
  elements.liveRankingEmpty.hidden = true;
  elements.liveRankingChart.innerHTML = "";

  if (isStudent) {
    const phaseLabels = {
      apertura: "TUS RANKINGS · APERTURA EN CURSO",
      exam: "TUS RANKINGS · SEMANA DE EXAMEN PARCIAL",
      clausura: "TUS RANKINGS · CLAUSURA EN CURSO",
      not_started: "TUS RANKINGS · CICLO POR INICIAR",
      cycle_not_configured: "TUS RANKINGS",
      cycle_finished: "TUS RANKINGS · CICLO FINALIZADO",
    };
    const periodLabels = {
      apertura: "Ranking del Apertura",
      clausura: "Ranking de Clausura",
      total: "Ranking Acumulado",
    };
    elements.liveRankingDescription.textContent =
      "Consulta tus puntos y tu puesto en cada periodo.";
    elements.liveRankingPositionPhase.textContent = phaseLabels[data.phase] || "TU RANKING";
    elements.liveRankingPositionMessage.textContent = data.message
      || "Estos resultados son privados y solo muestran tus propios puntos y puestos.";
    elements.liveRankingStudentPeriods.innerHTML = (data.student_periods || []).map((period) => `
      <article class="live-ranking-student-period${period.available ? "" : " is-pending"}">
        <h3>${periodLabels[period.code] || "Ranking"}</h3>
        <p>${period.code === "apertura"
          ? "Semanas 1–7"
          : period.code === "clausura"
            ? `Semana 9–${data.cycle_week_count}`
            : "Todos los quizzes finalizados"}</p>
        ${period.available
          ? `<div class="live-ranking-student-result">
              <span><small>Puesto</small><strong>${period.rank ? `${period.rank}.º` : "—"}</strong></span>
              <span><small>Puntaje</small><strong>${Number(period.points || 0).toLocaleString("es")} <em>pts</em></strong></span>
            </div>
            <small class="live-ranking-student-quiz-count">${period.quiz_count} cacería${period.quiz_count === 1 ? "" : "s"} finalizada${period.quiz_count === 1 ? "" : "s"}</small>`
          : `<p class="live-ranking-student-pending">${escapeHtml(period.message || "Este periodo todavía no está disponible.")}</p>`}
      </article>`).join("");
    elements.liveRankingStatus.textContent = "";
    return;
  }

  elements.liveRankingDescription.textContent =
    "Consulta las clasificaciones por periodo y el total acumulado del curso.";
  elements.liveRankingPosition.hidden = true;
  const period = (data.periods || []).find(
    (item) => item.code === state.liveRankingPeriod,
  );
  if (!period) {
    elements.liveRankingStatus.textContent = "No hay datos de ranking disponibles.";
    return;
  }
  const periodLabels = {
    apertura: "Ranking del Apertura · Semanas 1–7",
    clausura: `Ranking de Clausura · Semanas 9–${data.cycle_week_count}`,
    total: "Ranking Acumulado total",
  };
  elements.liveRankingTabs.querySelectorAll("[data-ranking-period]").forEach((button) => {
    const active = button.dataset.rankingPeriod === state.liveRankingPeriod;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-selected", String(active));
  });
  const rows = period.students || [];
  elements.liveRankingEmpty.hidden = period.available && rows.length > 0;
  elements.liveRankingEmpty.textContent = !period.available
    ? "Configura las fechas del ciclo para calcular este periodo."
    : rows.length
      ? ""
      : "No hay estudiantes activos matriculados en este curso.";
  if (!period.available || !rows.length) {
    elements.liveRankingStatus.textContent = period.available
      ? `${periodLabels[period.code]} · ${period.quiz_count} quizzes finalizados.`
      : (data.message || "Este periodo todavía no está disponible.");
    return;
  }
  elements.liveRankingScroll.hidden = false;
  elements.liveRankingStatus.textContent =
    `${data.course_name} · ${periodLabels[period.code]} · ${period.quiz_count} quizzes finalizados · ${period.student_count} estudiantes activos.`;
  elements.liveRankingScroll.hidden = rows.length === 0;
  const maximum = Math.max(0, ...rows.map((row) => row.points));
  elements.liveRankingChart.innerHTML = rows.map((row) => {
    const width = maximum ? (row.points / maximum) * 100 : 0;
    const topClass = row.rank <= 3 ? ` is-top-${row.rank}` : "";
    return `
      <article class="live-rank-row${topClass}">
        <span class="live-rank-place">${row.rank}.º</span>
        <strong class="live-rank-name" title="${escapeHtml(row.student_name)}">${escapeHtml(row.student_name)}</strong>
        <div class="live-rank-track" role="img" aria-label="${escapeHtml(row.student_name)}: ${row.points} puntos">
          <span class="live-rank-bar" style="--rank-width:${width}%"></span>
        </div>
        <strong class="live-rank-points">${row.points.toLocaleString("es")} <small>pts</small></strong>
      </article>`;
  }).join("");
}

function renderLiveRankingCourseOptions() {
  const student = state.authenticatedUser?.role === "estudiante";
  const courses = student
    ? state.studentCourses.map((course) => ({
        id: course.course_id,
        name: course.course_name,
      }))
    : state.availableCourses.map((course) => ({ id: course.id, name: course.name }));
  const options = courses.map((course) =>
    `<option value="${course.id}">${escapeHtml(course.name)}</option>`
  ).join("");
  elements.liveRankingCourse.innerHTML = options || '<option value="">No hay cursos disponibles</option>';
  elements.liveRankingCourse.disabled = courses.length === 0;
  const preferredCourseId = student
    ? state.liveRankingCourseId || courses[0]?.id
    : state.course?.id || state.liveRankingCourseId || courses[0]?.id;
  state.liveRankingCourseId = courses.some((course) => course.id === Number(preferredCourseId))
    ? Number(preferredCourseId)
    : courses[0]?.id || null;
  elements.liveRankingCourse.value = state.liveRankingCourseId
    ? String(state.liveRankingCourseId)
    : "";
}

async function loadLiveRanking() {
  const courseId = Number(elements.liveRankingCourse.value);
  if (!courseId) {
    elements.liveRankingStatus.textContent = "Selecciona un curso para consultar su ranking.";
    elements.liveRankingScroll.hidden = true;
    elements.liveRankingEmpty.hidden = true;
    elements.liveRankingPosition.hidden = true;
    return;
  }
  state.liveRankingCourseId = courseId;
  elements.liveRankingStatus.textContent = "Actualizando puntuaciones…";
  try {
    const data = await api(`/courses/${courseId}/live-ranking`);
    if (Number(elements.liveRankingCourse.value) !== courseId) return;
    state.liveRankingData = data;
    renderLiveRanking(data);
  } catch (error) {
    elements.liveRankingChart.innerHTML = "";
    elements.liveRankingScroll.hidden = true;
    elements.liveRankingPosition.hidden = true;
    elements.liveRankingEmpty.hidden = true;
    elements.liveRankingStatus.textContent = "No se pudo actualizar el ranking.";
    notify(error.message, true);
  }
}

function openLiveRanking() {
  renderLiveRankingCourseOptions();
  loadLiveRanking();
  if (state.liveRankingTimer) clearInterval(state.liveRankingTimer);
  state.liveRankingTimer = setInterval(() => {
    if (state.appView === "ranking") loadLiveRanking();
  }, 10000);
}

/*
Historial anterior de participaciones/evaluaciones: se conserva comentado para
retomarlo cuando se implemente esa vista.
async function loadStudentHistory() {
  elements.studentHistoryEmpty.hidden = false;
  elements.studentHistoryEmpty.textContent = "Cargando tu historial…";
  try {
    const [records, evaluations] = await Promise.all([
      api("/student/history"),
      api("/student/evaluations"),
    ]);
    elements.studentHistoryList.innerHTML = records.map((record) => `
      <article class="student-history-item">
        <div class="student-history-item-heading">
          <div><strong>${escapeHtml(record.course_name)}</strong>
            <span>${escapeHtml(record.topic || "Participación")}</span></div>
          <time>${escapeHtml(record.session_date
            ? formatDay(record.session_date)
            : formatDate(record.created_at))}</time>
        </div>
        <dl>
          <div><dt>Nota</dt><dd>${record.grade_visible && record.score !== undefined
            ? formatGradeValue(record.score)
            : "Pendiente de publicación"}</dd></div>
          <div><dt>Dificultad</dt><dd>${record.difficulty} de 5</dd></div>
          <div><dt>Presencia</dt><dd>${record.present ? "Presente" : "Ausente"}</dd></div>
          <div><dt>Pregunta</dt><dd>${escapeHtml(record.question || "—")}</dd></div>
          <div class="student-history-comment"><dt>Comentario</dt><dd>${escapeHtml(record.comment || "—")}</dd></div>
        </dl>
      </article>`).join("");
    elements.studentHistoryEmpty.hidden = records.length > 0;
    elements.studentHistoryEmpty.textContent = "Todavía no tienes participaciones registradas.";
    elements.studentEvaluationList.innerHTML = evaluations.map((record) => `
      <article class="student-history-item">
        <div class="student-history-item-heading">
          <div><strong>${escapeHtml(record.course_name)}</strong>
            <span>${escapeHtml(record.title)}</span></div>
          <time>${escapeHtml(formatDate(record.created_at))}</time>
        </div>
        <dl>
          ${record.score !== null && record.score !== undefined
            ? `<div><dt>Nota</dt><dd>${formatGradeValue(record.score)}</dd></div>` : ""}
          <div class="student-history-comment"><dt>Retroalimentación</dt>
            <dd>${escapeHtml(record.feedback || "Sin comentarios")}</dd></div>
        </dl>
      </article>`).join("");
    elements.studentEvaluationEmpty.hidden = evaluations.length > 0;
    elements.studentEvaluationEmpty.textContent = "Todavía no tienes evaluaciones publicadas.";
  } catch (error) {
    elements.studentHistoryList.innerHTML = "";
    elements.studentHistoryEmpty.textContent = error.message;
    elements.studentHistoryEmpty.hidden = false;
    elements.studentEvaluationList.innerHTML = "";
    elements.studentEvaluationEmpty.hidden = true;
  }
}
*/

async function loadStudentHuntHistory() {
  elements.studentHuntHistoryEmpty.hidden = false;
  elements.studentHuntHistoryEmpty.textContent = "Cargando el historial de cacerías…";
  try {
    const records = await api("/student/live-activity-history");
    elements.studentHuntHistoryList.innerHTML = records.map((record) => {
      const eventDate = record.activity_date
        ? new Date(`${record.activity_date}T12:00:00`)
        : record.closed_at ? new Date(record.closed_at) : null;
      const dateLabel = eventDate ? escapeHtml(formatDateOnly(eventDate)) : "—";
      const timeLabel = record.source === "wayground"
        ? "Wayground"
        : record.closed_at ? escapeHtml(formatTime(record.closed_at)) : "—";
      const participation = !record.participated
        ? "No participaste en esta cacería; se registra 0 puntos."
        : record.source === "wayground"
          ? `Resultados de Wayground${record.accuracy ? ` · precisión ${escapeHtml(record.accuracy)}` : ""}`
          : `${record.correct_answers} de ${record.question_count} respuestas correctas`;
      return `
        <article class="student-hunt-history-card">
          <div class="student-hunt-history-heading">
            <div>
              <p class="eyebrow">${escapeHtml(record.course_name)}</p>
              <h3>${escapeHtml(record.activity_title)}</h3>
            </div>
            <div class="student-hunt-history-datetime">
              <div><span>Fecha</span><time datetime="${record.activity_date || record.closed_at || ""}">${dateLabel}</time></div>
              <div><span>${record.source === "wayground" ? "Origen" : "Hora"}</span><time>${timeLabel}</time></div>
            </div>
          </div>
          <div class="student-hunt-history-results">
            <div><span>Puntaje</span><strong>${record.points.toLocaleString("es")} <small>pts</small></strong></div>
            <div><span>Tu puesto</span><strong>${record.rank}.º <small>de ${record.active_student_count}</small></strong></div>
          </div>
          <p class="student-hunt-history-participation">${participation}</p>
        </article>`;
    }).join("");
    elements.studentHuntHistoryEmpty.hidden = records.length > 0;
    elements.studentHuntHistoryEmpty.textContent =
      "Todavía no se han realizado cacerías en tus cursos.";
  } catch (error) {
    elements.studentHuntHistoryList.innerHTML = "";
    elements.studentHuntHistoryEmpty.textContent = error.message;
    elements.studentHuntHistoryEmpty.hidden = false;
  }
}

function reviewStatusLabel(status) {
  return ({
    pending: "Pendiente",
    in_review: "En revisión",
    resolved: "Atendida",
  })[status] || status;
}

function renderStudentReviewRequests(records) {
  elements.studentReviewList.innerHTML = records.map((record) => `
    <article class="student-review-request">
      <div><strong>${escapeHtml(record.course_name)} · ${escapeHtml(record.student_name)}</strong>
        <span>${escapeHtml(record.target_name)} · ${escapeHtml(record.reason)}</span>
        ${record.resolution_comment
          ? `<span class="review-resolution"><strong>Resolución:</strong> ${escapeHtml(record.resolution_comment)}</span>` : ""}
        ${record.status === "resolved" && record.target_score !== null
          ? `<small>Nota final: ${formatGradeValue(record.target_score)}</small>` : ""}</div>
      <div class="student-review-request-meta">
        <time>${escapeHtml(formatDate(record.created_at))}</time>
        <strong class="review-status review-status-${record.status}">${reviewStatusLabel(record.status)}</strong>
      </div>
    </article>`).join("");
  elements.studentReviewEmpty.hidden = records.length > 0;
  elements.studentReviewEmpty.textContent = "Todavía no tienes solicitudes de revisión.";
}

async function loadStudentReviewData() {
  const status = $("#student-review-status");
  status.textContent = "Cargando notas publicadas y solicitudes…";
  elements.studentReviewParticipation.innerHTML = '<option value="">Cargando…</option>';
  try {
    const [history, evaluations, requests] = await Promise.all([
      api("/student/history"),
      api("/student/evaluations"),
      api("/student/review-requests"),
    ]);
    const eligible = [
      ...history.filter((record) => record.grade_visible && record.score !== undefined)
        .map((record) => ({
          value: `p:${record.id}`,
          label: `${record.course_name} · ${record.topic || "Participación"} · ${record.session_date ? formatDay(record.session_date) : formatDate(record.created_at)} · ${formatGradeValue(record.score)}`,
        })),
      ...evaluations.map((record) => ({
        value: `e:${record.result_id}`,
        label: `${record.course_name} · ${record.title} · ${formatDate(record.created_at)}${record.score !== null ? ` · ${formatGradeValue(record.score)}` : ""}`,
      })),
    ];
    elements.studentReviewParticipation.innerHTML = eligible.length
      ? `<option value="">Selecciona una nota publicada</option>${eligible.map((record) => `
        <option value="${record.value}">${escapeHtml(record.label)}</option>
      `).join("")}`
      : '<option value="">No tienes notas publicadas disponibles</option>';
    elements.studentReviewParticipation.disabled = eligible.length === 0;
    renderStudentReviewRequests(requests);
    status.textContent = "";
  } catch (error) {
    elements.studentReviewParticipation.innerHTML = '<option value="">No se pudieron cargar las notas</option>';
    elements.studentReviewParticipation.disabled = true;
    status.textContent = error.message;
  }
}

async function loadCourseReviewRequests() {
  if (!state.course) return;
  elements.courseReviewRequestEmpty.hidden = false;
  elements.courseReviewRequestEmpty.textContent = "Cargando solicitudes…";
  try {
    const requests = await api(`/courses/${state.course.id}/review-requests`);
    elements.courseReviewRequestList.innerHTML = requests.map((record) => `
      <form class="student-review-request teacher-review-request ${record.status === "resolved" ? "is-resolved" : ""}"
        data-review-request-update="${record.id}" data-request-status="${record.status}">
        <div><strong>${escapeHtml(record.student_name)} · ${escapeHtml(record.student_username)}</strong>
          <span>${escapeHtml(record.target_name)} · Nota actual: ${record.target_score === null ? "sin calificación" : formatGradeValue(record.target_score)}</span>
          <span>Solicitud: ${escapeHtml(record.reason)}</span>
          <strong class="review-status review-status-${record.status}">${reviewStatusLabel(record.status)}</strong>
          ${record.status === "resolved"
            ? `<div class="review-resolution"><strong>Resolución enviada</strong><span>${escapeHtml(record.resolution_comment || "")}</span></div>
              <button class="button button-quiet" type="button" data-edit-resolution>Editar resolución</button>`
            : record.resolution_comment
              ? `<small>Respuesta guardada: ${escapeHtml(record.resolution_comment)}</small>` : ""}
        </div>
        <div class="teacher-review-controls" ${record.status === "resolved" ? "hidden" : ""}>
          ${record.status === "resolved"
            ? '<input type="hidden" name="status" value="resolved" />'
            : `<label class="review-request-status-label">Estado
              <select class="field" name="status">
                <option value="pending" ${record.status === "pending" ? "selected" : ""}>Pendiente</option>
                <option value="in_review" ${record.status === "in_review" ? "selected" : ""}>En revisión</option>
                <option value="resolved">Atendida</option>
              </select>
            </label>`}
          <label class="review-request-status-label">Ajustar nota <span class="optional">OPCIONAL, 0 A 5</span>
            <input class="field" name="revised_score" type="number" min="0" max="5" step="0.01" placeholder="${record.target_score === null ? "Sin cambio" : escapeHtml(String(record.target_score))}" />
          </label>
          <label class="review-request-status-label">Respuesta al estudiante
            <textarea class="field" name="resolution_comment" rows="3" maxlength="4000" placeholder="Explica la resolución">${escapeHtml(record.resolution_comment || "")}</textarea>
          </label>
          <button class="button button-add" type="submit">${record.status === "resolved" ? "Guardar cambios" : "Guardar respuesta"}</button>
        </div>
      </form>`).join("");
    elements.courseReviewRequestEmpty.hidden = requests.length > 0;
    elements.courseReviewRequestEmpty.textContent = "Este curso no tiene solicitudes de revisión.";
  } catch (error) {
    elements.courseReviewRequestList.innerHTML = "";
    elements.courseReviewRequestEmpty.textContent = error.message;
    elements.courseReviewRequestEmpty.hidden = false;
  }
}

async function loadCourseEvaluations() {
  if (!state.course) return;
  elements.courseEvaluationEmpty.hidden = false;
  elements.courseEvaluationEmpty.textContent = "Cargando evaluaciones…";
  try {
    const records = await api(`/courses/${state.course.id}/evaluations`);
    elements.courseEvaluationList.innerHTML = records.map((record) => `
      <button class="course-evaluation-item ${Number(state.selectedEvaluationId) === record.id ? "active" : ""}"
        type="button" data-open-evaluation="${record.id}">
        <strong>${escapeHtml(record.title)}</strong><time>${escapeHtml(formatDate(record.created_at))}</time>
      </button>`).join("");
    elements.courseEvaluationEmpty.hidden = records.length > 0;
    elements.courseEvaluationEmpty.textContent = "Todavía no hay evaluaciones para este curso.";
    if (state.selectedEvaluationId && records.some((item) => item.id === Number(state.selectedEvaluationId))) {
      await loadEvaluationRoster(state.selectedEvaluationId);
    } else {
      state.selectedEvaluationId = null;
      elements.courseEvaluationRoster.hidden = true;
      elements.courseEvaluationRoster.innerHTML = "";
    }
  } catch (error) {
    elements.courseEvaluationList.innerHTML = "";
    elements.courseEvaluationEmpty.textContent = error.message;
    elements.courseEvaluationEmpty.hidden = false;
  }
}

async function loadEvaluationRoster(evaluationId) {
  if (!state.course) return;
  try {
    const records = await api(
      `/courses/${state.course.id}/evaluations/${evaluationId}/students`,
    );
    elements.courseEvaluationRoster.innerHTML = `
      <h4>Resultados por alumno</h4>
      ${records.length ? records.map((record) => `
        <form class="evaluation-student-result" data-evaluation-result="${record.student_id}">
          <div class="evaluation-student-heading">
            <strong>${escapeHtml(record.display_name)}</strong>
            <span>${escapeHtml(record.external_ref)}</span>
          </div>
          <label>Nota <span class="optional">OPCIONAL, 0 A 5</span>
            <input class="field" name="score" type="number" min="0" max="5" step="0.01"
              value="${record.score ?? ""}" />
          </label>
          <label>Feedback <span class="optional">OPCIONAL</span>
            <textarea class="field" name="feedback" rows="2" maxlength="4000">${escapeHtml(record.feedback || "")}</textarea>
          </label>
          <label class="evaluation-publish-control">
            <input name="grade_visible" type="checkbox" ${record.grade_visible ? "checked" : ""} />
            Publicar al estudiante
          </label>
          <button class="button button-quiet" type="submit">Guardar</button>
        </form>`).join("") : '<p class="history-none">No hay alumnos activos matriculados en este curso.</p>'}`;
    elements.courseEvaluationRoster.hidden = false;
  } catch (error) {
    elements.courseEvaluationRoster.innerHTML = `<p class="history-none">${escapeHtml(error.message)}</p>`;
    elements.courseEvaluationRoster.hidden = false;
  }
}

function filterCourseOptions(searchInput, optionsContainer) {
  const search = searchInput.value.trim().toLocaleLowerCase();
  optionsContainer.querySelectorAll(".assignment-course").forEach((option) => {
    option.hidden = !option.textContent.toLocaleLowerCase().includes(search);
  });
}

function showTemporaryPassword(password, description, username = "") {
  $("#temporary-password-value").value = password;
  $("#temporary-password-description").textContent = description;
  $("#temporary-account-username").hidden = !username;
  $("#temporary-account-username").textContent = username ? `Usuario: ${username}` : "";
  elements.temporaryPasswordDialog.showModal();
}

function clearTemporaryPassword() {
  $("#temporary-password-value").value = "";
  $("#temporary-password-description").textContent = "";
  $("#temporary-account-username").textContent = "";
  $("#temporary-account-username").hidden = true;
}

function showTeacherManagementHome() {
  elements.createTeacherForm.hidden = true;
  elements.teacherManagementHome.hidden = false;
  elements.registerTeacherButton.hidden = false;
}

async function initializeAuthentication() {
  try {
    const user = await api("/auth/me");
    if (user.must_change_password) showPasswordChange();
    else await loadAuthenticatedData(user);
  } catch (error) {
    if (error.message !== "Inicia sesión para continuar.") {
      elements.loginError.textContent = "No se pudo verificar la sesión. Comprueba que la API esté disponible.";
      elements.loginError.hidden = false;
    }
    elements.loginScreen.hidden = false;
    elements.appShell.hidden = true;
  }
}

function notify(message, isError = false) {
  clearTimeout(state.toastTimer);
  elements.toast.textContent = message;
  elements.toast.classList.toggle("error", isError);
  elements.toast.classList.add("visible");
  state.toastTimer = setTimeout(() => elements.toast.classList.remove("visible"), 3600);
}

function setBusy(button, busy, busyText = "Procesando...") {
  if (busy) {
    button.dataset.label = button.innerHTML;
    button.dataset.wasDisabled = String(button.disabled);
    button.innerHTML = `<span>${busyText}</span>`;
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
  } else {
    button.innerHTML = button.dataset.label || button.innerHTML;
    button.disabled = button.dataset.wasDisabled === "true";
    delete button.dataset.label;
    delete button.dataset.wasDisabled;
    button.removeAttribute("aria-busy");
    updateSelectionControls();
  }
}

function readRecentCourses() {
  try {
    return JSON.parse(localStorage.getItem("aula-recent-courses") || "[]");
  } catch {
    return [];
  }
}

function saveRecentCourse(course) {
  const courses = readRecentCourses().filter((item) => item.id !== course.id);
  courses.unshift({ id: course.id, name: course.name });
  localStorage.setItem("aula-recent-courses", JSON.stringify(courses.slice(0, 8)));
  state.availableCourses = [
    course,
    ...state.availableCourses.filter((item) => item.id !== course.id),
  ];
  renderRecentCourses();
  renderTeacherAssignments();
}

function renderRecentCourses() {
  const currentValue = state.course ? String(state.course.id) : "";
  const coursesById = new Map(state.availableCourses.map((course) => [course.id, course]));
  const recentIds = readRecentCourses()
    .filter((course) => coursesById.has(course.id))
    .map((course) => course.id);
  const orderedCourses = [
    ...recentIds.map((id) => coursesById.get(id)),
    ...[...coursesById.values()].filter((course) => !recentIds.includes(course.id)),
  ];
  const options = orderedCourses.map((course) =>
    `<option value="${course.id}">${escapeHtml(course.name)} · #${course.id}</option>`,
  ).join("");
  elements.recentCourses.innerHTML = `<option value="">Selecciona un curso</option>${options}`;
  elements.recentCourses.value = currentValue;
  renderWorkCourseSelectors();
}

function formatCycleDate(value) {
  if (!value) return "";
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("es");
}

function renderCycleRow(cycle) {
  const enabled = cycle.enabled !== false;
  const courseCount = cycle.course_count || 0;
  const period = cycle.starts_on
    ? `Del ${formatCycleDate(cycle.starts_on)}${cycle.ends_on ? ` al ${formatCycleDate(cycle.ends_on)}` : " · sin fecha de fin"}`
    : "Sin fecha de inicio";
  const summary = `${period} · ${courseCount} curso${courseCount === 1 ? "" : "s"}`;
  // HU-C2: contexto institucional del ciclo.
  const context = cycle.specialty_id
    ? `${cycle.university_name} · ${cycle.faculty_name} · ${cycle.specialty_name}`
    : "Sin universidad, facultad ni especialidad";
  if (state.editingCycleId === cycle.id) {
    return `
      <article class="cycle-row ${enabled ? "" : "is-disabled"}">
        <span class="cycle-mark" aria-hidden="true">◷</span>
        <form class="cycle-edit-form" data-cycle-edit-form="${cycle.id}">
          <div class="institution-picker institution-picker-inline" data-institution-picker data-selected-specialty="${cycle.specialty_id || ""}">
            <label class="cycle-field"><span>Universidad</span>
              <select class="field" name="university" data-level="university"></select></label>
            <label class="cycle-field"><span>Facultad</span>
              <select class="field" name="faculty" data-level="faculty"></select></label>
            <label class="cycle-field"><span>Especialidad</span>
              <select class="field" name="specialty" data-level="specialty"></select></label>
          </div>
          <label class="cycle-field"><span>Nombre</span>
            <input class="field" name="name" type="text" maxlength="255" value="${escapeHtml(cycle.name)}" required /></label>
          <label class="cycle-field"><span>Inicio</span>
            <input class="field" name="starts_on" type="date" value="${cycle.starts_on || ""}" required /></label>
          <label class="cycle-field"><span>Fin (opcional)</span>
            <input class="field" name="ends_on" type="date" value="${cycle.ends_on || ""}" /></label>
          <button class="button button-add" type="submit">Guardar</button>
          <button class="button button-quiet" type="button" data-cycle-cancel="${cycle.id}">Cancelar</button>
        </form>
      </article>`;
  }
  const actions = cycle.can_manage
    ? `<div class="cycle-actions">
        <button class="button button-quiet" type="button" data-cycle-edit="${cycle.id}">Editar</button>
        <button class="button button-quiet" type="button" data-cycle-toggle="${cycle.id}">${enabled ? "Deshabilitar" : "Habilitar"}</button>
        <button class="button button-quiet button-danger" type="button" data-cycle-delete="${cycle.id}"
          ${courseCount ? `disabled title="Tiene cursos asociados: deshabilítalo para conservar su histórico."` : ""}>Eliminar</button>
      </div>`
    : `<div class="cycle-actions"><span class="form-note">Asignado por el administrador</span></div>`;
  return `
    <article class="cycle-row ${enabled ? "" : "is-disabled"}">
      <span class="cycle-mark" aria-hidden="true">◷</span>
      <div>
        <strong>${escapeHtml(cycle.name)} ${enabled
          ? '<em class="teacher-status">Habilitado</em>'
          : '<em class="teacher-status is-inactive">Deshabilitado</em>'}</strong>
        <span>${escapeHtml(summary)}</span>
        <span class="cycle-context">${escapeHtml(context)}</span>
      </div>
      ${actions}
    </article>`;
}

function renderCycles(preferredCycleId = state.activeCycleId) {
  const storedCycleId = Number(localStorage.getItem("aula-active-cycle"));
  const selectedCycleId = state.cycles.some((cycle) => cycle.id === preferredCycleId)
    ? preferredCycleId
    : state.cycles.some((cycle) => cycle.id === storedCycleId)
      ? storedCycleId
      : state.cycles[0]?.id || null;
  state.activeCycleId = selectedCycleId;
  elements.activeCycle.innerHTML = `<option value="">Selecciona un ciclo</option>${state.cycles
    .map((cycle) => `<option value="${cycle.id}">${escapeHtml(cycle.name)}</option>`)
    .join("")}`;
  elements.activeCycle.value = selectedCycleId ? String(selectedCycleId) : "";
  // HU-C3: un ciclo deshabilitado no admite cursos nuevos. HU-C4: el docente
  // registra cursos solo en los ciclos que él creó (`can_manage`).
  const enabledCycles = state.cycles.filter(
    (cycle) => cycle.enabled !== false && cycle.can_manage,
  );
  const previousCreationCycle = Number(elements.courseCreationCycle.value);
  elements.courseCreationCycle.innerHTML = `<option value="">Selecciona un ciclo</option>${enabledCycles
    .map((cycle) => `<option value="${cycle.id}">${escapeHtml(cycle.name)}</option>`)
    .join("")}`;
  const creationCycle = enabledCycles.some((cycle) => cycle.id === previousCreationCycle)
    ? previousCreationCycle
    : enabledCycles.some((cycle) => cycle.id === selectedCycleId) ? selectedCycleId : null;
  elements.courseCreationCycle.value = creationCycle ? String(creationCycle) : "";
  const createCourseButton = $("#create-course-form button[type=submit]");
  createCourseButton.disabled = !Number(elements.courseCreationCycle.value);
  $("#course-cycle-hint").hidden = Boolean(Number(elements.courseCreationCycle.value));
  $("#cycle-count").textContent = state.cycles.length;
  renderCourseCreation();
  $("#cycle-list").innerHTML = state.cycles.map(renderCycleRow).join("");
  $("#cycle-list-empty").hidden = state.cycles.length > 0;
  if (typeof initInstitutionPicker === "function") {
    document.querySelectorAll("#cycle-list [data-institution-picker]").forEach((picker) => {
      initInstitutionPicker(picker, Number(picker.dataset.selectedSpecialty) || null, { keepCurrent: true });
    });
  }
  renderTeacherAssignments();
  renderWorkCourseSelectors();
  if (selectedCycleId) localStorage.setItem("aula-active-cycle", String(selectedCycleId));
  if (state.appView === "cycles") setAppView("cycles");
}

function renderCourseCreation() {
  const selectedCycleId = Number(elements.courseCreationCycle.value) || null;
  const cycleById = new Map(state.cycles.map((cycle) => [cycle.id, cycle.name]));
  const courses = state.availableCourses.filter(
    (course) => !selectedCycleId || course.cycle_id === selectedCycleId,
  );
  // HU-C4: cada curso muestra código, nombre y estado, con sus acciones.
  $("#course-creation-list").innerHTML = courses.length
    ? courses.map((course) => {
        const enabled = course.enabled !== false;
        if (state.editingCourseId === course.id) {
          return `
            <article class="course-creation-row is-editing">
              <form class="course-edit-form" data-course-edit-form="${course.id}">
                <label class="cycle-field"><span>Código</span>
                  <input class="field" name="code" maxlength="32" value="${escapeHtml(course.code || "")}" required /></label>
                <label class="cycle-field"><span>Nombre</span>
                  <input class="field" name="name" maxlength="255" value="${escapeHtml(course.name)}" required /></label>
                <button class="button button-add" type="submit">Guardar</button>
                <button class="button button-quiet" type="button" data-course-cancel="${course.id}">Cancelar</button>
              </form>
            </article>`;
        }
        return `
        <article class="course-creation-row ${enabled ? "" : "is-disabled"}">
          <div>
            <strong>${escapeHtml(course.code ? `${course.code} · ${course.name}` : course.name)} ${enabled
              ? '<em class="teacher-status">Habilitado</em>'
              : '<em class="teacher-status is-inactive">Deshabilitado</em>'}</strong>
            <span>${escapeHtml(cycleById.get(course.cycle_id) || "Sin ciclo")} · #${course.id}${course.code ? "" : " · sin código"}</span>
          </div>
          <div class="cycle-actions">
            <button class="button button-quiet" type="button" data-course-edit="${course.id}">Editar</button>
            <button class="button button-quiet" type="button" data-course-toggle="${course.id}">${enabled ? "Deshabilitar" : "Habilitar"}</button>
            <button class="button button-quiet button-danger" type="button" data-course-delete="${course.id}">Eliminar</button>
          </div>
        </article>`;
      }).join("")
    : '<p class="setup-empty">No hay cursos en este ciclo todavía.</p>';
  $("#course-creation-count").textContent = courses.length;
}

function replaceAvailableCourse(updated) {
  state.availableCourses = state.availableCourses.map(
    (course) => course.id === updated.id ? updated : course,
  );
  if (state.course?.id === updated.id) state.course = updated;
  renderRecentCourses();
  renderCourseCreation();
}

function renderMethodOptions() {
  const descriptions = {
    bayesian_fairness: "Enfoque Bayesiano",
    roulette: "Aleatorio Uniforme",
    weighted_softmax: "Weighted softmax",
  };
  const current = elements.methodSelect.value;
  elements.methodSelect.innerHTML = state.methods.map((method) =>
    `<option value="${escapeHtml(method)}">${escapeHtml(descriptions[method] || method)}</option>`,
  ).join("");
  if (state.methods.includes(current)) {
    elements.methodSelect.value = current;
  } else if (state.methods.includes("roulette")) {
    elements.methodSelect.value = "roulette";
  } else if (state.methods.length) {
    elements.methodSelect.value = state.methods[0];
  }
  updateMethodFields();
}

function updateMethodFields() {
  elements.tauField.hidden = elements.methodSelect.value !== "weighted_softmax";
}

function renderStudents() {
  updateReplacementStatusFromEligibility();
  const students = state.students;
  const groupMode = selectedTarget() === "group";
  const plan = groupMode ? selectedExpoPlan() : null;
  const groups = plan?.groups || [];
  $("#roster-eyebrow").textContent = groupMode ? "GRUPOS PARA LA RULETA" : "ASISTENCIA";
  $("#roster-title-label").textContent = groupMode ? "Grupos" : "Estudiantes";
  $("#roster-column-label").textContent = groupMode ? "GRUPO EXPOSITOR" : "ESTUDIANTE";
  $("#roster-check-label").textContent = groupMode ? "EN RULETA" : "PRESENTE";
  $("#roster-count").textContent = groupMode ? groups.length : students.length;
  $("#metric-students").textContent = students.length;
  if (groupMode) {
    const membersById = new Map(students.map((student) => [Number(student.id), student]));
    elements.studentList.innerHTML = groups.map((group, index) => {
      const key = groupSelectionKey(plan, group);
      const members = group.student_ids
        .map((id) => membersById.get(Number(id)))
        .filter(Boolean);
      const included = !state.excludedGroupKeys.has(key);
      return `<article class="student-row roster-student-row" style="animation-delay:${Math.min(index * 22, 220)}ms">
        <div class="student-identity">
          <span class="student-avatar" aria-hidden="true">G</span>
          <div class="student-name-block">
            <div class="student-name">${escapeHtml(group.name)}</div>
            <div class="student-meta">${members.length} integrante${members.length === 1 ? "" : "s"}</div>
          </div>
        </div>
        <div class="student-actions">
          <label class="attendance-control">
            <input type="checkbox" data-round-group="${index}" ${included ? "checked" : ""}
              ${members.length ? "" : "disabled"}
              aria-label="${included ? "Incluir" : "Excluir"} ${escapeHtml(group.name)} en la ruleta" />
            <span>Incluir</span>
          </label>
        </div>
      </article>`;
    }).join("");
    elements.listEmpty.hidden = groups.length > 0;
    elements.listEmpty.querySelector("p").textContent = plan
      ? "La propuesta seleccionada no contiene grupos."
      : "Guarda una propuesta en «Trabajo en grupos» para mostrar los grupos.";
    elements.toggleAll.disabled = groups.length === 0;
  } else {
    elements.studentList.innerHTML = students.map((student, index) => {
      const id = Number(student.id);
      const roundEligible = state.roundEligibleStudentIds.has(id);
      const initial = (student.display_name || "?").trim().charAt(0).toUpperCase() || "?";
      return `<article class="student-row roster-student-row" style="animation-delay:${Math.min(index * 22, 220)}ms">
        <div class="student-identity">
          <span class="student-avatar" aria-hidden="true">${escapeHtml(initial)}</span>
          <div class="student-name-block">
            <div class="student-name">${escapeHtml(student.display_name)}</div>
            <div class="student-meta">${escapeHtml(student.external_ref)} · ID ${id}</div>
          </div>
        </div>
        <div class="student-actions">
          <label class="attendance-control">
            <input type="checkbox" data-round-id="${id}" ${roundEligible ? "checked" : ""} aria-label="Incluir a ${escapeHtml(student.display_name)} en la ronda" />
            <span>Presente</span>
          </label>
        </div>
      </article>`;
    }).join("");
    elements.listEmpty.hidden = students.length > 0;
    elements.listEmpty.querySelector("p").textContent = "Aún no hay estudiantes matriculados.";
    elements.toggleAll.disabled = students.length === 0;
  }
  updateSelectionControls();
}

function renderManagementStudents() {
  const students = state.managementStudents;
  $("#management-count").textContent = students.length;
  const rosterImported = Boolean(state.course?.roster_imported);
  $("#roster-import-note").textContent = rosterImported
    ? "La lista inicial de este curso ya fue cargada para el ciclo. Puedes seguir matriculando, editando o retirando estudiantes individualmente."
    : state.course?.cycle_id
      ? "El Excel admite NRO, CÓDIGO, ALUMNO, ESP, CONDICION, CORREO UNI y VECES REPETIDAS. El correo enlaza o crea la cuenta del alumno. La lista se carga una sola vez por ciclo."
      : "Curso histórico sin ciclo académico: conserva el comportamiento de carga anterior.";
  elements.importButton.disabled = rosterImported || !elements.rosterFile.files[0];
  elements.adminStudentList.innerHTML = students.map((student) => {
    const id = Number(student.id);
    const details = [
      student.roster_number && `NRO ${student.roster_number}`,
      student.specialty && `ESP ${student.specialty}`,
      student.student_condition,
      student.times_repeated && `Veces repetidas: ${student.times_repeated}`,
    ].filter(Boolean).map(escapeHtml).join(" · ");
    const contact = [student.phone_number, student.email].filter(Boolean).map(escapeHtml).join(" · ");
    return `<article class="student-row admin-student-row">
      <div class="student-identity">
        <span class="student-avatar" aria-hidden="true">${escapeHtml((student.display_name || "?").trim().charAt(0).toUpperCase() || "?")}</span>
        <div class="student-name-block">
          <div class="student-name">${escapeHtml(student.display_name)}${student.active ? "" : ' <span class="inactive-badge">Retirado</span>'}</div>
          <div class="student-meta">${escapeHtml(student.external_ref)} · ${contact || "Sin datos de contacto"}${details ? ` · ${details}` : ""}</div>
        </div>
      </div>
      <div class="student-actions">
        <button class="history-link" type="button" data-history-id="${id}">Historial</button>
        <button class="history-link" type="button" data-edit-id="${id}">Editar</button>
      </div>
    </article>`;
  }).join("");
  $("#admin-list-empty").hidden = students.length > 0;
}

function updateSelectionControls() {
  const presentCount = state.present.size;
  const eligibleCount = roundEligibleStudents().length;
  $("#metric-present").textContent = presentCount;
  const groupMode = selectedTarget() === "group";
  const plan = groupMode ? selectedExpoPlan() : null;
  const groups = plan?.groups || [];
  const allGroupsIncluded = groups.length > 0
    && groups.every((group) => !state.excludedGroupKeys.has(groupSelectionKey(plan, group)));
  const allSelected = state.students.length > 0 && eligibleCount === state.students.length;
  elements.toggleAll.textContent = groupMode
    ? allGroupsIncluded ? "Desmarcar todos" : "Marcar todos"
    : allSelected ? "Desmarcar todos" : "Marcar todos";
  elements.markSessionPresent.hidden = groupMode;
  elements.markSessionPresent.disabled = !state.session || state.students.length === 0;
  elements.startRound.disabled = !state.course || state.students.length === 0;
  const groupCandidates = groupMode ? expoGroupCandidates() : [];
  elements.runButton.disabled = groupMode
    ? !state.course || groupCandidates.length === 0
    : !state.course || eligibleCount === 0 || state.students.length === 0 || state.participationPending;
  const replacementButton = $("#replacement-toggle-button");
  replacementButton.disabled = state.lastSelectedStudentIds.size === 0;
  replacementButton.setAttribute("aria-pressed", String(state.replacementEnabled));
  replacementButton.textContent = `Reposición: ${state.replacementEnabled ? "Sí" : "No"}`;
  $("#replacement-note").textContent = state.lastSelectedStudentIds.size
    ? "Marca o desmarca a la última selección para próximas rondas."
    : "Disponible después de una ronda.";
  elements.selectionNote.textContent = eligibleCount
    ? `${eligibleCount} estudiante${eligibleCount === 1 ? "" : "s"} marcado${eligibleCount === 1 ? "" : "s"} para esta ronda. La asistencia se registra por separado.`
    : "Marca estudiantes en la lista para habilitar la selección.";
  $("#expo-fields").hidden = !groupMode;
  if (groupMode) {
    elements.selectionNote.textContent = groupCandidates.length
      ? `${groupCandidates.length} grupo${groupCandidates.length === 1 ? "" : "s"} marcado${groupCandidates.length === 1 ? "" : "s"} para la ruleta.`
      : selectedExpoPlan()
        ? "Marca al menos un grupo y verifica que tenga integrantes presentes."
        : "Guarda una propuesta en «Trabajo en grupos» para elegir un grupo expositor.";
    $("#expo-settings-note").textContent = state.exposureTimeSettings
      ? `Cronómetro: mínimo ${state.exposureTimeSettings.min_minutes} min · máximo ${state.exposureTimeSettings.max_minutes} min.`
      : "Cargando los tiempos de exposición del curso...";
  }
  const slots = $("#slots-input");
  slots.max = String(Math.max(1, eligibleCount));
  if (eligibleCount && Number(slots.value) > eligibleCount) slots.value = String(eligibleCount);
}

function renderMetrics(metrics) {
  state.metrics = metrics;
  const coverage = Number(metrics?.coverage || 0);
  const percent = Math.max(0, Math.min(100, coverage * 100));
  $("#metric-coverage").textContent = `${Math.round(percent)}%`;
  $("#fairness-bar-fill").style.width = `${percent}%`;
  $("#fairness-caption").textContent = metrics?.n_students
    ? `${Math.round(percent)}% de cobertura · ${metrics.n_students} estudiantes`
    : "Sin estudiantes matriculados.";
}

function renderCourse() {
  const course = state.course;
  const isLoaded = Boolean(course);
  renderRecentCourses();
  setAppView(state.appView);
  elements.managementView.hidden = !isLoaded;
  elements.setupCourseEmpty.hidden = isLoaded;
  $("#management-title").textContent = course ? `Matrícula · ${course.name}` : "Matrícula inicial";
  if (!isLoaded) return;
  setCourseView(state.courseView);
  renderSessionBox();
  renderStudents();
  renderManagementStudents();
  renderGroupPlans();
  if (state.courseView === "materials") loadCourseMaterials();
  if (state.metrics) renderMetrics(state.metrics);
}

function clearCourseSelection() {
  stopExpoTimer();
  state.course = null;
  state.materials = [];
  elements.materialSession.value = "";
  renderCourseMaterials();
  state.students = [];
  state.managementStudents = [];
  state.session = null;
  state.sessionAttendanceSnapshot = new Set();
  state.proposal = null;
  state.groupPlans = [];
  state.activeGroupPlanId = null;
  state.groupPlanEditing = false;
  state.draftGroups = [];
  state.exposureTimeSettings = null;
  renderExpoPlanOptions();
  state.present = new Set();
  state.roundEligibleStudentIds = new Set();
  state.lastSelectedStudentIds = new Set();
  state.metrics = null;
  if (typeof resetQuickActivities === "function") resetQuickActivities(false);
  renderCourse();
}

function renderWorkCourseSelectors() {
  const cycleOptions = `<option value="">Selecciona un ciclo</option>${state.cycles
    .map((cycle) => `<option value="${cycle.id}">${escapeHtml(cycle.name)}</option>`)
    .join("")}`;
  elements.dailyCycle.innerHTML = cycleOptions;
  elements.dailyCycle.value = state.activeCycleId ? String(state.activeCycleId) : "";

  const filteredCourses = state.activeCycleId
    ? state.availableCourses.filter((course) => course.cycle_id === state.activeCycleId)
    : state.availableCourses;
  const courseOptions = `<option value="">Selecciona un curso</option>${filteredCourses
    .map((course) => `<option value="${course.id}">${escapeHtml(courseLabel(course))}${
      course.enabled === false ? " · deshabilitado" : ""
    }</option>`)
    .join("")}`;
  elements.dailyCourse.innerHTML = courseOptions;
  elements.enrollmentCourse.innerHTML = courseOptions;
  const selectedCourseId = filteredCourses.some((course) => course.id === state.course?.id)
    ? String(state.course.id)
    : "";
  elements.dailyCourse.value = selectedCourseId;
  elements.enrollmentCourse.value = selectedCourseId;
  renderGradeSelectors();
}

// HU-C4: "SI807U · Inteligencia de Negocios"; los cursos del MVP 1 sin
// código siguen mostrándose con su ID.
function courseLabel(course) {
  return course.code ? `${course.code} · ${course.name}` : `${course.name} · #${course.id}`;
}

function renderGradeSelectors() {
  elements.gradeCycle.innerHTML = `<option value="">Selecciona un ciclo</option>${state.cycles
    .map((cycle) => `<option value="${cycle.id}">${escapeHtml(cycle.name)}</option>`).join("")}`;
  elements.gradeCycle.value = state.gradeCycleId ? String(state.gradeCycleId) : "";
  const courses = state.gradeCycleId
    ? state.availableCourses.filter((course) => course.cycle_id === state.gradeCycleId)
    : [];
  elements.gradeCourse.innerHTML = `<option value="">Selecciona un curso</option>${courses
    .map((course) => `<option value="${course.id}">${escapeHtml(course.name)} · #${course.id}</option>`).join("")}`;
  elements.gradeCourse.value = state.gradeCourseId ? String(state.gradeCourseId) : "";
}

function formatGradeRange(startOn, endOn) {
  return `${formatDay(startOn)} - ${formatDay(endOn)}`;
}

function gradeCellStyle(value) {
  if (value === null || value === undefined) return "";
  const ratio = Math.max(0, Math.min(1, Number(value) / 5));
  const hue = 6 + ratio * 204;
  return `background: hsl(${hue} 72% ${87 - ratio * 17}%);`;
}

function renderGradeMatrix(matrix) {
  elements.gradeMatrixHead.innerHTML = `
    <tr>
      <th class="grade-student-heading">Estudiante</th>
      ${matrix.weeks.map((week) => `<th class="grade-week-heading"><span>${week.label}</span><small>${formatGradeRange(week.start_on, week.end_on)}</small></th>`).join("")}
    </tr>
  `;
  const renderCell = (value, studentId, week, type) => value === null
    ? '<td class="grade-missing" title="Sin nota registrada">-</td>'
    : `<td class="grade-value" style="${gradeCellStyle(value)}"><button class="grade-cell-button" type="button" data-grade-student="${studentId}" data-grade-week="${week}" data-grade-type="${type}" title="Ver detalle de nota ${type === "group" ? "grupal" : "individual"} de la Semana ${week}">${Number(value).toFixed(2)}</button></td>`;
  elements.gradeMatrixBody.innerHTML = matrix.students.map((student) => `
    <tr>
      <th class="grade-student-name"><span>${escapeHtml(student.display_name)}</span><small>${escapeHtml(student.external_ref)}</small></th>
      ${student.averages.map((value, index) => `
        ${renderCell(value, student.student_id, index + 1, "individual")}
      `).join("")}
    </tr>`).join("");
  elements.gradeMatrixScroll.hidden = false;
  elements.gradeLegend.hidden = false;
}

function renderGroupEventMatrix(matrix) {
  elements.gradeMatrixHead.innerHTML = `
    <tr>
      <th class="grade-student-heading">Estudiante / Grupo</th>
      ${(matrix.events || []).map((event) => `<th class="grade-week-heading"><span>${escapeHtml(event)}</span></th>`).join("")}
    </tr>`;
  elements.gradeMatrixBody.innerHTML = (matrix.students || []).map((student) => `
    <tr>
      <th class="grade-student-name">
        <span>${escapeHtml(student.display_name)}</span>
        <small>${escapeHtml(student.external_ref)} · ${escapeHtml(student.group_name || "Sin grupo registrado")}</small>
      </th>
      ${(student.event_scores || []).map((value, index) => value === null
        ? '<td class="grade-missing">-</td>'
        : `<td class="grade-value" style="${gradeCellStyle(value)}"><button class="grade-cell-button" type="button" data-grade-event="${index}" data-grade-student="${student.student_id}" title="Ver detalle del evento">${Number(value).toFixed(2)}</button></td>`
      ).join("")}
    </tr>`).join("") || '<tr><td colspan="8" class="grade-missing">Sin notas grupales registradas.</td></tr>';
  elements.gradeMatrixScroll.hidden = false;
  elements.gradeLegend.hidden = false;
}

function renderCaceriaMatrix(matrix) {
  elements.gradeMatrixHead.innerHTML = `
    <tr>
      <th class="grade-student-heading">Estudiante</th>
      ${(matrix.weeks || []).map((week) => `<th class="grade-week-heading"><span>${week.label}</span><small>${formatGradeRange(week.start_on, week.end_on)}</small></th>`).join("")}
    </tr>`;
  elements.gradeMatrixBody.innerHTML = (matrix.students || []).map((student) => `
    <tr>
      <th class="grade-student-name"><span>${escapeHtml(student.display_name)}</span><small>${escapeHtml(student.external_ref)}</small></th>
      ${(student.scores || []).map((score, index) => score.points === 0 && !score.details?.length
        ? '<td class="grade-missing">-</td>'
        : `<td class="grade-value" style="${gradeCellStyle(Math.min(score.points, 1000) / 1000)}"><button class="grade-cell-button" type="button" data-caceria-week="${index + 1}" data-caceria-student="${student.student_id}" title="Ver detalle de cacería">${Number(score.points).toLocaleString("es")}</button></td>`).join("")}
    </tr>`).join("");
  elements.gradeMatrixScroll.hidden = false;
  elements.gradeLegend.hidden = false;
}

function formatGradeValue(value) {
  return value === null || value === undefined
    ? "—"
    : Number(value).toLocaleString("es", { maximumFractionDigits: 2 });
}

function renderGradeDetails(details) {
  elements.gradeDetailDialog.classList.remove("is-group-detail");
  elements.gradeDetailTitle.textContent = details.student_name;
  elements.gradeDetailSubtitle.textContent =
    `Semana ${details.week} · ${formatGradeRange(details.start_on, details.end_on)}`;
  elements.gradeDetailSummary.innerHTML =
    `<strong>${details.total}</strong><span>participación${details.total === 1 ? "" : "es"} registradas</span>`;
  elements.gradeDetailList.innerHTML = details.participations.map((item, index) => `
    <article class="grade-detail-card">
      <div class="grade-detail-card-heading">
        <h3>Participación ${index + 1}</h3>
        <time datetime="${item.occurred_at}">${escapeHtml(formatDate(item.occurred_at))}</time>
      </div>
      <dl class="grade-detail-fields">
        <div><dt>Pregunta</dt><dd>${escapeHtml(item.question || "—")}</dd></div>
        <div><dt>Nota individual (0 a 5)</dt><dd>${formatGradeValue(item.score)}</dd></div>
        <div><dt>Comentario</dt><dd>${escapeHtml(item.comment || "—")}</dd></div>
        <div><dt>Presente</dt><dd><span class="attendance-badge ${item.present ? "is-present" : "is-absent"}">${item.present ? "Sí" : "No"}</span></dd></div>
      </dl>
    </article>`).join("");
  elements.gradeDetailDialog.showModal();
}

function renderGroupGradeDetails(details) {
  elements.gradeDetailDialog.classList.add("is-group-detail");
  elements.gradeDetailTitle.textContent = details.student_name;
  elements.gradeDetailSubtitle.textContent =
    `Nota grupal · Semana ${details.week} · ${formatGradeRange(details.start_on, details.end_on)}`;
  elements.gradeDetailSummary.innerHTML =
    `<strong>${details.total}</strong><span>exposición${details.total === 1 ? "" : "es"} grupal${details.total === 1 ? "" : "es"} registradas</span>`;
  elements.gradeDetailList.innerHTML = details.expositions.map((item, index) => `
    <article class="grade-detail-card">
      <div class="grade-detail-card-heading">
        <h3>${escapeHtml(item.group_name || `Grupo ${index + 1}`)}</h3>
        <time datetime="${item.recorded_at}">${escapeHtml(formatDate(item.recorded_at))}</time>
      </div>
      <dl class="grade-detail-fields">
        <div><dt>Nota grupal (0 a 5)</dt><dd>${formatGradeValue(item.group_score)}</dd></div>
        <div><dt>Nota individual del integrante</dt><dd>${formatGradeValue(item.individual_score)}</dd></div>
        <div><dt>Comentario del grupo</dt><dd>${escapeHtml(item.comment || "—")}</dd></div>
        <div><dt>Presente</dt><dd><span class="attendance-badge ${item.present ? "is-present" : "is-absent"}">${item.present ? "Sí" : "No"}</span></dd></div>
        <div><dt>Fecha de exposición</dt><dd>${escapeHtml(formatDay(item.session_date))}</dd></div>
      </dl>
    </article>`).join("");
  elements.gradeDetailDialog.showModal();
}

async function showEventGradeDetail(studentId, eventIndex) {
  const courseId = state.gradeMatrix?.course_id;
  const event = state.gradeMatrix?.events?.[eventIndex];
  if (!courseId || !event) return;
  elements.gradeDetailTitle.textContent = "Cargando detalle...";
  elements.gradeDetailSubtitle.textContent = "";
  elements.gradeDetailSummary.innerHTML = "";
  elements.gradeDetailList.innerHTML = "";
  elements.gradeDetailDialog.classList.add("is-group-detail");
  elements.gradeDetailDialog.showModal();
  try {
    const details = await api(
      `/courses/${courseId}/group-event-grades/details?student_id=${studentId}&event=${encodeURIComponent(event)}`,
    );
    elements.gradeDetailTitle.textContent = details.student_name;
    elements.gradeDetailSubtitle.textContent = details.event;
    elements.gradeDetailSummary.innerHTML =
      `<strong>${details.total}</strong><span>exposición${details.total === 1 ? "" : "es"} registradas</span>`;
    elements.gradeDetailList.innerHTML = details.expositions.map((item) => `
      <article class="grade-detail-card">
        <div class="grade-detail-card-heading">
          <h3>${escapeHtml(item.group_name)}</h3>
          <time datetime="${item.recorded_at}">${escapeHtml(formatDate(item.recorded_at))}</time>
        </div>
        <dl class="grade-detail-fields">
          <div><dt>Nota individual</dt><dd>${formatGradeValue(item.individual_score)}</dd></div>
          <div><dt>Nota grupal</dt><dd>${formatGradeValue(item.group_score)}</dd></div>
          <div><dt>Nota final</dt><dd>${formatGradeValue(item.final_score)}</dd></div>
          <div><dt>Comentario individual</dt><dd>${escapeHtml(item.individual_comment || "—")}</dd></div>
          <div><dt>Comentario grupal</dt><dd>${escapeHtml(item.group_comment || "—")}</dd></div>
        </dl>
      </article>`).join("") || '<p class="grade-detail-empty">Sin exposiciones registradas para este evento.</p>';
  } catch (error) {
    elements.gradeDetailDialog.close();
    notify(error.message, true);
  }
}

async function showCaceriaGradeDetail(studentId, week) {
  const student = state.caceriaMatrix?.students?.find((item) => item.student_id === studentId);
  const score = student?.scores?.[week - 1];
  if (!student || !score) return;
  const weekInfo = state.caceriaMatrix.weeks[week - 1];
  elements.gradeDetailDialog.classList.remove("is-group-detail");
  elements.gradeDetailTitle.textContent = student.display_name;
  elements.gradeDetailSubtitle.textContent =
    `${weekInfo.label} · ${formatGradeRange(weekInfo.start_on, weekInfo.end_on)}`;
  elements.gradeDetailSummary.innerHTML =
    `<strong>${Number(score.points).toLocaleString("es")}</strong><span>puntos totales de cacería</span>`;
  elements.gradeDetailList.innerHTML = (score.details || []).map((item) => `
    <article class="grade-detail-card">
      <div class="grade-detail-card-heading">
        <h3>${escapeHtml(item.title)}</h3>
        <time datetime="${item.activity_date}">${escapeHtml(formatDay(item.activity_date))}</time>
      </div>
      <dl class="grade-detail-fields">
        <div><dt>Origen</dt><dd>${item.source === "wayground" ? "Wayground" : "Cacería en vivo"}</dd></div>
        <div><dt>Puesto</dt><dd>${item.rank}°</dd></div>
        <div><dt>Puntaje</dt><dd>${Number(item.points).toLocaleString("es")}</dd></div>
        <div><dt>Correctas</dt><dd>${item.correct}</dd></div>
        <div><dt>Incorrectas</dt><dd>${item.incorrect}</dd></div>
        <div><dt>Preguntas</dt><dd>${item.question_count}</dd></div>
      </dl>
    </article>`).join("") || '<p class="grade-detail-empty">Sin cacerías registradas en esta semana.</p>';
  elements.gradeDetailDialog.showModal();
}

async function loadGradeDetails(studentId, week, gradeType) {
  const cycleId = Number(elements.gradeCycle.value) || state.gradeCycleId;
  const courseId = state.gradeMatrix?.course_id;
  if (!cycleId || !courseId) return;
  elements.gradeDetailTitle.textContent = "Cargando detalle...";
  elements.gradeDetailSubtitle.textContent = "";
  elements.gradeDetailSummary.innerHTML = "";
  elements.gradeDetailList.innerHTML = "";
  elements.gradeDetailDialog.showModal();
  try {
    const endpoint = gradeType === "group"
      ? "weekly-group-grades/details"
      : "weekly-grades/details";
    const details = await api(
      `/courses/${courseId}/${endpoint}?cycle_id=${cycleId}&student_id=${studentId}&week=${week}`,
    );
    if (gradeType === "group") renderGroupGradeDetails(details);
    else renderGradeDetails(details);
  } catch (error) {
    elements.gradeDetailDialog.close();
    notify(error.message, true);
  }
}

async function loadGradeMatrix() {
  const cycleId = Number(elements.gradeCycle.value) || state.gradeCycleId || null;
  const selectedCourseId = Number(elements.gradeCourse.value) || null;
  const activeCourseId = Number(elements.recentCourses.value)
    || Number(elements.dailyCourse.value)
    || state.course?.id
    || null;
  const activeCourse = state.availableCourses.find(
    (course) => course.id === activeCourseId && course.cycle_id === cycleId,
  );
  const courseId = selectedCourseId || activeCourse?.id || null;
  state.gradeCycleId = cycleId;
  state.gradeCourseId = selectedCourseId;
  renderGradeSelectors();
  elements.gradeMatrixScroll.hidden = true;
  elements.gradeLegend.hidden = true;
  if (!cycleId || !courseId) {
    elements.gradeAnalysisNote.textContent = cycleId
      ? "Selecciona un curso para mostrar el análisis."
      : "Selecciona un ciclo y un curso para mostrar el análisis.";
    return;
  }
  elements.gradeAnalysisNote.textContent = "Cargando análisis semanal...";
  try {
    const [matrix, caceria] = await Promise.all([
      api(`/courses/${courseId}/weekly-grades?cycle_id=${cycleId}`),
      api(`/courses/${courseId}/weekly-caceria-scores?cycle_id=${cycleId}`),
    ]);
    state.gradeMatrix = matrix;
    state.caceriaMatrix = caceria;
    if (state.gradeSubsection === "group") renderGroupEventMatrix(matrix);
    else if (state.gradeSubsection === "caceria") renderCaceriaMatrix(caceria);
    else renderGradeMatrix(matrix);
    elements.gradeAnalysisNote.textContent =
      `${matrix.students.length} estudiantes activos · análisis en tres subsecciones`;
  } catch (error) {
    elements.gradeAnalysisNote.textContent = error.message;
  }
}

function setAppView(view) {
  const previousView = state.appView;
  const isStudent = state.authenticatedUser?.role === "estudiante";
  elements.appShell.classList.toggle("student-mode", isStudent);
  if (state.liveRankingTimer && view !== "ranking") {
    clearInterval(state.liveRankingTimer);
    state.liveRankingTimer = null;
  }
  if (isStudent) {
    const ranking = view === "ranking";
    if (previousView !== (ranking ? "ranking" : "studentPortal")) window.scrollTo(0, 0);
    state.appView = ranking ? "ranking" : "studentPortal";
    elements.studentPortal.hidden = ranking;
    elements.liveRankingPage.hidden = !ranking;
    document.querySelector(".app-navigation").hidden = false;
    elements.studentCoursesViewButton.hidden = ranking;
    elements.studentHistoryViewButton.hidden = ranking;
    elements.studentReviewViewButton.hidden = true;
    elements.studentActivityViewButton.hidden = ranking;
    elements.liveRankingViewButton.hidden = false;
    elements.liveRankingBack.hidden = !ranking;
    elements.liveRankingViewButton.classList.toggle("active", ranking);
    if (ranking) {
      elements.liveRankingViewButton.setAttribute("aria-current", "page");
      openLiveRanking();
    } else {
      elements.liveRankingViewButton.removeAttribute("aria-current");
      setStudentPortalView(state.studentPortalView);
    }
    [
      elements.dailyViewButton,
      elements.gradesViewButton,
      elements.institutionsViewButton,
      elements.cyclesViewButton,
      elements.teachersViewButton,
      elements.studentAccountsViewButton,
      elements.coursesViewButton,
      elements.enrollmentViewButton,
    ].forEach((button) => {
      button.hidden = true;
      button.classList.remove("active");
      button.removeAttribute("aria-current");
    });
    elements.cyclesSetupPage.hidden = true;
    elements.institutionsPage.hidden = true;
    elements.teacherManagementPage.hidden = true;
    elements.studentAccountsPage.hidden = true;
    elements.courseCreationPage.hidden = true;
    elements.academicSetupPage.hidden = true;
    $("#daily-course-picker").hidden = true;
    elements.workspace.hidden = true;
    elements.emptyState.hidden = true;
    $("#refresh-button").hidden = true;
    document.querySelector(".topbar").hidden = true;
    document.querySelector(".page-heading").hidden = true;
    document.querySelector(".sidebar-section").hidden = true;
    document.querySelector(".sidebar-role").hidden = true;
    document.querySelector(".sidebar-bottom").hidden = true;
    elements.sidebarUser.textContent = `${state.authenticatedUser.full_name} · Estudiante`;
    return;
  }
  elements.studentPortal.hidden = true;
  elements.liveRankingPage.hidden = view !== "ranking";
  elements.liveRankingBack.hidden = true;
  [
    elements.studentCoursesViewButton,
    elements.studentHistoryViewButton,
    elements.studentReviewViewButton,
    elements.studentActivityViewButton,
  ].forEach((button) => {
    button.hidden = true;
    button.classList.remove("active");
    button.removeAttribute("aria-current");
  });
  elements.dailyViewButton.hidden = false;
  elements.enrollmentViewButton.hidden = false;
  document.querySelector(".topbar").hidden = false;
  document.querySelector(".page-heading").hidden = false;
  document.querySelector(".app-navigation").hidden = false;
  document.querySelector(".sidebar-section").hidden = false;
  document.querySelector(".sidebar-bottom").hidden = false;
  $("#refresh-button").hidden = false;
  const isAdminView = state.authenticatedUser?.role === "administrador"
    && state.viewAs === "administrador";
  const teacherView = state.authenticatedUser?.role === "docente" || state.viewAs === "docente";
  if (!teacherView && (view === "daily" || view === "grades")) {
    view = "cycles";
  }
  // HU-C3: el docente gestiona sus propios ciclos académicos. HU-C4: también
  // registra sus cursos, así que "Gestión de cursos" ya no es solo del
  // Administrador. La estructura institucional (HU-A5 a A7) sí lo es.
  if (!isAdminView && ["teachers", "studentAccounts", "institutions"].includes(view)) {
    view = "enrollment";
  }
  if (previousView !== view) window.scrollTo(0, 0);
  state.appView = view;
  const cycles = view === "cycles";
  const institutions = view === "institutions";
  const teachers = view === "teachers";
  const studentAccounts = view === "studentAccounts";
  const createCourse = view === "createCourse";
  const enrollment = view === "enrollment";
  const daily = view === "daily";
  const grades = view === "grades";
  const ranking = view === "ranking";
  const course = state.course;
  const cycle = state.cycles.find((item) => item.id === course?.cycle_id);
  elements.cyclesSetupPage.hidden = !cycles;
  elements.institutionsPage.hidden = !institutions;
  elements.teacherManagementPage.hidden = !teachers;
  elements.studentAccountsPage.hidden = !studentAccounts;
  elements.courseCreationPage.hidden = !createCourse;
  if (createCourse) renderCourseCreation();
  elements.academicSetupPage.hidden = !enrollment;
  $("#daily-course-picker").hidden = !daily;
  elements.workspace.hidden = !daily || !course;
  elements.gradesView.hidden = !grades;
  elements.emptyState.hidden = !daily || Boolean(course);
  $("#refresh-button").disabled = !daily || !course;
  elements.dailyViewButton.classList.toggle("active", daily);
  elements.gradesViewButton.classList.toggle("active", grades);
  elements.cyclesViewButton.classList.toggle("active", cycles);
  elements.institutionsViewButton.classList.toggle("active", institutions);
  elements.teachersViewButton.classList.toggle("active", teachers);
  elements.studentAccountsViewButton.classList.toggle("active", studentAccounts);
  elements.coursesViewButton.classList.toggle("active", createCourse);
  elements.enrollmentViewButton.classList.toggle("active", enrollment);
  elements.liveRankingViewButton.classList.toggle("active", ranking);
  [
    elements.dailyViewButton,
    elements.gradesViewButton,
    elements.institutionsViewButton,
    elements.cyclesViewButton,
    elements.teachersViewButton,
    elements.studentAccountsViewButton,
    elements.coursesViewButton,
    elements.enrollmentViewButton,
    elements.liveRankingViewButton,
  ]
    .forEach((button) => button.removeAttribute("aria-current"));
  const activeButton = daily
    ? elements.dailyViewButton
    : grades
      ? elements.gradesViewButton
    : ranking
      ? elements.liveRankingViewButton
    : institutions
      ? elements.institutionsViewButton
    : cycles
      ? elements.cyclesViewButton
      : teachers
        ? elements.teachersViewButton
        : studentAccounts
          ? elements.studentAccountsViewButton
          : createCourse
            ? elements.coursesViewButton
            : elements.enrollmentViewButton;
  activeButton.setAttribute("aria-current", "page");
  elements.dailyViewButton.hidden = !teacherView;
  elements.gradesViewButton.hidden = !teacherView;
  elements.cyclesViewButton.hidden = false;
  elements.institutionsViewButton.hidden = !isAdminView;
  elements.teachersViewButton.hidden = !isAdminView;
  elements.studentAccountsViewButton.hidden = !isAdminView;
  elements.coursesViewButton.hidden = false;
  elements.liveRankingViewButton.hidden = false;
  elements.activeRole.closest(".sidebar-role").hidden = state.authenticatedUser?.role !== "administrador";
  elements.studentAccountForm.hidden = !isAdminView;
  $("#create-course-form button[type=submit]").disabled =
    !Number(elements.courseCreationCycle.value);
  elements.sidebarUser.textContent = `${state.authenticatedUser?.full_name || ""} · ${
    state.authenticatedUser?.role === "administrador" ? "Administrador" : "Docente"
  }`;
  if (grades) loadGradeMatrix();
  if (ranking) openLiveRanking();
  document.querySelector(".page-heading").hidden = ranking;
  if (institutions) {
    elements.courseTitle.textContent = "Estructura institucional";
    elements.pageEyebrow.firstChild.textContent = "ADMINISTRACIÓN ";
    elements.courseMeta.textContent = `${state.institutions.length} universidad${state.institutions.length === 1 ? "" : "es"} registrada${state.institutions.length === 1 ? "" : "s"}.`;
    elements.breadcrumbCourse.textContent = "INSTITUCIÓN";
    if (typeof renderInstitutionViews === "function") renderInstitutionViews();
  } else if (cycles) {
    elements.courseTitle.textContent = "Ciclos académicos";
    elements.pageEyebrow.firstChild.textContent = "PERIODOS ACADÉMICOS ";
    elements.courseMeta.textContent = `${state.cycles.length} ciclo${state.cycles.length === 1 ? "" : "s"} registrado${state.cycles.length === 1 ? "" : "s"}.`;
    elements.breadcrumbCourse.textContent = "CICLOS";
  } else if (enrollment) {
    elements.courseTitle.textContent = "Matrícula de estudiantes";
    elements.pageEyebrow.firstChild.textContent = "CONFIGURACIÓN DE CURSOS ";
    elements.courseMeta.textContent = course
      ? `${course.name} · Curso #${course.id}${cycle ? ` · Ciclo ${cycle.name}` : ""}`
      : "Selecciona un ciclo y un curso para administrar su lista.";
    elements.breadcrumbCourse.textContent = "MATRÍCULA";
  } else if (teachers) {
    elements.courseTitle.textContent = "Gestión de docentes";
    elements.pageEyebrow.firstChild.textContent = "ADMINISTRACIÓN ";
    elements.courseMeta.textContent = `${state.teachers.length} docente${state.teachers.length === 1 ? "" : "s"} registrado${state.teachers.length === 1 ? "" : "s"}.`;
    elements.breadcrumbCourse.textContent = "DOCENTES";
  } else if (studentAccounts) {
    elements.courseTitle.textContent = "Cuentas de alumnos";
    elements.pageEyebrow.firstChild.textContent = "USUARIOS ESTUDIANTILES ";
    elements.courseMeta.textContent = `${state.studentAccounts.length} cuenta${state.studentAccounts.length === 1 ? "" : "s"} registrada${state.studentAccounts.length === 1 ? "" : "s"}.`;
    elements.breadcrumbCourse.textContent = "ALUMNOS";
  } else if (createCourse) {
    elements.courseTitle.textContent = "Gestión de cursos";
    elements.pageEyebrow.firstChild.textContent = "CURSOS POR CICLO ";
    elements.courseMeta.textContent = isAdminView
      ? "Registra, modifica, deshabilita o elimina cursos (código, nombre y estado) dentro de un ciclo académico."
      : "Registra tus cursos (código, nombre y estado) dentro de tus ciclos académicos.";
    elements.breadcrumbCourse.textContent = "CURSOS";
  } else if (grades) {
    elements.courseTitle.textContent = "Análisis de notas";
    elements.pageEyebrow.firstChild.textContent = "SEGUIMIENTO ACADÉMICO ";
    elements.courseMeta.textContent = "Consulta el promedio semanal de los estudiantes por ciclo y curso.";
    elements.breadcrumbCourse.textContent = "NOTAS";
  } else {
    elements.courseTitle.textContent = course?.name || "Panel de selección";
    elements.pageEyebrow.firstChild.textContent = "SELECCIÓN EQUITATIVA ";
    elements.courseMeta.textContent = course
      ? `Curso #${course.id}${cycle ? ` · Ciclo ${cycle.name}` : ""}`
      : "Selecciona un curso o créalo desde Matrícula de estudiantes para comenzar.";
    elements.breadcrumbCourse.textContent = course ? `CURSO #${course.id}` : "SIN CURSO";
  }
}

function setCourseView(view) {
  state.courseView = view;
  const attendance = view === "attendance";
  const participations = view === "participations";
  const groups = view === "groups";
  const materials = view === "materials";
  const quick = view === "quick";
  elements.attendanceView.hidden = participations || groups || materials || quick;
  elements.quickView.hidden = !quick;
  elements.quickTab.classList.toggle("active", quick);
  elements.quickTab.setAttribute("aria-selected", String(quick));
  elements.participationsView.hidden = !participations;
  elements.groupsView.hidden = !groups;
  elements.materialsView.hidden = !materials;
  elements.attendanceTab.classList.toggle("active", attendance);
  elements.participationsTab.classList.toggle("active", participations);
  elements.groupsTab.classList.toggle("active", groups);
  elements.materialsTab.classList.toggle("active", materials);
  elements.attendanceTab.setAttribute("aria-selected", String(attendance));
  elements.participationsTab.setAttribute("aria-selected", String(participations));
  elements.groupsTab.setAttribute("aria-selected", String(groups));
  elements.materialsTab.setAttribute("aria-selected", String(materials));
}

function formatMaterialSize(size) {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function renderCourseMaterials() {
  elements.courseMaterialList.innerHTML = state.materials.map((material) => `
    <article class="course-material-card">
      <div class="course-material-info">
        <strong>${escapeHtml(material.title)}</strong>
        <span>${escapeHtml(material.file_name)} · ${formatMaterialSize(material.size_bytes)}</span>
        <span>${escapeHtml(material.topic || "Sin tema")}${material.class_session_id
          ? ` · Sesión #${material.class_session_id}` : ""}</span>
      </div>
      <div class="course-material-actions">
        <a class="button button-quiet" href="/courses/${state.course.id}/materials/${material.id}/content" download>Descargar</a>
        <form class="material-replace-form" data-replace-material="${material.id}">
          <label class="sr-only" for="replace-material-${material.id}">Reemplazar archivo de ${escapeHtml(material.title)}</label>
          <input class="field" id="replace-material-${material.id}" type="file" name="file" accept=".pptx,.docx,.xlsx,.pdf" required />
          <button class="button button-quiet" type="submit">Reemplazar archivo</button>
        </form>
        <button class="button button-quiet" type="button" data-delete-material="${material.id}">Eliminar</button>
      </div>
    </article>
  `).join("");
  $("#course-materials-empty").hidden = state.materials.length > 0;
}

async function loadCourseMaterials() {
  if (!state.course) return;
  const courseId = state.course.id;
  elements.materialStatus.textContent = "Cargando materiales...";
  try {
    const [materials, sessions] = await Promise.all([
      api(`/courses/${courseId}/materials`),
      api(`/courses/${courseId}/class-sessions`),
    ]);
    if (state.course?.id !== courseId) return;
    state.materials = materials;
    const selectedSession = elements.materialSession.value;
    elements.materialSession.innerHTML = `<option value="">Asociar solo al curso</option>${sessions
      .map((session) => `<option value="${session.id}">Sesión #${session.id} · ${escapeHtml(session.topic || session.label || "Sin tema")} · ${escapeHtml(session.session_date || "")}</option>`)
      .join("")}`;
    if (sessions.some((session) => String(session.id) === selectedSession)) {
      elements.materialSession.value = selectedSession;
    }
    renderCourseMaterials();
    elements.materialStatus.textContent = "";
  } catch (error) {
    if (state.course?.id !== courseId) return;
    elements.materialStatus.textContent = error.message;
    notify(`No se pudieron cargar los materiales: ${error.message}`, true);
  }
}

async function submitMaterialForm(form, materialId = null) {
  const file = form.querySelector('input[type="file"]').files[0];
  if (!file || !state.course) return;
  const courseId = state.course.id;
  if (!window.confirm(
    materialId
      ? "¿Reemplazar el archivo y el texto fuente de este material?"
      : `¿Guardar «${file.name}» en el curso ${state.course.name}?`,
  )) return;
  const formData = new FormData();
  formData.append("file", file);
  if (!materialId) {
    const title = elements.materialUploadForm.elements.title.value.trim();
    const topic = elements.materialUploadForm.elements.topic.value.trim();
    const sessionId = elements.materialSession.value;
    if (title) formData.append("title", title);
    if (topic) formData.append("topic", topic);
    if (sessionId) formData.append("class_session_id", sessionId);
  }
  const button = form.querySelector('button[type="submit"]');
  setBusy(button, true, materialId ? "Reemplazando..." : "Guardando...");
  elements.materialStatus.textContent = "";
  try {
    const path = `/courses/${courseId}/materials${materialId ? `/${materialId}` : ""}`;
    await api(path, { method: materialId ? "PUT" : "POST", body: formData });
    if (state.course?.id === courseId) {
      if (!materialId) elements.materialUploadForm.reset();
      await loadCourseMaterials();
    }
    notify(materialId ? "Material reemplazado." : "Material guardado.");
  } catch (error) {
    elements.materialStatus.textContent = error.message;
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
}

function renderSessionBox() {
  const session = state.session;
  elements.sessionFormView.hidden = Boolean(session);
  elements.sessionActiveView.hidden = !session;
  if (session) {
    $("#session-active-title").textContent = session.topic ? `Sesión #${session.id} · ${session.topic}` : `Sesión #${session.id}`;
    $("#session-active-meta").textContent = `${formatDay(session.session_date)} · ${session.present_count} de ${session.total_count} presentes`;
    return;
  }
  const proposal = state.proposal;
  $("#session-date-label").textContent = proposal ? formatDay(proposal.session_date) : "";
  $("#session-hint").textContent = proposal?.suggested_topic
    ? "Tema propuesto desde el sílabo: puedes confirmarlo o corregirlo."
    : "Este curso no tiene tema en el sílabo para hoy: escribe uno o déjalo vacío.";
}

function formatDay(value) {
  if (!value) return "";
  // `value` llega como YYYY-MM-DD: se interpreta como fecha local, sin desfase de zona horaria.
  const [year, month, day] = String(value).split("-").map(Number);
  return new Intl.DateTimeFormat("es", { dateStyle: "medium" }).format(new Date(year, month - 1, day));
}

async function loadProposal() {
  if (!state.course) return;
  try {
    state.proposal = await api(`/courses/${state.course.id}/class-sessions/proposal`);
    elements.sessionTopic.value = state.proposal.suggested_topic || "";
  } catch {
    state.proposal = null;
  }
  renderSessionBox();
}

async function loadExposureTimeSettings() {
  if (!state.course) return;
  const courseId = state.course.id;
  elements.exposureSettingsStatus.textContent = "Cargando configuración...";
  try {
    const settings = await api(`/courses/${courseId}/exposure-time-settings`);
    if (state.course?.id !== courseId) return;
    state.exposureTimeSettings = settings;
    elements.exposureMinMinutes.value = settings.min_minutes;
    elements.exposureMaxMinutes.value = settings.max_minutes;
    elements.exposureMinScore.value = settings.min_score ?? 0;
    elements.exposureMaxScore.value = settings.max_score ?? 5;
    elements.exposureSettingsStatus.textContent =
      `Los tiempos y la escala de notas (${settings.min_score ?? 0} a ${settings.max_score ?? 5}) se aplicarán a las próximas presentaciones.`;
    updateExpoScoreLabels();
    updateSelectionControls();
  } catch (error) {
    if (state.course?.id === courseId) {
      state.exposureTimeSettings = null;
      elements.exposureSettingsStatus.textContent = error.message;
      updateSelectionControls();
    }
  }
}

async function loadCourse(courseId, { remember = true } = {}) {
  const id = Number(courseId);
  if (!Number.isInteger(id) || id <= 0) throw new Error("Escribe un ID de curso válido.");
  if (state.participationPending) {
    throw new Error("Guarda la participación pendiente antes de cargar otro curso.");
  }
  const course = await api(`/courses/${id}`);
  const [students, managementStudents, metrics] = await Promise.all([
    api(`/courses/${id}/students`),
    api(`/courses/${id}/students?include_inactive=true`),
    api(`/courses/${id}/fairness-metrics`).catch(() => null),
  ]);
  state.course = course;
  state.course = course;
  state.materials = [];
  elements.materialSession.value = "";
  renderCourseMaterials();
  state.exposureTimeSettings = null;
  if (course.cycle_id !== null && course.cycle_id !== undefined) {
    renderCycles(course.cycle_id);
  }
  state.students = students;
  state.groupPlans = [];
  state.excludedGroupKeys = new Set();
  state.activeGroupPlanId = null;
  state.groupPlanEditing = false;
  state.draftGroups = [];
  renderExpoPlanOptions();
  state.managementStudents = managementStudents;
  state.present = new Set();
  state.roundEligibleStudentIds = new Set(students.map((student) => Number(student.id)));
  state.lastSelectedStudentIds = new Set();
  state.replacementEnabled = true;
  state.session = null;
  state.sessionAttendanceSnapshot = new Set();
  state.proposal = null;
  state.metrics = metrics;
  state.participationPending = false;
  state.participationDecisionRunId = null;
  $("#metric-last-run").textContent = "—";
  elements.resultPanel.hidden = true;
  elements.importResult.hidden = true;
  elements.sessionTopic.value = "";
  if (remember) saveRecentCourse(course);
  renderCourse();
  loadProposal();
  loadExposureTimeSettings();
  loadGroupPlans();
  // Sprint 7: las actividades rápidas son por curso.
  if (typeof resetQuickActivities === "function") resetQuickActivities(true);
}

async function refreshCourse() {
  if (!state.course) return;
  const currentPresent = new Set(state.present);
  const currentRoundEligible = new Set(state.roundEligibleStudentIds);
  const knownStudentIds = new Set(state.students.map((student) => Number(student.id)));
  const [course, students, managementStudents, metrics] = await Promise.all([
    api(`/courses/${state.course.id}`),
    api(`/courses/${state.course.id}/students`),
    api(`/courses/${state.course.id}/students?include_inactive=true`),
    api(`/courses/${state.course.id}/fairness-metrics`),
  ]);
  state.students = students;
  state.managementStudents = managementStudents;
  state.roundEligibleStudentIds = new Set(students
    .filter((student) => currentRoundEligible.has(Number(student.id)) || !knownStudentIds.has(Number(student.id)))
    .map((student) => Number(student.id)));
  if (state.session) {
    await syncSession();
  } else {
    state.present = new Set(students.filter((student) => currentPresent.has(student.id)).map((student) => student.id));
  }
  renderSessionBox();
  renderStudents();
  renderManagementStudents();
  renderMetrics(metrics);
  if (state.activeGroupPlanId) {
    ensureDraftRosterCoverage();
    renderGroupEditor();
  }
}

// La asistencia de una sesión en curso vive en el servidor: se vuelve a leer de ahí.
async function syncSession() {
  const detail = await api(`/class-sessions/${state.session.id}`);
  state.session = detail;
  state.present = new Set(detail.attendance.filter((entry) => entry.present).map((entry) => entry.student_id));
}

async function saveAttendance(marks) {
  const detail = await api(`/class-sessions/${state.session.id}/attendance`, {
    method: "PUT",
    body: JSON.stringify({ attendance: marks.map(([student_id, present]) => ({ student_id, present })) }),
  });
  state.session = detail;
  state.present = new Set(detail.attendance.filter((entry) => entry.present).map((entry) => entry.student_id));
  renderSessionBox();
}

function setApiStatus(isOnline) {
  elements.apiDot.classList.toggle("online", isOnline);
  elements.apiDot.classList.toggle("offline", !isOnline);
  elements.apiStatus.textContent = isOnline ? "API conectada" : "API sin conexión";
}

async function checkApi() {
  try {
    const health = await api("/health");
    $("#api-docs-link").hidden = health?.docs !== true;   // solo existe en desarrollo
    setApiStatus(true);
  } catch {
    setApiStatus(false);
  }
}

function formatDate(value) {
  return new Intl.DateTimeFormat("es", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function formatDateOnly(value) {
  return new Intl.DateTimeFormat("es", { dateStyle: "medium" }).format(new Date(value));
}

function formatTime(value) {
  return new Intl.DateTimeFormat("es", { timeStyle: "short" }).format(new Date(value));
}

async function loadParticipationHistory() {
  if (!state.course) return;
  elements.participationHistoryEmpty.textContent = "Cargando historial…";
  elements.participationHistoryEmpty.hidden = false;
  try {
    const records = await api(`/courses/${state.course.id}/participations`);
    elements.participationHistoryBody.innerHTML = records.map((record) => `
      <tr>
        <td>${escapeHtml(record.external_ref)}</td>
        <td>${escapeHtml(record.display_name)}</td>
        <td class="participation-note">${escapeHtml(record.question || "—")}</td>
        <td>${Number(record.score).toLocaleString("es", { maximumFractionDigits: 2 })}</td>
        <td>${record.difficulty} de 5</td>
        <td><label class="participation-grade-visible">
          <input type="checkbox" data-participation-visibility="${record.id}" ${record.grade_visible ? "checked" : ""} ${record.voided ? "disabled" : ""} />
          <span>${record.voided ? "Anulada" : record.grade_visible ? "Publicada" : "Oculta"}</span>
        </label></td>
        <td class="participation-note">${commentCell("participation", record.id, record.comment)}</td>
        <td>${escapeHtml(formatDate(record.created_at))}</td>
        <td><span class="attendance-badge ${record.present ? "is-present" : "is-absent"}">${record.present ? "Presente" : "Ausente"}</span></td>
        <td><button class="button button-quiet" type="button" data-void-participation="${record.id}" data-voided="${record.voided}">
          ${record.voided ? "Restaurar" : "Anular"}
        </button></td>
      </tr>`).join("");
    elements.participationHistoryEmpty.hidden = records.length > 0;
    if (!records.length) elements.participationHistoryEmpty.textContent = "Todavía no hay participaciones registradas.";
  } catch (error) {
    elements.participationHistoryBody.innerHTML = "";
    elements.participationHistoryEmpty.textContent = error.message;
    elements.participationHistoryEmpty.hidden = false;
  }
  await loadExpositionHistory();
  await loadCourseReviewRequests();
  await loadCourseEvaluations();
}

// Edición posterior de comentarios (participación individual y exposición grupal).
function commentCell(kind, id, comment) {
  return `<div data-comment-cell="${kind}" data-id="${id}">
    <span>${escapeHtml(comment || "—")}</span>
    <button class="button button-quiet" type="button" data-comment-edit>Editar</button>
    <div hidden>
      <textarea class="field" rows="3" maxlength="1000" aria-label="Comentario">${escapeHtml(comment || "")}</textarea>
      <button class="button button-add" type="button" data-comment-save>Guardar</button>
      <button class="button button-quiet" type="button" data-comment-cancel>Cancelar</button>
    </div></div>`;
}

async function loadExpositionHistory() {
  const body = $("#exposition-history-body");
  const courseId = state.course.id;
  try {
    const items = await api(`/courses/${courseId}/group-expositions`);
    if (state.course?.id !== courseId) return;
    body.innerHTML = items.map((item) => `
      <tr><td>${escapeHtml(item.group_name)}</td><td>${item.group_score}</td>
        <td class="participation-note">${commentCell("exposition", item.id, item.comment)}</td>
        <td>${escapeHtml(formatDate(item.created_at))}</td></tr>`).join("")
      || '<tr><td colspan="4">Todavía no hay exposiciones registradas.</td></tr>';
  } catch (error) {
    body.innerHTML = `<tr><td colspan="4">${escapeHtml(error.message)}</td></tr>`;
  }
}

$("#participations-view").addEventListener("click", async (event) => {
  const cell = event.target.closest("[data-comment-cell]");
  const button = event.target.closest("button");
  if (!cell || !button || !state.course) return;
  const editor = cell.querySelector("div");
  const text = editor.querySelector("textarea");
  const toggle = (editing) => {
    editor.hidden = !editing;
    cell.querySelector("[data-comment-edit]").hidden = editing;
  };
  if (button.matches("[data-comment-edit]")) { toggle(true); text.focus(); return; }
  if (button.matches("[data-comment-cancel]")) { text.value = text.defaultValue; toggle(false); return; }
  const comment = text.value.trim() || null;
  const base = `/courses/${state.course.id}`;
  const id = Number(cell.dataset.id);
  setBusy(button, true, "Guardando…");
  try {
    if (cell.dataset.commentCell === "participation") {
      await api(`${base}/participations/${id}/comment`, { method: "PATCH", body: JSON.stringify({ comment }) });
    } else {
      // Se relee la exposición para no pisar notas corregidas en otra pestaña.
      const current = await api(`${base}/group-expositions/${id}`);
      await api(`${base}/group-expositions/${id}`, {
        method: "PUT",
        body: JSON.stringify({
          group_score: current.group_score,
          members: current.members.map(({ student_id, present, score, position }) => ({ student_id, present, score, position })),
          comment,
          duration_seconds: current.duration_seconds,
        }),
      });
    }
    cell.querySelector("span").textContent = comment || "—";
    text.defaultValue = text.value = comment || "";
    toggle(false);
    notify("Comentario actualizado.");
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

function ensureDraftRosterCoverage() {
  const activeIds = new Set(state.students.map((student) => Number(student.id)));
  state.draftGroups.forEach((group) => {
    group.student_ids = group.student_ids.filter((id) => activeIds.has(Number(id)));
  });
}

function getUnassignedStudents() {
  const assignedIds = new Set(state.draftGroups.flatMap((group) => group.student_ids.map(Number)));
  return state.students.filter((student) => !assignedIds.has(Number(student.id)));
}

function moveStudentToGroup(studentId, targetIndex) {
  const sourceIndex = state.draftGroups.findIndex((group) => group.student_ids.includes(studentId));
  const isUnassigned = getUnassignedStudents().some((student) => Number(student.id) === studentId);
  if (
    (sourceIndex < 0 && !isUnassigned)
    || targetIndex < -1
    || targetIndex >= state.draftGroups.length
  ) return false;
  if (sourceIndex === targetIndex) return true;
  if (sourceIndex >= 0) {
    state.draftGroups[sourceIndex].student_ids =
      state.draftGroups[sourceIndex].student_ids.filter((id) => Number(id) !== studentId);
  }
  if (targetIndex >= 0) state.draftGroups[targetIndex].student_ids.push(studentId);
  return true;
}

function groupPlanValidation() {
  const maxSize = Number(elements.groupMaxSize.value);
  if (!Number.isInteger(maxSize) || maxSize < 1 || maxSize > 1000) {
    return "El máximo por grupo debe ser entre 1 y 1000.";
  }
  if (!state.draftGroups.length || state.draftGroups.length > 100) {
    return "La propuesta debe tener entre 1 y 100 grupos.";
  }
  if (state.groupPlanEditing && !elements.groupPlanName.value.trim()) {
    return "Asigna un nombre a la propuesta.";
  }
  const names = state.draftGroups.map((group) => group.name.trim().toLocaleLowerCase());
  if (names.some((name) => !name) || new Set(names).size !== names.length) {
    return "Completa los nombres de los grupos sin repetirlos.";
  }
  const assignedIds = state.draftGroups.flatMap((group) => group.student_ids.map(Number));
  const activeIds = state.students.map((student) => Number(student.id));
  if (new Set(assignedIds).size !== assignedIds.length || assignedIds.some((id) => !activeIds.includes(id))) {
    return "Cada estudiante solo puede estar una vez y debe estar matriculado activamente.";
  }
  return "";
}

function renderGroupEditor() {
  const editable = state.groupPlanEditing;
  const studentsById = new Map(state.students.map((student) => [Number(student.id), student]));
  elements.groupEditor.innerHTML = state.draftGroups.map((group, groupIndex) => {
    const members = group.student_ids.map((studentId) => studentsById.get(Number(studentId))).filter(Boolean);
    const memberRows = members.length
      ? members.map((student) => `
          <div class="group-member-row" ${editable ? `draggable="true" data-group-drag="${student.id}"` : ""}>
            <span class="group-member-name">${escapeHtml(student.display_name)}<small>${escapeHtml(student.external_ref)}</small></span>
            ${editable ? `<select class="field" data-group-student="${student.id}" aria-label="Grupo de ${escapeHtml(student.display_name)}">
              <option value="-1">Sin grupo</option>
              ${state.draftGroups.map((option, optionIndex) => `
                <option value="${optionIndex}" ${optionIndex === groupIndex ? "selected" : ""}>${escapeHtml(option.name)}</option>
              `).join("")}
            </select>` : ""}
          </div>`).join("")
      : `<p class="group-empty">${editable
        ? "Sin estudiantes. Puedes asignarlos desde el carril sin grupo."
        : "Sin estudiantes."}</p>`;
    return `
      <section class="group-card" data-group-drop="${groupIndex}">
        <div class="group-card-heading">
          ${editable
            ? `<input class="field" type="text" maxlength="100" value="${escapeHtml(group.name)}" data-group-name="${groupIndex}" aria-label="Nombre del grupo ${groupIndex + 1}" />`
            : `<h3>${escapeHtml(group.name)}</h3>`}
          <span>${members.length} estudiante${members.length === 1 ? "" : "s"}</span>
          ${editable ? `<button class="icon-button group-remove-button" type="button" data-remove-group="${groupIndex}" aria-label="Eliminar ${escapeHtml(group.name)}" title="Eliminar grupo">
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              <path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m5 5v5m4-5v5" />
            </svg>
          </button>` : ""}
        </div>
        <div class="group-member-list">${memberRows}</div>
      </section>`;
  }).join("") + (state.activeGroupPlanId && getUnassignedStudents().length
    ? `<section class="group-card unassigned-group" data-group-drop="-1">
        <div class="group-card-heading">
          <h3>Alumnos sin grupo</h3>
          <span>${getUnassignedStudents().length} estudiante${getUnassignedStudents().length === 1 ? "" : "s"}</span>
        </div>
        <div class="group-member-list">${getUnassignedStudents().map((student) => `
          <div class="group-member-row" ${editable ? `draggable="true" data-group-drag="${student.id}"` : ""}>
            <span class="group-member-name">${escapeHtml(student.display_name)}<small>${escapeHtml(student.external_ref)}</small></span>
            ${editable ? `<select class="field" data-group-student="${student.id}" aria-label="Grupo de ${escapeHtml(student.display_name)}">
              <option value="-1" selected>Sin grupo</option>
              ${state.draftGroups.map((group, index) => `<option value="${index}">${escapeHtml(group.name)}</option>`).join("")}
            </select>` : ""}
          </div>`).join("")}</div>
      </section>`
    : "");
  const validation = (state.activeGroupPlanId || state.groupPlanDraft)
    ? groupPlanValidation()
    : "";
  const unassignedCount = getUnassignedStudents().length;
  elements.groupValidationMessage.textContent = validation
    || (state.activeGroupPlanId
      ? unassignedCount
        ? `${unassignedCount} estudiante${unassignedCount === 1 ? "" : "s"} sin grupo.`
        : "Todos los estudiantes activos tienen grupo."
      : state.course && state.students.length
        ? "Selecciona un método para comenzar."
        : "Matricula estudiantes activos para poder crear grupos.");
  elements.saveGroupPlanButton.hidden = !editable;
  elements.saveGroupPlanButton.disabled = !editable || !state.activeGroupPlanId || Boolean(validation);
  elements.saveGroupPlanButton.textContent = state.groupPlanDraft
    ? "Confirmar y guardar propuesta"
    : "Guardar cambios";
  elements.saveGroupPlanButton.disabled = !editable || Boolean(validation);
  elements.groupPlanName.disabled = !editable;
  elements.groupPlanNameField.hidden = !editable;
  elements.editGroupPlanButton.hidden = editable || !state.activeGroupPlanId;
  elements.editGroupPlanButton.disabled = !state.activeGroupPlanId;
  elements.cancelGroupEditsButton.hidden = !editable;
  elements.addGroupButton.hidden = !editable;
  elements.addGroupButton.disabled = !editable || state.draftGroups.length >= 100;
}

function showGroupSetup(mode = elements.groupMethodSelect.value) {
  const selectedMode = mode === "random" || mode === "teacher" ? mode : "";
  const hasActivePlan = Boolean(state.activeGroupPlanId || state.groupPlanDraft);
  elements.groupMethodSelect.value = selectedMode;
  elements.groupSetupMethod.hidden = hasActivePlan;
  elements.groupGenerationForm.hidden = hasActivePlan || selectedMode !== "random";
  if (elements.manualGroupSetup) {
    elements.manualGroupSetup.hidden = true;
  }
  if (elements.teacherGroupSetup) {
    elements.teacherGroupSetup.hidden = hasActivePlan || selectedMode !== "teacher";
  }
  if (selectedMode === "teacher" && !hasActivePlan) {
    startTeacherGroupAssignment();
  }
}

function startTeacherGroupAssignment() {
  state.activeGroupPlanId = null;
  state.groupPlanDraft = { teacher: true };
  state.groupPlanEditing = true;
  state.draftGroups = [];
  state.teacherGroupMode = "building";
  state.teacherCurrentGroup = { name: "Grupo 1", student_ids: [] };
  elements.teacherGroupSetup.hidden = false;
  elements.teacherGroupPlanName.value = "Asignación por docente";
  elements.groupEditor.hidden = true;
  document.querySelector(".group-editor-toolbar")?.setAttribute("hidden", "");
  document.querySelector(".group-plan-name-field")?.setAttribute("hidden", "");
  renderTeacherGroupWorkspace();
}

function teacherAssignedIds() {
  const ids = state.draftGroups.flatMap((group) => group.student_ids.map(Number));
  if (state.teacherCurrentGroup?.student_ids) {
    ids.push(...state.teacherCurrentGroup.student_ids.map(Number));
  }
  return new Set(ids);
}

function teacherUnassignedStudents() {
  const assigned = teacherAssignedIds();
  return state.students
    .filter((student) => !assigned.has(Number(student.id)))
    .slice()
    .sort((a, b) => (a.display_name || "").localeCompare(b.display_name || "", "es", {
      sensitivity: "base",
    }));
}

function renderTeacherGroupWorkspace() {
  if (!elements.teacherGroupWorkspace) return;
  const unassigned = teacherUnassignedStudents();
  if (state.teacherGroupMode === "complete") {
    renderTeacherCompleteDistribution();
    return;
  }
  if (state.teacherGroupMode === "modifying") {
    renderTeacherModifyDistribution();
    return;
  }

  const current = state.teacherCurrentGroup;
  const studentsById = new Map(state.students.map((student) => [Number(student.id), student]));
  const currentMembers = current.student_ids
    .map((id) => studentsById.get(Number(id)))
    .filter(Boolean);
  elements.teacherGroupWorkspace.innerHTML = `
    <div class="teacher-assignment-columns">
      <section class="teacher-student-panel">
        <div class="teacher-panel-heading">
          <h4>Estudiantes sin grupo</h4>
          <span>${unassigned.length}</span>
        </div>
        <div class="teacher-student-list">
          ${unassigned.length ? unassigned.map((student) => `
            <button class="teacher-student-row" type="button" data-teacher-add="${student.id}">
              <span><strong>${escapeHtml(student.display_name)}</strong><small>${escapeHtml(student.external_ref)}</small></span>
              <span aria-hidden="true">＋</span>
            </button>
          `).join("") : `<p class="group-empty">Todos los estudiantes ya tienen grupo o están en el grupo actual.</p>`}
        </div>
      </section>
      <section class="teacher-current-group">
        <div class="teacher-panel-heading">
          <input class="field" type="text" maxlength="100" value="${escapeHtml(current.name)}" data-teacher-current-name aria-label="Nombre del grupo actual" />
          <span>${currentMembers.length} estudiante${currentMembers.length === 1 ? "" : "s"}</span>
        </div>
        <div class="teacher-student-list">
          ${currentMembers.length ? currentMembers.map((student) => `
            <button class="teacher-student-row is-selected" type="button" data-teacher-remove="${student.id}">
              <span><strong>${escapeHtml(student.display_name)}</strong><small>${escapeHtml(student.external_ref)}</small></span>
              <span aria-hidden="true">Quitar</span>
            </button>
          `).join("") : `<p class="group-empty">Selecciona estudiantes del panel izquierdo.</p>`}
        </div>
        <button class="button button-run" id="register-teacher-group" type="button"
          ${current.student_ids.length ? "" : "disabled"}>Registrar grupo</button>
      </section>
    </div>
    ${state.draftGroups.length ? `
      <section class="teacher-assigned-panel">
        <div class="teacher-panel-heading"><h4>Estudiantes con grupo</h4><span>${state.draftGroups.length} grupo${state.draftGroups.length === 1 ? "" : "s"}</span></div>
        <div class="teacher-assigned-grid">
          ${state.draftGroups.map((group) => `
            <article class="teacher-assigned-card">
              <h5>${escapeHtml(group.name)}</h5>
              ${group.student_ids.map((id) => {
                const student = studentsById.get(Number(id));
                return student
                  ? `<div><strong>${escapeHtml(student.display_name)}</strong><small>${escapeHtml(student.external_ref)}</small></div>`
                  : "";
              }).join("")}
            </article>
          `).join("")}
        </div>
      </section>
    ` : ""}`;
}

function nextTeacherGroupName() {
  const names = new Set([
    ...state.draftGroups.map((group) => group.name.toLocaleLowerCase()),
    state.teacherCurrentGroup?.name?.toLocaleLowerCase(),
  ].filter(Boolean));
  let index = state.draftGroups.length + 1;
  while (names.has(`grupo ${index}`)) index += 1;
  return `Grupo ${index}`;
}

function registerTeacherGroup() {
  const name = state.teacherCurrentGroup.name.trim();
  if (!name) {
    notify("Asigna un nombre al grupo antes de registrarlo.", true);
    return;
  }
  if (!state.teacherCurrentGroup.student_ids.length) {
    notify("Selecciona al menos un estudiante para registrar el grupo.", true);
    return;
  }
  const names = [...state.draftGroups.map((group) => group.name), name];
  if (new Set(names.map((item) => item.toLocaleLowerCase())).size !== names.length) {
    notify("Los nombres de los grupos no se pueden repetir.", true);
    return;
  }
  state.draftGroups.push({
    name,
    student_ids: [...state.teacherCurrentGroup.student_ids],
  });
  state.teacherCurrentGroup = null;
  const unassigned = teacherUnassignedStudents();
  if (!unassigned.length) {
    state.teacherGroupMode = "complete";
  } else {
    state.teacherCurrentGroup = {
      name: nextTeacherGroupName(),
      student_ids: [],
    };
  }
  renderTeacherGroupWorkspace();
}

function renderTeacherCompleteDistribution() {
  const studentsById = new Map(state.students.map((student) => [Number(student.id), student]));
  elements.teacherGroupWorkspace.innerHTML = `
    <div class="teacher-complete-heading">
      <div><h4>Distribución final</h4><p class="form-note">Todos los estudiantes tienen grupo.</p></div>
    </div>
    <div class="teacher-assigned-grid">
      ${state.draftGroups.map((group) => `
        <article class="teacher-assigned-card">
          <h5>${escapeHtml(group.name)}</h5>
          ${group.student_ids.map((id) => {
            const student = studentsById.get(Number(id));
            return student
              ? `<div><strong>${escapeHtml(student.display_name)}</strong><small>${escapeHtml(student.external_ref)}</small></div>`
              : "";
          }).join("")}
        </article>
      `).join("")}
    </div>
    <div class="teacher-group-actions">
      <button class="button button-run" id="confirm-teacher-groups" type="button">Confirmar grupos</button>
      <button class="button button-quiet" id="modify-teacher-groups" type="button">Modificar grupos</button>
    </div>`;
}

function renderTeacherModifyDistribution() {
  const unassigned = teacherUnassignedStudents();
  elements.teacherGroupWorkspace.innerHTML = `
    <div class="teacher-complete-heading">
      <div><h4>Modificar distribución</h4><p class="form-note">Puedes mover estudiantes entre grupos o devolverlos a estudiantes sin grupo.</p></div>
    </div>
    <div class="teacher-assignment-columns">
      <section class="teacher-student-panel">
        <div class="teacher-panel-heading"><h4>Estudiantes sin grupo</h4><span>${unassigned.length}</span></div>
        <div class="teacher-student-list">${unassigned.map((student) => `
          <div class="teacher-student-row">
            <span><strong>${escapeHtml(student.display_name)}</strong><small>${escapeHtml(student.external_ref)}</small></span>
            <select class="field" data-teacher-move="${student.id}" aria-label="Asignar a ${escapeHtml(student.display_name)}">
              <option value="-1" selected>Sin grupo</option>
              ${state.draftGroups.map((group, index) => `<option value="${index}">${escapeHtml(group.name)}</option>`).join("")}
            </select>
          </div>`).join("") || `<p class="group-empty">No hay estudiantes sin grupo.</p>`}</div>
      </section>
      <section class="teacher-modify-groups">
        ${state.draftGroups.map((group, groupIndex) => `
          <article class="teacher-assigned-card">
            <input class="field" type="text" maxlength="100" value="${escapeHtml(group.name)}" data-teacher-group-name="${groupIndex}" aria-label="Nombre de ${escapeHtml(group.name)}" />
            ${group.student_ids.map((id) => {
              const student = state.students.find((item) => Number(item.id) === Number(id));
              return student ? `
                <div class="teacher-modify-member">
                  <span><strong>${escapeHtml(student.display_name)}</strong><small>${escapeHtml(student.external_ref)}</small></span>
                  <select class="field" data-teacher-move="${student.id}" aria-label="Mover a ${escapeHtml(student.display_name)}">
                    <option value="-1">Sin grupo</option>
                    ${state.draftGroups.map((option, index) => `<option value="${index}" ${index === groupIndex ? "selected" : ""}>${escapeHtml(option.name)}</option>`).join("")}
                  </select>
                </div>` : "";
            }).join("")}
          </article>
        `).join("")}
      </section>
    </div>
    <div class="teacher-group-actions">
      <button class="button button-run" id="confirm-teacher-groups" type="button">Confirmar grupos</button>
      <button class="button button-quiet" id="cancel-teacher-modify" type="button">Volver</button>
    </div>`;
}

async function confirmTeacherGroups() {
  if (!state.course) return;
  const names = state.draftGroups.map((group) => group.name.trim());
  if (!names.length || names.some((name) => !name)
    || new Set(names.map((name) => name.toLocaleLowerCase())).size !== names.length) {
    notify("Completa nombres únicos para todos los grupos.", true);
    return;
  }
  const assigned = state.draftGroups.flatMap((group) => group.student_ids.map(Number));
  if (new Set(assigned).size !== assigned.length) {
    notify("Cada estudiante solo puede pertenecer a un grupo.", true);
    return;
  }
  if (assigned.length !== state.students.length) {
    notify("Todos los estudiantes deben tener un grupo antes de confirmar.", true);
    return;
  }
  const maxGroupSize = Math.max(...state.draftGroups.map((group) => group.student_ids.length));
  try {
    const plan = await api(`/courses/${state.course.id}/group-plans/confirm`, {
      method: "POST",
      body: JSON.stringify({
        name: elements.teacherGroupPlanName.value.trim(),
        max_group_size: maxGroupSize,
        groups: state.draftGroups,
      }),
    });
    state.groupPlans = [plan, ...state.groupPlans.filter((item) => item.id !== plan.id)];
    state.activeGroupPlanId = plan.id;
    state.groupPlanDraft = null;
    state.groupPlanEditing = false;
    state.teacherGroupMode = null;
    state.teacherCurrentGroup = null;
    applyGroupPlan(plan);
    notify("Grupos confirmados y guardados.");
  } catch (error) {
    notify(error.message, true);
  }
}

function nextGroupName() {
  const names = new Set(state.draftGroups.map((group) => group.name.toLocaleLowerCase()));
  let index = 1;
  while (names.has(`grupo ${index}`)) index += 1;
  return `Grupo ${index}`;
}

function applyGroupPlan(plan) {
  state.activeGroupPlanId = plan?.id ?? null;
  state.groupPlanDraft = plan?.id ? null : plan;
  state.groupPlanEditing = Boolean(plan && !plan.id);
  showGroupSetup("");
  elements.deleteGroupPlanButton.disabled = !state.activeGroupPlanId;
  if (!plan) {
    state.draftGroups = [];
    elements.groupPlanName.value = "";
    renderGroupEditor();
    elements.groupEditorNote.textContent = state.groupPlans.length
      ? "Selecciona una propuesta guardada."
      : "Selecciona un método para crear tu primera propuesta.";
    return;
  }
  elements.groupPlanSelect.value = String(plan.id);
  state.groupMaxSize = plan.max_group_size;
  elements.groupMaxSize.value = String(plan.max_group_size);
  elements.groupPlanName.value = plan.name;
  state.draftGroups = plan.groups.map((group) => ({
    name: group.name,
    student_ids: group.student_ids.map(Number),
  }));
  ensureDraftRosterCoverage();
  elements.groupEditorNote.textContent = plan.id
    ? `Propuesta guardada el ${formatDate(plan.created_at)}.`
    : "Borrador sin guardar: edita la distribución y confírmala cuando estés conforme.";
  renderGroupEditor();
}

function renderGroupPlans() {
  const options = state.groupPlans.map((plan) =>
    `<option value="${plan.id}">${escapeHtml(plan.name)} · ${formatDate(plan.created_at)}</option>`,
  ).join("");
  elements.groupPlanSelect.innerHTML = options || '<option value="">Todavía no hay propuestas</option>';
  elements.groupPlanSelect.disabled = !state.groupPlans.length;
  showGroupSetup();
  elements.deleteGroupPlanButton.disabled = !state.activeGroupPlanId;
  elements.generateGroupsButton.disabled = !state.course || !state.students.length;
  elements.groupMethodSelect.disabled = !state.course || !state.students.length;
  if (elements.manualGroupCount) {
    elements.manualGroupCount.max = String(Math.min(100, state.students.length || 1));
    if (!Number(elements.manualGroupCount.value) || Number(elements.manualGroupCount.value) > state.students.length) {
      elements.manualGroupCount.value = String(Math.min(5, state.students.length || 1));
    }
  }
  if (typeof updateManualGroupSizePreview === "function" && elements.manualGroupCount) {
    updateManualGroupSizePreview();
  }
  if (state.activeGroupPlanId) elements.groupPlanSelect.value = String(state.activeGroupPlanId);
  renderGroupEditor();
}

async function loadGroupPlans() {
  if (!state.course) return;
  try {
    state.groupPlans = await api(`/courses/${state.course.id}/group-plans`);
    const selected = state.groupPlans.find((plan) => plan.id === state.activeGroupPlanId)
      || state.groupPlans[0]
      || null;
    renderGroupPlans();
    renderExpoPlanOptions();
    if (selected) {
      elements.groupPlanSelect.value = String(selected.id);
      applyGroupPlan(selected);
    } else {
      applyGroupPlan(null);
    }
  } catch (error) {
    elements.groupEditorNote.textContent = error.message;
    notify(`No se pudieron cargar las propuestas de grupos: ${error.message}`, true);
  }
}

async function createGroupPlan(mode, event) {
  if (event) event.preventDefault();
  if (!state.course) return;
  const maxGroupSize = Number(elements.groupMaxSize.value);
  if (mode === "random" && (!Number.isInteger(maxGroupSize) || maxGroupSize < 1 || maxGroupSize > 1000)) {
    notify("El máximo por grupo debe ser entre 1 y 1000.", true);
    return;
  }
  const manualGroupCount = Number(elements.manualGroupCount.value);
  if (mode === "manual" && (
    !Number.isInteger(manualGroupCount)
    || manualGroupCount < 1
    || manualGroupCount > Math.min(100, state.students.length)
  )) {
    notify(`Elige entre 1 y ${Math.min(100, state.students.length)} grupos.`, true);
    return;
  }
  const planName = mode === "manual"
    ? elements.manualGroupPlanName.value.trim()
    : elements.autoGroupPlanName.value.trim();
  const confirmation = mode === "manual"
    ? `Se preparará un borrador con ${manualGroupCount} grupos para que puedas editarlo. ¿Continuar?`
    : `Se generará un borrador aleatorio con máximo ${maxGroupSize} estudiantes por grupo para que puedas editarlo. ¿Continuar?`;
  if (!window.confirm(confirmation)) return;
  const button = mode === "manual"
    ? elements.prepareManualGroupsButton
    : elements.generateGroupsButton;
  setBusy(button, true, mode === "manual" ? "Creando..." : "Generando...");
  try {
    const suffix = mode === "manual" ? "/manual" : "";
    const payload = mode === "manual"
      ? {
          group_count: Number(elements.manualGroupCount.value),
          name: planName || null,
        }
      : {
          max_group_size: maxGroupSize,
          name: planName || null,
        };
    const plan = await api(`/courses/${state.course.id}/group-plans${suffix}`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.groupPlans = [plan, ...state.groupPlans.filter((item) => item.id !== plan.id)];
    renderGroupPlans();
    renderExpoPlanOptions();
    applyGroupPlan(plan);
    notify("Borrador generado. Puedes editarlo antes de confirmarlo.");
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
    renderGroupPlans();
  }
}

function generateGroupPlan(event) {
  return createGroupPlan("random", event);
}

function updateManualGroupSizePreview() {
  if (!elements.manualGroupCount || !elements.manualGroupSizePreview
    || !elements.prepareManualGroupsButton) return;
  const studentCount = state.students.length;
  const groupCount = Number(elements.manualGroupCount.value);
  if (!studentCount) {
    elements.manualGroupSizePreview.textContent = "Primero matricula estudiantes en este curso.";
    elements.prepareManualGroupsButton.disabled = true;
    return;
  }
  if (!Number.isInteger(groupCount) || groupCount < 1 || groupCount > Math.min(100, studentCount)) {
    elements.manualGroupSizePreview.textContent =
      `Elige entre 1 y ${Math.min(100, studentCount)} grupos para ${studentCount} estudiantes.`;
    elements.prepareManualGroupsButton.disabled = true;
    return;
  }
  const smallerGroups = Math.floor(studentCount / groupCount);
  const largerGroupCount = studentCount % groupCount;
  const smallerGroupCount = groupCount - largerGroupCount;
  const parts = [];
  if (largerGroupCount) {
    parts.push(`${largerGroupCount} grupo${largerGroupCount === 1 ? "" : "s"} de ${smallerGroups + 1}`);
  }
  if (smallerGroupCount) {
    parts.push(`${smallerGroupCount} grupo${smallerGroupCount === 1 ? "" : "s"} de ${smallerGroups}`);
  }
  elements.manualGroupSizePreview.textContent =
    `${studentCount} estudiantes en ${groupCount} grupos: ${parts.join(" y ")}.`;
  elements.prepareManualGroupsButton.disabled = false;
}

async function saveGroupPlan() {
  if (!state.course || !state.groupPlanEditing) return;
  const validation = groupPlanValidation();
  if (validation) {
    notify(validation, true);
    return;
  }
  const unassigned = getUnassignedStudents();
  const groupSizes = state.draftGroups.map((group) => group.student_ids.length);
  const unbalanced = Math.max(...groupSizes) - Math.min(...groupSizes) > 1;
  const details = [
    ...state.draftGroups.map((group) => `${group.name}: ${group.student_ids.length}`),
    ...(unassigned.length ? [`Alumnos sin grupo: ${unassigned.length}`] : []),
  ].join("\n");
  const notice = unbalanced ? "Los grupos tienen tamaños diferentes.\n" : "";
  const isDraft = Boolean(state.groupPlanDraft);
  if (!window.confirm(`${notice}${details}\n\n¿${isDraft ? "Confirmar y guardar" : "Guardar"} esta propuesta?`)) return;
  setBusy(elements.saveGroupPlanButton, true, "Guardando...");
  try {
    const plan = await api(
      isDraft
        ? `/courses/${state.course.id}/group-plans/confirm`
        : `/courses/${state.course.id}/group-plans/${state.activeGroupPlanId}`,
      {
        method: isDraft ? "POST" : "PUT",
        body: JSON.stringify({
          name: elements.groupPlanName.value.trim(),
          max_group_size: Number(elements.groupMaxSize.value),
          groups: state.draftGroups,
        }),
      },
    );
    state.groupPlans = [plan, ...state.groupPlans.filter((item) => item.id !== plan.id)];
    applyGroupPlan(plan);
    renderGroupPlans();
    renderExpoPlanOptions();
    notify(isDraft ? "Propuesta confirmada y guardada." : "Distribución de grupos guardada.");
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(elements.saveGroupPlanButton, false);
    renderGroupEditor();
  }
}

async function deleteGroupPlan() {
  if (!state.course || !state.activeGroupPlanId) return;
  const selected = state.groupPlans.find((plan) => plan.id === state.activeGroupPlanId);
  if (!window.confirm(`¿Eliminar la propuesta "${selected?.name || ""}"?`)) return;
  try {
    await api(`/courses/${state.course.id}/group-plans/${state.activeGroupPlanId}`, {
      method: "DELETE",
    });
    state.groupPlans = state.groupPlans.filter((plan) => plan.id !== state.activeGroupPlanId);
    applyGroupPlan(state.groupPlans[0] || null);
    renderGroupPlans();
    renderExpoPlanOptions();
    notify("Propuesta eliminada.");
  } catch (error) {
    notify(error.message, true);
  }
}

function startGroupPlanEditing() {
  if (!state.activeGroupPlanId || state.groupPlanEditing) return;
  state.groupPlanEditing = true;
  elements.groupEditorNote.textContent =
    "Modo de edición: reorganiza los estudiantes o incorpora a los que aparecen sin grupo.";
  renderGroupEditor();
}

function cancelGroupPlanEditing() {
  if (!state.groupPlanEditing) return;
  if (!window.confirm("¿Descartar los cambios que todavía no guardaste?")) return;
  if (state.groupPlanDraft) {
    applyGroupPlan(null);
    renderGroupPlans();
    notify("Borrador descartado.");
    return;
  }
  if (!state.activeGroupPlanId) return;
  const plan = state.groupPlans.find((item) => item.id === state.activeGroupPlanId);
  applyGroupPlan(plan || null);
}

async function openStudentHistory(studentId) {
  const student = state.students.find((item) => item.id === Number(studentId));
  if (!student) return;
  $("#dialog-student-name").textContent = student.display_name;
  $("#dialog-student-ref").textContent = `${student.external_ref} · ID ${student.id}`;
  $("#dialog-state").innerHTML = `<div class="state-stat"><span>ALPHA</span><strong>…</strong></div>
    <div class="state-stat"><span>BETA</span><strong>…</strong></div>
    <div class="state-stat"><span>PRESENTE</span><strong>…</strong></div>
    <div class="state-stat"><span>SELECCIONADO</span><strong>…</strong></div>`;
  $("#dialog-history").innerHTML = '<p class="history-none">Cargando historial…</p>';
  elements.dialog.showModal();
  try {
    const [studentState, history] = await Promise.all([
      api(`/students/${student.id}/state`),
      api(`/students/${student.id}/history?limit=50`),
    ]);
    $("#dialog-state").innerHTML = [
      ["ALPHA", studentState.alpha], ["BETA", studentState.beta],
      ["PRESENTE", studentState.n_present], ["SELECCIONADO", studentState.n_selected],
    ].map(([label, value]) => `<div class="state-stat"><span>${label}</span><strong>${Number(value).toFixed(Number.isInteger(Number(value)) ? 0 : 2)}</strong></div>`).join("");
    $("#dialog-history-count").textContent = `${history.length} ${history.length === 1 ? "evento" : "eventos"}`;
    $("#dialog-history").innerHTML = history.length ? history.map((event) => `
      <article class="history-event ${event.selected ? "selected" : ""}">
        <span class="history-event-dot" aria-hidden="true"></span>
        <div><strong>${event.selected ? "Seleccionado" : "Presente, no seleccionado"}</strong>
          <small>Alpha ${event.alpha_before} → ${event.alpha_after} · Beta ${event.beta_before} → ${event.beta_after}</small></div>
        <time>${escapeHtml(formatDate(event.created_at))}</time>
      </article>`).join("") : '<p class="history-none">Todavía no hay decisiones registradas.</p>';
  } catch (error) {
    $("#dialog-history").innerHTML = `<p class="history-none">${escapeHtml(error.message)}</p>`;
  }
}

function renderSelectionResult(result) {
  const names = new Map(state.students.map((student) => [student.id, student.display_name]));
  state.lastSelectedStudentIds = new Set(result.selected_student_ids.map(Number));
  state.replacementEnabled = true;
  $("#metric-last-run").textContent = `#${result.decision_run_id}`;
  $("#result-title").textContent = result.selected_student_ids.length
    ? `${result.selected_student_ids.length} seleccionado${result.selected_student_ids.length === 1 ? "" : "s"}`
    : "Sin estudiantes seleccionados";
  $("#result-meta").textContent = `Sesión #${result.class_session_id} · Decisión #${result.decision_run_id}`;
  $("#selected-list").innerHTML = result.selected_student_ids.map((id) => {
    const name = names.get(id) || `Estudiante ${id}`;
    const wasPresent = state.present.has(Number(id));
    return `<article class="participation-entry">
      <div class="selected-person"><span aria-hidden="true">✓</span>${escapeHtml(name)} <small>ID ${id}</small></div>
      <div class="participation-score-field">
        <label class="participation-score-label" for="participation-score-${id}">Nota (0 al 5)</label>
        <input class="field participation-score" id="participation-score-${id}" data-score-id="${id}" type="password"
          inputmode="decimal" autocomplete="new-password" maxlength="6" pattern="[0-9]+([.,][0-9]+)?"
          aria-label="Nota de ${escapeHtml(name)}, de 0 a 5" required />
      </div>
      <label class="participation-attendance" for="participation-present-${id}">
        <input id="participation-present-${id}" data-presence-id="${id}" type="checkbox" ${wasPresent ? "checked" : ""} />
        Presente
      </label>
      <label class="participation-extra-field" for="participation-difficulty-${id}">
        <span>Dificultad</span>
        <select class="field" id="participation-difficulty-${id}" data-difficulty-id="${id}">
          <option value="1">1 · Muy baja</option>
          <option value="2">2 · Baja</option>
          <option value="3" selected>3 · Media</option>
          <option value="4">4 · Alta</option>
          <option value="5">5 · Muy alta</option>
        </select>
      </label>
      <label class="participation-grade-visible" for="participation-visible-${id}">
        <input id="participation-visible-${id}" data-grade-visible-id="${id}" type="checkbox" />
        Mostrar nota al estudiante
      </label>
    </article>`;
  }).join("");
  const saveButton = $("#participation-save");
  state.participationDecisionRunId = result.decision_run_id;
  saveButton.hidden = result.selected_student_ids.length === 0;
  saveButton.textContent = "Guardar participaciones";
  saveButton.disabled = false;
  $("#participation-form").hidden = result.selected_student_ids.length === 0;
  state.participationPending = result.selected_student_ids.length > 0;
  updateSelectionControls();
  elements.resultPanel.hidden = false;
}

function roundEligibleStudents() {
  return state.students.filter((student) => state.roundEligibleStudentIds.has(Number(student.id)));
}

function updateReplacementStatusFromEligibility() {
  if (!state.lastSelectedStudentIds.size) return;
  state.replacementEnabled = [...state.lastSelectedStudentIds].every((studentId) =>
    state.roundEligibleStudentIds.has(studentId));
}

$("#replacement-toggle-button").addEventListener("click", () => {
  if (!state.lastSelectedStudentIds.size) return;
  const replacementEnabled = !state.replacementEnabled;
  state.lastSelectedStudentIds.forEach((studentId) => {
    if (replacementEnabled) state.roundEligibleStudentIds.add(studentId);
    else state.roundEligibleStudentIds.delete(studentId);
  });
  renderStudents();
});

/* ==========================================================================
   Bolillero: física 2D en <canvas>.
   - Las bolillas llevan el NÚMERO DE ORDEN del estudiante (orden alfabético
     por display_name, ver studentOrderMap); el nombre NO se dibuja.
   - Mientras se espera el resultado las bolillas "chocolatean": chorro de
     aire desde abajo, choques entre bolillas y contra las paredes.
   - Con el resultado, la bolilla elegida se destaca, baja hasta el orificio
     del piso y rueda por el canal hacia abajo a la derecha. Recién cuando
     termina de salir se invoca onDone y se muestra el nombre.
   ========================================================================== */
const BALL_W = 520;
const BALL_H = 330;
const BALL_BOX = { x: 14, y: 8, w: 400, h: 250, r: 14 };
const BALL_TUBE_X = 360;   // eje del tramo vertical del canal (bajo la caja)
const BALL_TUBE_Y = 296;   // eje del tramo horizontal
const BALL_TUBE_END = 504; // boca de salida (derecha)

function studentOrderMap() {
  const sorted = [...state.students].sort((a, b) =>
    String(a.display_name).trim().localeCompare(String(b.display_name).trim(), "es", { sensitivity: "base" }));
  return new Map(sorted.map((student, index) => [Number(student.id), index + 1]));
}

function createBallMachine(canvas, candidates, orderMap, reduceMotion) {
  const ctx = canvas.getContext("2d");
  const left = BALL_BOX.x + 8;
  const right = BALL_BOX.x + BALL_BOX.w - 8;
  const top = BALL_BOX.y + 8;
  const floor = BALL_BOX.y + BALL_BOX.h - 8;
  const count = Math.max(candidates.length, 1);
  const radius = Math.max(8, Math.min(20, Math.sqrt(0.3 * (right - left) * (floor - top) / (count * Math.PI))));
  const tubeW = Math.max(2 * radius + 8, 30);
  const floorLine = BALL_BOX.y + BALL_BOX.h;

  // Colocación inicial: apiladas en el fondo, como si acabaran de caer.
  const perRow = Math.max(1, Math.floor((right - left) / (2 * radius + 1)));
  const balls = candidates.map((student, index) => ({
    id: Number(student.id),
    num: orderMap.get(Number(student.id)) ?? index + 1,
    color: visualPalette[index % visualPalette.length],
    x: left + radius + (index % perRow) * (2 * radius + 1) + Math.random() * 1.5,
    y: floor - radius - Math.floor(index / perRow) * (2 * radius + 1),
    vx: 0, vy: 0, ghost: false, chosen: false, exit: null,
  }));

  let intensity = reduceMotion ? 0 : 1;
  let intensityTarget = intensity;
  let clock = 0;
  let last = 0;
  let raf = 0;
  let stopped = false;
  let gateOpen = false;
  let doneAt = null;
  let doneFired = false;
  let onDone = null;
  let stopAt = Infinity;

  function step(dt) {
    const gravity = 900;
    for (const b of balls) {
      if (b.ghost) continue;
      let ay = gravity;
      if (intensity > 0.01) {
        const depth = (b.y - top) / (floor - top);
        ay -= intensity * (1700 + 1500 * Math.random()) * Math.max(0, depth - 0.15);
        b.vx += intensity * (Math.sin(clock * 5 + b.y * 0.045) * 520 + (Math.random() - 0.5) * 1700) * dt;
        if (Math.random() < 0.012 * intensity) {
          b.vx += (Math.random() - 0.5) * 760;
          b.vy -= Math.random() * 420;
        }
      }
      b.vy += ay * dt;
      const damping = 1 - 0.4 * dt;
      b.vx *= damping; b.vy *= damping;
      const speed = Math.hypot(b.vx, b.vy);
      if (speed > 650) { b.vx *= 650 / speed; b.vy *= 650 / speed; }
      b.x += b.vx * dt; b.y += b.vy * dt;
      if (b.x < left + radius) { b.x = left + radius; b.vx = Math.abs(b.vx) * 0.85; }
      if (b.x > right - radius) { b.x = right - radius; b.vx = -Math.abs(b.vx) * 0.85; }
      if (b.y < top + radius) { b.y = top + radius; b.vy = Math.abs(b.vy) * 0.85; }
      if (b.y > floor - radius) { b.y = floor - radius; b.vy = -Math.abs(b.vy) * 0.55; }
    }
    const min = 2 * radius;
    for (let i = 0; i < balls.length; i += 1) {
      const a = balls[i];
      if (a.ghost) continue;
      for (let j = i + 1; j < balls.length; j += 1) {
        const c = balls[j];
        if (c.ghost) continue;
        const dx = c.x - a.x; const dy = c.y - a.y;
        const distSq = dx * dx + dy * dy;
        if (distSq >= min * min || distSq === 0) continue;
        const dist = Math.sqrt(distSq);
        const nx = dx / dist; const ny = dy / dist;
        const push = (min - dist) / 2;
        a.x -= nx * push; a.y -= ny * push; c.x += nx * push; c.y += ny * push;
        const rel = (c.vx - a.vx) * nx + (c.vy - a.vy) * ny;
        if (rel < 0) {
          const impulse = -(1 + 0.9) * rel / 2;
          a.vx -= impulse * nx; a.vy -= impulse * ny; c.vx += impulse * nx; c.vy += impulse * ny;
        }
      }
    }
  }

  // Recorrido de salida de una bolilla: del piso de la caja por el canal.
  function exitPath(slot) {
    const slotX = Math.max(BALL_TUBE_X + radius + 18, BALL_TUBE_END - radius - 4 - slot * (2 * radius + 3));
    return [
      { x: BALL_TUBE_X, y: floor - radius },
      { x: BALL_TUBE_X, y: BALL_TUBE_Y - 16 },
      { x: BALL_TUBE_X + 16, y: BALL_TUBE_Y },
      { x: slotX, y: BALL_TUBE_Y },
    ];
  }
  function along(path, u) {
    const lengths = [];
    let total = 0;
    for (let i = 1; i < path.length; i += 1) {
      const len = Math.hypot(path[i].x - path[i - 1].x, path[i].y - path[i - 1].y);
      lengths.push(len); total += len;
    }
    let dist = u * total;
    for (let i = 0; i < lengths.length; i += 1) {
      if (dist <= lengths[i] || i === lengths.length - 1) {
        const k = lengths[i] ? Math.min(1, dist / lengths[i]) : 1;
        return { x: path[i].x + (path[i + 1].x - path[i].x) * k, y: path[i].y + (path[i + 1].y - path[i].y) * k };
      }
      dist -= lengths[i];
    }
    return path[path.length - 1];
  }
  const easeInOut = (u) => (u < 0.5 ? 2 * u * u : 1 - ((-2 * u + 2) ** 2) / 2);

  const LIFT = 0.9;  // s: la elegida sube/baja hasta la boca del canal
  const ROLL = 1.3;  // s: rueda por el canal

  function updateExits() {
    for (const b of balls) {
      if (!b.exit) continue;
      const e = b.exit;
      const t = clock - e.start;
      if (t < 0) continue;
      if (!b.ghost) {
        b.ghost = true; b.chosen = true; e.from = { x: b.x, y: b.y }; gateOpen = true;
      }
      if (t < LIFT) {
        const k = easeInOut(t / LIFT);
        b.x = e.from.x + (e.path[0].x - e.from.x) * k;
        b.y = e.from.y + (e.path[0].y - e.from.y) * k;
        b.scale = 1 + 0.3 * Math.sin(Math.PI * k);
      } else if (t < LIFT + ROLL) {
        const u = (t - LIFT) / ROLL;
        const p = along(e.path, u * u * (3 - 2 * u));
        b.x = p.x; b.y = p.y; b.scale = 1;
      } else {
        const p = e.path[e.path.length - 1];
        b.x = p.x; b.y = p.y; b.scale = 1;
      }
    }
  }

  function fit() {
    const dpr = window.devicePixelRatio || 1;
    const width = Math.max(1, Math.round(canvas.clientWidth * dpr));
    if (canvas.width !== width) { canvas.width = width; canvas.height = Math.round(width * BALL_H / BALL_W); }
    const s = canvas.width / BALL_W;
    ctx.setTransform(s, 0, 0, s, 0, 0);
  }

  function roundRect(x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawTube() {
    ctx.save();
    ctx.lineJoin = "round"; ctx.lineCap = "butt";
    ctx.beginPath();
    ctx.moveTo(BALL_TUBE_X, floorLine);
    ctx.lineTo(BALL_TUBE_X, BALL_TUBE_Y - 16);
    ctx.lineTo(BALL_TUBE_X + 16, BALL_TUBE_Y);
    ctx.lineTo(BALL_TUBE_END, BALL_TUBE_Y);
    ctx.strokeStyle = "#17398a"; ctx.lineWidth = tubeW + 10; ctx.stroke();
    ctx.strokeStyle = "#d6e8fb"; ctx.lineWidth = tubeW; ctx.stroke();
    ctx.restore();
    // boca de salida
    ctx.fillStyle = "#17398a";
    roundRect(BALL_TUBE_END - 4, BALL_TUBE_Y - tubeW / 2 - 8, 11, tubeW + 16, 4);
    ctx.fill();
  }

  function drawBox() {
    const { x, y, w, h, r } = BALL_BOX;
    const glass = ctx.createLinearGradient(0, y, 0, y + h);
    glass.addColorStop(0, "rgba(255,255,255,.85)");
    glass.addColorStop(1, "rgba(173,208,247,.55)");
    roundRect(x, y, w, h, r);
    ctx.fillStyle = glass; ctx.fill();
    ctx.lineWidth = 4; ctx.strokeStyle = "#17398a"; ctx.stroke();
    if (gateOpen) { // orificio abierto en el piso
      ctx.fillStyle = "#d6e8fb";
      ctx.fillRect(BALL_TUBE_X - tubeW / 2, floorLine - 3, tubeW, 7);
    }
  }

  function drawBall(b) {
    const r = radius * (b.scale || 1);
    ctx.save();
    ctx.translate(b.x, b.y);
    ctx.fillStyle = "rgba(13,37,87,.16)";
    ctx.beginPath(); ctx.ellipse(1.5, r * 0.92, r * 0.85, r * 0.28, 0, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2);
    ctx.fillStyle = b.color; ctx.fill();
    const shade = ctx.createRadialGradient(-r * 0.35, -r * 0.4, r * 0.05, 0, 0, r);
    shade.addColorStop(0, "rgba(255,255,255,.7)");
    shade.addColorStop(0.5, "rgba(255,255,255,0)");
    shade.addColorStop(1, "rgba(0,20,70,.3)");
    ctx.fillStyle = shade; ctx.fill();
    if (b.chosen) {
      ctx.shadowColor = "#e66e55"; ctx.shadowBlur = 12;
      ctx.lineWidth = 3; ctx.strokeStyle = "#e66e55";
      ctx.beginPath(); ctx.arc(0, 0, r + 2.5, 0, Math.PI * 2); ctx.stroke();
      ctx.shadowBlur = 0;
    }
    ctx.fillStyle = "#fff";
    ctx.beginPath(); ctx.arc(0, 0, r * 0.62, 0, Math.PI * 2); ctx.fill();
    const text = String(b.num);
    const size = r * (text.length === 1 ? 0.98 : text.length === 2 ? 0.8 : 0.62);
    ctx.fillStyle = "#0d2557";
    ctx.font = `700 ${size}px "DM Sans", "Trebuchet MS", sans-serif`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(text, 0, size * 0.04);
    ctx.restore();
  }

  function draw() {
    fit();
    ctx.clearRect(0, 0, BALL_W, BALL_H);
    drawTube();
    drawBox();
    for (const b of balls) if (!b.ghost) drawBall(b);
    ctx.save(); // brillo del vidrio
    roundRect(BALL_BOX.x, BALL_BOX.y, BALL_BOX.w, BALL_BOX.h, BALL_BOX.r); ctx.clip();
    ctx.fillStyle = "rgba(255,255,255,.14)";
    ctx.beginPath(); ctx.moveTo(BALL_BOX.x + 40, BALL_BOX.y); ctx.lineTo(BALL_BOX.x + 110, BALL_BOX.y);
    ctx.lineTo(BALL_BOX.x + 40, BALL_BOX.y + BALL_BOX.h); ctx.lineTo(BALL_BOX.x - 30, BALL_BOX.y + BALL_BOX.h); ctx.fill();
    ctx.restore();
    for (const b of balls) if (b.ghost) drawBall(b);
  }

  function frame(now) {
    if (stopped) return;
    const dt = Math.min(0.033, last ? (now - last) / 1000 : 0.016);
    last = now; clock += dt;
    intensity += (intensityTarget - intensity) * Math.min(1, dt * 4);
    step(dt / 2); step(dt / 2);
    updateExits();
    draw();
    if (doneAt !== null && !doneFired && clock >= doneAt) { doneFired = true; if (onDone) onDone(); }
    if (clock > stopAt) return; // ya terminó: se deja el último cuadro
    raf = requestAnimationFrame(frame);
  }

  // Con "reducir movimiento": se asientan sin animar y se dibuja una vez.
  if (reduceMotion) { for (let i = 0; i < 240; i += 1) step(1 / 120); draw(); } else { raf = requestAnimationFrame(frame); }

  return {
    release(ids, done) {
      onDone = done;
      const chosen = ids.map((id) => balls.find((b) => b.id === Number(id))).filter(Boolean);
      if (reduceMotion) {
        chosen.forEach((b, slot) => {
          const path = exitPath(slot); const p = path[path.length - 1];
          b.ghost = true; b.chosen = true; b.x = p.x; b.y = p.y; b.scale = 1;
        });
        gateOpen = chosen.length > 0; draw(); done(); return;
      }
      intensityTarget = 0.35;          // baja el aire: se calma el chocolateo
      const settle = clock + 0.9;
      chosen.forEach((b, slot) => { b.exit = { start: settle + slot * 0.95, path: exitPath(slot), from: null }; });
      const lastStart = settle + Math.max(0, chosen.length - 1) * 0.95;
      doneAt = chosen.length ? lastStart + LIFT + ROLL + 0.6 : clock + 0.8;
      stopAt = doneAt + 3;
      if (chosen.length) setTimeout(() => { if (!stopped) intensityTarget = 0.15; }, 900);
      setTimeout(() => { if (!stopped) intensityTarget = 0; }, (doneAt - clock) * 1000);
    },
    stop() { stopped = true; cancelAnimationFrame(raf); },
  };
}

function stopBallMachine() {
  if (state.ballMachine) { state.ballMachine.stop(); state.ballMachine = null; }
}

function rouletteLabelName(displayName) {
  const names = String(displayName || "").trim().split(/\s+/).filter(Boolean);
  if (names.length <= 2) return names.join(" ");
  return `${names[0]} ${names[names.length - 2]}`;
}

function roulettePoint(angleDegrees, radius) {
  const angle = angleDegrees * Math.PI / 180;
  return {
    x: 300 + Math.cos(angle) * radius,
    y: 300 + Math.sin(angle) * radius,
  };
}

function renderRouletteWheel(candidates) {
  const wheel = $("#roulette-wheel");
  const count = candidates.length;
  const radius = 292;
  const labelRadius = radius * 0.67;
  wheel.setAttribute(
    "aria-label",
    `Ruleta con ${count} estudiante${count === 1 ? "" : "s"} elegible${count === 1 ? "" : "s"}.`
  );
  wheel.innerHTML = candidates.map((student, index) => {
    const slice = 360 / count;
    const startAngle = -90 + index * slice;
    const endAngle = startAngle + slice;
    const middleAngle = startAngle + slice / 2;
    const start = roulettePoint(startAngle, radius);
    const end = roulettePoint(endAngle, radius);
    const label = roulettePoint(middleAngle, labelRadius);
    let labelRotation = middleAngle;
    if (labelRotation > 90 && labelRotation < 270) labelRotation -= 180;
    const labelName = rouletteLabelName(student.display_name);
    const words = labelName.split(/\s+/);
    const availableWidth = Math.max(14, 2 * labelRadius * Math.sin(Math.PI / count) * 0.78);
    const longestLine = Math.max(...words.map((word) => word.length), 1);
    const fontSize = Math.max(5, Math.min(17, availableWidth / (longestLine * 0.62)));
    const textMarkup = words.length > 1
      ? `<tspan x="0" dy="-0.12em">${escapeHtml(words[0])}</tspan><tspan x="0" dy="1.12em">${escapeHtml(words[1])}</tspan>`
      : `<tspan x="0">${escapeHtml(words[0] || "")}</tspan>`;
    const sector = count === 1
      ? `<circle cx="300" cy="300" r="${radius}" fill="${visualPalette[index % visualPalette.length]}" />`
      : `<path d="M 300 300 L ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${radius} ${radius} 0 ${slice > 180 ? 1 : 0} 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)} Z" fill="${visualPalette[index % visualPalette.length]}" />`;
    return `<g class="roulette-name" data-student-index="${index}" role="listitem" aria-label="${escapeHtml(student.display_name)}">
      ${sector}
      <g transform="translate(${label.x.toFixed(2)} ${label.y.toFixed(2)}) rotate(${labelRotation.toFixed(2)})">
        <text text-anchor="middle" dominant-baseline="middle" style="font-size:${fontSize.toFixed(1)}px">${textMarkup}</text>
      </g>
      <title>${escapeHtml(student.display_name)}</title>
    </g>`;
  }).join("");
}

function prepareSelectionStage(candidates = roundEligibleStudents(), orderMap = null) {
  const mode = document.querySelector('input[name="selection-visual"]:checked').value;
  const isGroup = state.stageFlow?.kind === "group";
  $("#stage-status").textContent = "SELECCIÓN EN CURSO";
  $("#stage-heading").textContent = isGroup
    ? (mode === "roulette" ? "La ruleta elige al grupo expositor" : "Las bolillas eligen al grupo expositor")
    : (mode === "roulette" ? "La ruleta está en marcha" : "Las bolillas se están mezclando");
  $("#stage-footnote").textContent = isGroup
    ? "Cada grupo tiene la misma probabilidad de salir."
    : "El resultado se calcula con el método seleccionado.";
  $("#stage-result").hidden = true;
  $("#expo-panel").hidden = true;
  stopExpoTimer();
  $("#stage-pick-form").hidden = true;
  elements.selectionStage.querySelector(".selection-stage-frame").classList.remove("has-pick");
  elements.stageClose.hidden = true;
  $("#stage-done").hidden = true;
  $("#roulette-visual").hidden = mode !== "roulette";
  $("#balls-visual").hidden = mode !== "balls";
  if (!elements.selectionStage.open) elements.selectionStage.showModal();
  $("#roulette-hub-label").textContent = "EN JUEGO";
  $("#roulette-winner").textContent = "Ruleta";
  const wheel = $("#roulette-wheel");
  wheel.classList.remove("spinning");
  wheel.style.transition = "none";
  wheel.style.transform = "rotate(0deg)";
  renderRouletteWheel(candidates);
  stopBallMachine();
  if (mode === "balls") {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const ballOrderMap = orderMap || (isGroup
      ? new Map(candidates.map((item) => [Number(item.id), Number(item.id)]))
      : studentOrderMap());
    state.ballMachine = createBallMachine($("#ball-canvas"), candidates, ballOrderMap, reduce);
  }
  $("#ball-count").textContent = `${candidates.length} ${candidates.length === 1 ? "BOLILLA" : "BOLILLAS"}`;
  $("#ball-machine-footer").textContent = "Mezclando participantes";
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const startedAt = performance.now();
  let index = 0;
  const advanceAnimation = () => {
    const elapsed = performance.now() - startedAt;
    const progress = Math.min(1, elapsed / selectionAnimationDuration);
    const easedProgress = progress ** 2.5;
    const activeIndex = index % candidates.length;
    if (!reduceMotion) {
      if (mode === "roulette") {
        wheel.classList.add("spinning");
        wheel.style.setProperty("--spin-duration", `${0.3 + easedProgress * 1.5}s`);
        wheel.querySelectorAll(".roulette-name").forEach((name, nameIndex) => {
          name.classList.toggle("active", nameIndex === activeIndex);
        });
      }
    }
    index += 1;
    if (elapsed >= selectionAnimationDuration) {
      wheel.classList.remove("spinning");
      $("#ball-machine").classList.remove("mixing");
      $("#stage-status").textContent = "CONFIRMANDO RESULTADO";
      $("#stage-footnote").textContent = "La selección está terminando.";
      state.visualTimer = null;
      return;
    }
    const nextDelay = 55 + easedProgress * 850;
    state.visualTimer = setTimeout(advanceAnimation, Math.min(nextDelay, selectionAnimationDuration - elapsed));
  };
  advanceAnimation();
  return { mode, candidates, startedAt };
}

function finishSelectionStage(result, stage, error = null) {
  clearTimeout(state.visualTimer);
  state.visualTimer = null;
  const wheel = $("#roulette-wheel");
  wheel.classList.remove("spinning");
  wheel.style.transition = "transform 850ms cubic-bezier(.16,.75,.24,1)";
  $("#ball-machine").classList.remove("mixing");
  const revealResult = () => {
    $("#stage-result").hidden = false;
    $("#stage-done").hidden = false;
    elements.stageClose.hidden = false;
  };
  if (error) {
    stopBallMachine();
    revealResult();
    $("#roulette-visual").hidden = true;
    $("#balls-visual").hidden = true;
    $("#stage-status").textContent = "NO SE PUDO COMPLETAR";
    $("#stage-heading").textContent = "No hubo resultado";
    $("#stage-winners").innerHTML = `<p class="stage-error">${escapeHtml(error.message)}</p>`;
    $("#stage-result-meta").textContent = "La selección no quedó registrada.";
    $("#stage-footnote").textContent = "Cierra esta ventana e inténtalo de nuevo.";
    return;
  }
  const isGroup = state.stageFlow?.kind === "group";
  const names = new Map((isGroup ? stage.candidates : state.students)
    .map((item) => [Number(item.id), item.display_name]));
  const memberCount = (id) => stage.candidates.find((item) => Number(item.id) === Number(id))?.members?.length ?? 0;
  const winners = result.selected_student_ids.map((id) => ({ id, name: names.get(Number(id)) || `Estudiante ${id}` }));
  $("#roulette-visual").hidden = stage.mode !== "roulette";
  $("#balls-visual").hidden = stage.mode !== "balls";
  // Texto final con el/los nombres. En la ruleta sale de inmediato; en el
  // bolillero solo después de que la bolilla termina de salir por el canal.
  const showFinalText = () => {
    $("#stage-status").textContent = isGroup ? "GRUPO ELEGIDO" : "DECISIÓN REGISTRADA";
    $("#stage-heading").textContent = winners.length
      ? (isGroup ? "¡Ya tenemos grupo expositor!" : "¡Ya tenemos resultado!")
      : "Ronda completada";
    $("#stage-winners").innerHTML = winners.length
      ? winners.map((student, index) => `<div class="stage-winner" style="animation-delay:${index * 90}ms"><span>${String(index + 1).padStart(2, "0")}</span><strong>${escapeHtml(student.name)}</strong><small>${isGroup ? `${memberCount(student.id)} integrante${memberCount(student.id) === 1 ? "" : "s"}` : `ID ${student.id}`}</small></div>`).join("")
      : '<p class="stage-empty-result">No hubo estudiantes seleccionados.</p>';
    if (isGroup) {
      $("#stage-result-meta").textContent = "Grupo expositor elegido al azar.";
      showGroupExposition(stage.candidates.find((item) => Number(item.id) === Number(winners[0]?.id)));
      return;
    }
    $("#stage-result-meta").textContent = `Sesión #${result.class_session_id} · Decisión #${result.decision_run_id}`;
    $("#stage-footnote").textContent = "La selección quedó registrada. Completa los datos o quita al estudiante.";
    showStagePick(result, winners);
  };
  if (stage.mode === "roulette") {
    revealResult();
    const winnerIndex = stage.candidates.findIndex((student) => Number(student.id) === Number(winners[0]?.id));
    const targetAngle = winnerIndex < 0 ? 0 : 360 - (360 * (winnerIndex + 0.5)) / stage.candidates.length;
    wheel.style.transform = `rotate(${targetAngle + 1440}deg)`;
    $("#roulette-hub-label").textContent = winners.length ? "RESULTADO" : "FINALIZADO";
    $("#roulette-winner").textContent = winners.length === 1 ? winners[0].name : winners.length ? `${winners.length} ganadores` : "Sin selección";
    wheel.querySelectorAll(".roulette-name").forEach((name) => {
      const candidate = stage.candidates[Number(name.dataset.studentIndex)];
      const selected = winners.some((winner) => Number(winner.id) === Number(candidate.id));
      name.classList.toggle("active", selected);
      name.classList.toggle("not-selected", !selected);
    });
    showFinalText();
    return;
  }
  const orderMap = isGroup
    ? new Map(stage.candidates.map((item) => [Number(item.id), Number(item.id)]))
    : studentOrderMap();
  const numbers = winners.map((winner) => String(orderMap.get(Number(winner.id)) ?? "?").padStart(2, "0"));
  $("#stage-status").textContent = winners.length ? "SALE LA BOLILLA" : "CONFIRMANDO RESULTADO";
  $("#stage-heading").textContent = winners.length ? "Saliendo la bolilla elegida" : "Ronda completada";
  $("#stage-footnote").textContent = "El nombre aparece cuando la bolilla termina de salir.";
  $("#ball-machine-footer").textContent = winners.length ? `Bolilla n.º ${numbers.join(", ")} en camino` : "No hubo bolillas seleccionadas";
  const finish = () => {
    $("#ball-count").textContent = `${winners.length} ${winners.length === 1 ? "SELECCIONADA" : "SELECCIONADAS"}`;
    $("#ball-machine-footer").textContent = winners.length ? `Bolilla seleccionada: n.º ${numbers.join(", ")}` : "No hubo bolillas seleccionadas";
    showFinalText();
    revealResult();
  };
  if (state.ballMachine) state.ballMachine.release(winners.map((winner) => Number(winner.id)), finish);
  else finish();
}

function closeSelectionStage() {
  if (elements.selectionStage.open) elements.selectionStage.close();
}

elements.selectionStage.addEventListener("close", stopBallMachine);

elements.loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const username = $("#login-username").value.trim();
  const password = $("#login-password").value;
  elements.loginError.hidden = true;
  setBusy(elements.loginSubmit, true, "Ingresando...");
  try {
    const user = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    $("#login-password").value = "";
    if (user.must_change_password) showPasswordChange();
    else await loadAuthenticatedData(user);
  } catch (error) {
    elements.loginError.textContent = error.message;
    elements.loginError.hidden = false;
  } finally {
    setBusy(elements.loginSubmit, false);
  }
});

elements.passwordChangeForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const newPassword = $("#new-password").value;
  if (newPassword !== $("#confirm-new-password").value) {
    elements.passwordChangeError.textContent = "Las contraseñas no coinciden.";
    elements.passwordChangeError.hidden = false;
    return;
  }
  elements.passwordChangeError.hidden = true;
  setBusy(elements.passwordChangeSubmit, true, "Guardando...");
  try {
    const user = await api("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ new_password: newPassword }),
    });
    elements.passwordChangeForm.reset();
    await loadAuthenticatedData(user);
  } catch (error) {
    elements.passwordChangeError.textContent = error.message;
    elements.passwordChangeError.hidden = false;
  } finally {
    setBusy(elements.passwordChangeSubmit, false);
  }
});

$("#logout-button").addEventListener("click", async () => {
  try {
    await api("/auth/logout", { method: "POST" });
  } catch (error) {
    showLogin(`Se cerró esta vista, pero no se pudo confirmar el cierre en el servidor: ${error.message}`);
    return;
  }
  showLogin();
});

$("#create-course-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (state.participationPending) {
    notify("Guarda la participación pendiente antes de crear otro curso.", true);
    return;
  }
  const form = event.currentTarget;
  const button = form.querySelector("button[type=submit]");
  const name = $("#course-name").value.trim();
  const code = $("#course-code").value.trim();
  const cycleId = Number(elements.courseCreationCycle.value) || null;
  if (!name || !code || !cycleId) return;
  setBusy(button, true, "Creando...");
  try {
    // HU-C4: el curso se registra con código y nombre dentro de un ciclo; si
    // lo crea un docente, queda asignado a él.
    const course = await api("/courses", {
      method: "POST",
      body: JSON.stringify({ name, code, cycle_id: cycleId }),
    });
    await loadCourse(course.id);
    $("#course-name").value = "";
    $("#course-code").value = "";
    setAppView("enrollment");
    notify(`Curso “${course.name}” creado.`);
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

$("#course-creation-list").addEventListener("click", async (event) => {
  const editButton = event.target.closest("[data-course-edit]");
  const cancelButton = event.target.closest("[data-course-cancel]");
  const toggleButton = event.target.closest("[data-course-toggle]");
  const deleteButton = event.target.closest("[data-course-delete]");
  if (editButton) {
    state.editingCourseId = Number(editButton.dataset.courseEdit);
    renderCourseCreation();
    document.querySelector(`[data-course-edit-form="${state.editingCourseId}"] input[name=code]`)?.focus();
    return;
  }
  if (cancelButton) {
    state.editingCourseId = null;
    renderCourseCreation();
    return;
  }
  if (toggleButton) {
    const course = state.availableCourses.find((item) => item.id === Number(toggleButton.dataset.courseToggle));
    if (!course) return;
    const enable = course.enabled === false;
    if (!enable && !window.confirm(
      `¿Deshabilitar el curso “${course.name}”? Se conserva su histórico, pero no admitirá sesiones ni actividades nuevas.`,
    )) return;
    setBusy(toggleButton, true, enable ? "Habilitando..." : "Deshabilitando...");
    try {
      const updated = await api(`/courses/${course.id}`, {
        method: "PATCH",
        body: JSON.stringify({ enabled: enable }),
      });
      replaceAvailableCourse(updated);
      notify(`Curso “${updated.name}” ${enable ? "habilitado" : "deshabilitado"}.`);
    } catch (error) {
      notify(error.message, true);
      setBusy(toggleButton, false);
    }
    return;
  }
  if (deleteButton) {
    const course = state.availableCourses.find((item) => item.id === Number(deleteButton.dataset.courseDelete));
    if (!course || !window.confirm(`¿Eliminar definitivamente el curso “${course.name}”?`)) return;
    setBusy(deleteButton, true, "Eliminando...");
    try {
      await api(`/courses/${course.id}`, { method: "DELETE" });
      state.availableCourses = state.availableCourses.filter((item) => item.id !== course.id);
      localStorage.setItem(
        "aula-recent-courses",
        JSON.stringify(readRecentCourses().filter((item) => item.id !== course.id)),
      );
      if (state.course?.id === course.id) clearCourseSelection();
      renderRecentCourses();
      renderCourseCreation();
      notify(`Curso “${course.name}” eliminado.`);
    } catch (error) {
      notify(error.message, true);
      setBusy(deleteButton, false);
    }
  }
});

$("#course-creation-list").addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-course-edit-form]");
  if (!form) return;
  event.preventDefault();
  const courseId = Number(form.dataset.courseEditForm);
  const button = form.querySelector("button[type=submit]");
  setBusy(button, true, "Guardando...");
  try {
    const updated = await api(`/courses/${courseId}`, {
      method: "PATCH",
      body: JSON.stringify({
        code: form.elements.code.value.trim(),
        name: form.elements.name.value.trim(),
      }),
    });
    state.editingCourseId = null;
    replaceAvailableCourse(updated);
    notify(`Curso “${updated.name}” actualizado.`);
  } catch (error) {
    notify(error.message, true);
    setBusy(button, false);
  }
});

$("#create-cycle-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button[type=submit]");
  const name = $("#cycle-name").value.trim();
  const startsOn = $("#cycle-starts-on").value;
  const endsOn = $("#cycle-ends-on").value;
  // HU-C2: el ciclo se registra en la especialidad elegida en la selección
  // encadenada universidad → facultad → especialidad.
  const specialtyId = Number($("#cycle-specialty").value) || null;
  if (!specialtyId) {
    notify("Selecciona la universidad, la facultad y la especialidad del ciclo.", true);
    return;
  }
  if (!name || !startsOn) return;
  if (endsOn && endsOn < startsOn) {
    notify("La fecha de fin no puede ser anterior a la fecha de inicio.", true);
    return;
  }
  setBusy(button, true, "Creando...");
  try {
    const cycle = await api("/cycles", {
      method: "POST",
      body: JSON.stringify({
        name, starts_on: startsOn, ends_on: endsOn || null, specialty_id: specialtyId,
      }),
    });
    state.cycles = [...state.cycles, cycle];
    renderCycles(cycle.id);
    $("#cycle-name").value = "";
    $("#cycle-starts-on").value = "";
    $("#cycle-ends-on").value = "";
    notify(`Ciclo “${cycle.name}” creado con inicio el ${startsOn}.`);
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

function replaceCycle(updated) {
  state.cycles = state.cycles.map((cycle) => cycle.id === updated.id ? updated : cycle);
}

$("#cycle-list").addEventListener("click", async (event) => {
  const editButton = event.target.closest("[data-cycle-edit]");
  const cancelButton = event.target.closest("[data-cycle-cancel]");
  const toggleButton = event.target.closest("[data-cycle-toggle]");
  const deleteButton = event.target.closest("[data-cycle-delete]");
  if (editButton) {
    state.editingCycleId = Number(editButton.dataset.cycleEdit);
    renderCycles(state.activeCycleId);
    document.querySelector(`[data-cycle-edit-form="${state.editingCycleId}"] input[name=name]`)?.focus();
    return;
  }
  if (cancelButton) {
    state.editingCycleId = null;
    renderCycles(state.activeCycleId);
    return;
  }
  if (toggleButton) {
    const cycleId = Number(toggleButton.dataset.cycleToggle);
    const cycle = state.cycles.find((item) => item.id === cycleId);
    if (!cycle) return;
    const enable = cycle.enabled === false;
    if (!enable && !window.confirm(
      `¿Deshabilitar el ciclo “${cycle.name}”? Se conserva su histórico, pero no admitirá cursos nuevos.`,
    )) return;
    setBusy(toggleButton, true, enable ? "Habilitando..." : "Deshabilitando...");
    try {
      const updated = await api(`/cycles/${cycleId}`, {
        method: "PATCH",
        body: JSON.stringify({ enabled: enable }),
      });
      replaceCycle(updated);
      renderCycles(state.activeCycleId);
      notify(`Ciclo “${updated.name}” ${enable ? "habilitado" : "deshabilitado"}.`);
    } catch (error) {
      notify(error.message, true);
      setBusy(toggleButton, false);
    }
    return;
  }
  if (deleteButton) {
    const cycleId = Number(deleteButton.dataset.cycleDelete);
    const cycle = state.cycles.find((item) => item.id === cycleId);
    if (!cycle || !window.confirm(`¿Eliminar definitivamente el ciclo “${cycle.name}”?`)) return;
    setBusy(deleteButton, true, "Eliminando...");
    try {
      await api(`/cycles/${cycleId}`, { method: "DELETE" });
      state.cycles = state.cycles.filter((item) => item.id !== cycleId);
      if (state.activeCycleId === cycleId) state.activeCycleId = null;
      renderCycles(state.activeCycleId);
      notify(`Ciclo “${cycle.name}” eliminado.`);
    } catch (error) {
      notify(error.message, true);
      setBusy(deleteButton, false);
    }
  }
});

$("#cycle-list").addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-cycle-edit-form]");
  if (!form) return;
  event.preventDefault();
  const cycleId = Number(form.dataset.cycleEditForm);
  const name = form.elements.name.value.trim();
  const startsOn = form.elements.starts_on.value;
  const endsOn = form.elements.ends_on.value;
  if (!name || !startsOn) {
    notify("El ciclo necesita un nombre y una fecha de inicio.", true);
    return;
  }
  if (endsOn && endsOn < startsOn) {
    notify("La fecha de fin no puede ser anterior a la fecha de inicio.", true);
    return;
  }
  const button = form.querySelector("button[type=submit]");
  const specialtyId = Number(form.elements.specialty?.value) || null;
  const current = state.cycles.find((item) => item.id === cycleId);
  const changes = { name, starts_on: startsOn, ends_on: endsOn || null };
  if (specialtyId && specialtyId !== current?.specialty_id) changes.specialty_id = specialtyId;
  setBusy(button, true, "Guardando...");
  try {
    const updated = await api(`/cycles/${cycleId}`, {
      method: "PATCH",
      body: JSON.stringify(changes),
    });
    replaceCycle(updated);
    state.editingCycleId = null;
    renderCycles(state.activeCycleId);
    notify(`Ciclo “${updated.name}” actualizado.`);
  } catch (error) {
    notify(error.message, true);
    setBusy(button, false);
  }
});

elements.studentAccountForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("#create-student-account-submit");
  const payload = {
    username: $("#account-student-code").value.trim(),
    full_name: $("#account-student-name").value.trim(),
    email: $("#account-student-email").value.trim(),
  };
  setBusy(button, true, "Registrando...");
  try {
    const created = await api("/admin/students", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    const { temporary_password, ...account } = created;
    state.studentAccounts = [...state.studentAccounts, account];
    renderStudentAccounts();
    elements.studentAccountForm.reset();
    showTemporaryPassword(
      temporary_password,
      `Contraseña inicial de ${account.full_name}. Deberá cambiarla al ingresar.`,
      account.username,
    );
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

elements.studentAccountList.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-reset-student-account]");
  if (!button) return;
  const student = state.studentAccounts.find(
    (item) => item.id === Number(button.dataset.resetStudentAccount),
  );
  if (!student || !window.confirm(`¿Generar una nueva contraseña temporal para ${student.full_name}?`)) return;
  setBusy(button, true, "Generando...");
  try {
    const result = await api(`/admin/students/${student.id}/reset-password`, { method: "POST" });
    showTemporaryPassword(
      result.temporary_password,
      `Contraseña temporal de ${student.full_name}. Comparte el acceso por un canal privado.`,
      student.username,
    );
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

elements.importResult.addEventListener("click", async (event) => {
  if (!event.target.closest("#copy-import-passwords")) return;
  const accounts = [...elements.importResult.querySelectorAll(".import-account-credentials li")]
    .map((item) => item.textContent.trim())
    .join("\n");
  try {
    if (!navigator.clipboard?.writeText) throw new Error("El portapapeles no está disponible.");
    await navigator.clipboard.writeText(accounts);
    notify("Accesos temporales copiados.");
  } catch {
    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(elements.importResult.querySelector(".import-account-credentials"));
    selection.removeAllRanges();
    selection.addRange(range);
    notify("No se pudo copiar automáticamente. Los accesos quedaron seleccionados.", true);
  }
});

elements.activeCycle.addEventListener("change", () => {
  const nextCycleId = Number(elements.activeCycle.value) || null;
  if (state.participationPending) {
    notify("Guarda la participación pendiente antes de cambiar el ciclo.", true);
    renderCycles(state.activeCycleId);
    return;
  }
  state.activeCycleId = nextCycleId;
  if (state.activeCycleId) localStorage.setItem("aula-active-cycle", String(state.activeCycleId));
  if (state.course && state.course.cycle_id !== state.activeCycleId) {
    clearCourseSelection();
  }
  renderCycles(state.activeCycleId);
});

elements.courseCreationCycle.addEventListener("change", () => {
  const hasCycle = Boolean(Number(elements.courseCreationCycle.value));
  $("#create-course-form button[type=submit]").disabled = !hasCycle;
  $("#course-cycle-hint").hidden = hasCycle;
  renderCourseCreation();
});

elements.dailyCycle.addEventListener("change", () => {
  const nextCycleId = Number(elements.dailyCycle.value) || null;
  if (state.participationPending) {
    notify("Guarda la participación pendiente antes de cambiar el ciclo.", true);
    renderWorkCourseSelectors();
    return;
  }
  state.activeCycleId = nextCycleId;
  if (state.activeCycleId) localStorage.setItem("aula-active-cycle", String(state.activeCycleId));
  if (state.course && state.course.cycle_id !== state.activeCycleId) {
    clearCourseSelection();
  }
  renderCycles(state.activeCycleId);
});

async function selectCourseFromPicker(courseId) {
  if (!courseId) {
    if (state.participationPending) {
      notify("Guarda la participación pendiente antes de cambiar el curso.", true);
      renderWorkCourseSelectors();
      return;
    }
    if (state.course) clearCourseSelection();
    return;
  }
  try {
    await loadCourse(courseId);
  } catch (error) {
    renderWorkCourseSelectors();
    notify(error.message, true);
  }
}

elements.dailyCourse.addEventListener("change", () => {
  selectCourseFromPicker(elements.dailyCourse.value);
});
elements.enrollmentCourse.addEventListener("change", () => {
  selectCourseFromPicker(elements.enrollmentCourse.value);
});

elements.assignmentTeacher.addEventListener("change", renderTeacherAssignments);
$("#create-teacher-course-search").addEventListener("input", (event) => {
  filterCourseOptions(event.currentTarget, elements.createTeacherCourseList);
});
$("#assignment-course-search").addEventListener("input", (event) => {
  filterCourseOptions(event.currentTarget, elements.assignmentCourseList);
});
elements.registerTeacherButton.addEventListener("click", () => {
  state.editingTeacherId = null;
  elements.createTeacherForm.reset();
  elements.teacherRegistrationCourseFields.hidden = false;
  $("#create-teacher-form h3").textContent = "Registrar docente";
  $("#create-teacher-submit").textContent = "Registrar docente";
  $("#create-teacher-form > .form-note").textContent =
    "Completa DNI, apellidos, nombres y correo. Asignar cursos es opcional.";
  elements.teacherManagementHome.hidden = true;
  elements.registerTeacherButton.hidden = true;
  elements.createTeacherForm.hidden = false;
  $("#teacher-dni").focus();
});
elements.cancelTeacherRegistration.addEventListener("click", () => {
  elements.createTeacherForm.reset();
  state.editingTeacherId = null;
  elements.teacherRegistrationCourseFields.hidden = false;
  $("#create-teacher-course-search").value = "";
  filterCourseOptions($("#create-teacher-course-search"), elements.createTeacherCourseList);
  showTeacherManagementHome();
});
elements.assignmentCourseList.addEventListener("change", () => {
  elements.saveAssignmentsButton.disabled = !elements.assignmentTeacher.value;
});
elements.createTeacherForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const isEditing = state.editingTeacherId !== null;
  // HU-C4: el docente registra sus cursos, así que asignarlos aquí es opcional.
  const courseIds = isEditing ? [] : [...elements.createTeacherCourseList.querySelectorAll("input:checked")]
    .map((checkbox) => Number(checkbox.value));
  setBusy(elements.createTeacherSubmit, true, "Registrando...");
  try {
    // HU-A8: apellidos y nombres por separado. HU-A4: sin usuario explícito,
    // el usuario es el DNI; la contraseña temporal la genera el servidor.
    const payload = {
      last_names: $("#teacher-last-names").value.trim(),
      first_names: $("#teacher-first-names").value.trim(),
      dni: $("#teacher-dni").value.trim(),
      username: $("#teacher-username").value.trim() || null,
      phone_number: $("#teacher-phone").value.trim() || null,
      email: $("#teacher-email").value.trim(),
    };
    const teacher = await api(
      isEditing ? `/admin/teachers/${state.editingTeacherId}` : "/admin/teachers",
      {
      method: isEditing ? "PUT" : "POST",
      body: JSON.stringify(isEditing ? payload : { ...payload, course_ids: courseIds }),
    });
    const { temporary_password: temporaryPassword, ...teacherDetails } = teacher;
    state.teachers = isEditing
      ? state.teachers.map((item) => item.id === teacherDetails.id ? teacherDetails : item)
      : [...state.teachers, teacherDetails];
    elements.createTeacherForm.reset();
    state.editingTeacherId = null;
    elements.teacherRegistrationCourseFields.hidden = false;
    $("#create-teacher-course-search").value = "";
    renderTeacherAssignments();
    showTeacherManagementHome();
    if (temporaryPassword) {
      showTemporaryPassword(
        temporaryPassword,
        `Cuenta creada para ${teacher.full_name}. Usuario: ${teacher.username}. Entrega la contraseña temporal de forma privada; vence y deberá cambiarla al ingresar.`,
        teacher.username,
      );
    } else {
      notify(`Datos de ${teacher.full_name} actualizados.`);
    }
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(elements.createTeacherSubmit, false);
    renderTeacherAssignments();
  }
});

elements.teacherDirectoryList.addEventListener("click", async (event) => {
  const editButton = event.target.closest("[data-edit-teacher]");
  if (editButton) {
    const teacher = state.teachers.find((item) => item.id === Number(editButton.dataset.editTeacher));
    if (!teacher) return;
    state.editingTeacherId = teacher.id;
    // Cuentas anteriores a HU-A8 solo tienen el nombre completo: se propone
    // como "nombres" para que el Administrador lo separe.
    $("#teacher-last-names").value = teacher.last_names || "";
    $("#teacher-first-names").value = teacher.first_names || (teacher.last_names ? "" : teacher.full_name);
    $("#teacher-dni").value = teacher.dni || "";
    $("#teacher-username").value = teacher.username;
    $("#teacher-phone").value = teacher.phone_number || "";
    $("#teacher-email").value = teacher.email || "";
    elements.teacherRegistrationCourseFields.hidden = true;
    $("#create-teacher-form h3").textContent = "Modificar datos del docente";
    $("#create-teacher-form > .form-note").textContent =
      "Actualiza sus datos de identificación y contacto. Sus cursos y su historial se conservarán.";
    $("#create-teacher-submit").textContent = "Guardar modificaciones";
    elements.createTeacherSubmit.disabled = false;
    elements.teacherManagementHome.hidden = true;
    elements.registerTeacherButton.hidden = true;
    elements.createTeacherForm.hidden = false;
    $("#teacher-last-names").focus();
    return;
  }
  const toggleButton = event.target.closest("[data-toggle-teacher]");
  if (toggleButton) {
    const teacher = state.teachers.find((item) => item.id === Number(toggleButton.dataset.toggleTeacher));
    if (!teacher) return;
    const nextActive = toggleButton.dataset.nextActive === "true";
    const prompt = nextActive
      ? `¿Habilitar nuevamente a ${teacher.full_name}?`
      : `¿Deshabilitar a ${teacher.full_name}? Se conservarán sus datos, cursos e historial.`;
    if (!window.confirm(prompt)) return;
    setBusy(toggleButton, true, nextActive ? "Habilitando..." : "Deshabilitando...");
    try {
      const updated = await api(`/admin/teachers/${teacher.id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ active: nextActive }),
      });
      state.teachers = state.teachers.map((item) => item.id === updated.id ? updated : item);
      renderTeacherAssignments();
      notify(nextActive ? "Docente habilitado." : "Docente deshabilitado. Sus datos históricos se conservaron.");
    } catch (error) {
      notify(error.message, true);
    } finally {
      setBusy(toggleButton, false);
      renderTeacherAssignments();
    }
    return;
  }
  const button = event.target.closest("[data-reset-teacher]");
  if (!button) return;
  const teacher = state.teachers.find((item) => item.id === Number(button.dataset.resetTeacher));
  if (!teacher) return;
  if (!window.confirm(`Se generará una nueva contraseña temporal para ${teacher.full_name}. La contraseña actual dejará de funcionar y se mostrará una sola vez. ¿Continuar?`)) return;
  setBusy(button, true, "Generando...");
  try {
    const result = await api(`/admin/teachers/${teacher.id}/reset-password`, { method: "POST" });
    showTemporaryPassword(
      result.temporary_password,
      `Contraseña temporal nueva para ${teacher.full_name} (${teacher.username}).`,
    );
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

elements.saveAssignmentsButton.addEventListener("click", async () => {
  const teacherId = Number(elements.assignmentTeacher.value);
  if (!teacherId) return;
  const courseIds = [...elements.assignmentCourseList.querySelectorAll("input:checked")]
    .map((checkbox) => Number(checkbox.value));
  setBusy(elements.saveAssignmentsButton, true, "Guardando...");
  try {
    const teacher = await api(`/admin/teachers/${teacherId}/courses`, {
      method: "PUT",
      body: JSON.stringify({ course_ids: courseIds }),
    });
    state.teachers = state.teachers.map((item) => item.id === teacher.id ? teacher : item);
    renderTeacherAssignments();
    notify(`Cursos asignados a ${teacher.full_name}.`);
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(elements.saveAssignmentsButton, false);
    elements.saveAssignmentsButton.disabled = !elements.assignmentTeacher.value;
  }
});

$("#load-course-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await loadCourse(elements.courseIdInput.value);
    notify(`Curso #${state.course.id} cargado.`);
  } catch (error) {
    notify(error.message, true);
  }
});

elements.recentCourses.addEventListener("change", async () => {
  if (!elements.recentCourses.value) return;
  try {
    await loadCourse(elements.recentCourses.value);
  } catch (error) {
    notify(error.message, true);
  }
});

$("#enroll-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.course) return;
  const form = event.currentTarget;
  const button = form.querySelector("button[type=submit]");
  const payload = {
    external_ref: $("#student-ref").value.trim(),
    display_name: $("#student-name").value.trim(),
    phone_number: $("#student-phone").value.trim() || null,
    email: $("#student-email").value.trim() || null,
  };
  setBusy(button, true, "Guardando...");
  try {
    const student = await api(`/courses/${state.course.id}/students`, { method: "POST", body: JSON.stringify(payload) });
    await refreshCourse();
    form.reset();
    if (student.temporary_password) {
      showTemporaryPassword(
        student.temporary_password,
        `Contraseña inicial de ${student.display_name}. Deberá cambiarla al ingresar.`,
        student.account_username,
      );
    } else {
      notify(`${student.display_name} quedó matriculado con el usuario ${student.account_username}.`);
    }
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

elements.studentList.addEventListener("change", async (event) => {
  const groupInput = event.target.closest("[data-round-group]");
  if (groupInput) {
    const plan = selectedExpoPlan();
    const group = plan?.groups[Number(groupInput.dataset.roundGroup)];
    if (!plan || !group) return;
    const key = groupSelectionKey(plan, group);
    if (groupInput.checked) state.excludedGroupKeys.delete(key);
    else state.excludedGroupKeys.add(key);
    renderStudents();
    return;
  }
  const roundInput = event.target.closest("[data-round-id]");
  if (!roundInput) return;
  const id = Number(roundInput.dataset.roundId);
  if (state.session) {
    roundInput.disabled = true;
    try {
      await saveAttendance([[id, roundInput.checked]]);
    } catch (error) {
      notify(error.message, true);
      renderStudents();
      return;
    }
  } else if (roundInput.checked) {
    state.present.add(id);
  } else {
    state.present.delete(id);
  }
  if (roundInput.checked) state.roundEligibleStudentIds.add(id);
  else state.roundEligibleStudentIds.delete(id);
  updateReplacementStatusFromEligibility();
  renderStudents();
});

elements.startRound.addEventListener("click", () => {
  state.roundEligibleStudentIds = new Set(state.students.map((student) => Number(student.id)));
  updateReplacementStatusFromEligibility();
  renderStudents();
});

document.addEventListener("input", (event) => {
  const input = event.target.closest("[data-score-id], [data-expo-score]");
  if (!input) return;
  const normalized = input.value.replace(",", ".");
  const validFormat = /^\d*(?:\.\d*)?$/.test(normalized);
  const maxScore = input.hasAttribute("data-score-id")
    ? 5
    : Number(state.exposureTimeSettings?.max_score ?? 5);
  const validRange = normalized === "" || Number(normalized) <= maxScore;
  if (!validFormat || !validRange) {
    input.value = input.dataset.lastValid || "";
    return;
  }
  input.dataset.lastValid = input.value;
});

elements.toggleAll.addEventListener("click", async () => {
  if (selectedTarget() === "group") {
    const plan = selectedExpoPlan();
    if (!plan) return;
    const allIncluded = plan.groups.every((group) =>
      !state.excludedGroupKeys.has(groupSelectionKey(plan, group)));
    plan.groups.forEach((group) => {
      const key = groupSelectionKey(plan, group);
      if (allIncluded) state.excludedGroupKeys.add(key);
      else state.excludedGroupKeys.delete(key);
    });
    renderStudents();
    return;
  }
  const allPresent = state.students.length > 0 && state.present.size === state.students.length;
  const nextPresent = !allPresent;
  if (state.session) {
    try {
      await saveAttendance(state.students.map((student) => [student.id, nextPresent]));
    } catch (error) {
      notify(error.message, true);
      return;
    }
  } else {
    state.present = nextPresent
      ? new Set(state.students.map((student) => Number(student.id)))
      : new Set();
  }
  state.roundEligibleStudentIds = nextPresent
    ? new Set(state.students.map((student) => Number(student.id)))
    : new Set();
  updateReplacementStatusFromEligibility();
  renderStudents();
});

elements.methodSelect.addEventListener("change", updateMethodFields);
$("#slots-input").addEventListener("change", updateSelectionControls);

/* ==========================================================================
   Flujo continuo dentro del menú de la ruleta/bolillero.
   Cada giro elige UN estudiante (k = 1). El docente completa pregunta, nota y
   comentario en el mismo menú, o lo quita; luego se elige otro al azar hasta
   que pulse "Salir". Los ya atendidos (guardados o quitados) no se repiten
   dentro de esta tanda. Todos los giros reutilizan la misma sesión de clase.
   ========================================================================== */
function stageCandidates() {
  const flow = state.stageFlow;
  return roundEligibleStudents().filter((student) => !flow.excluded.has(Number(student.id)));
}

async function runStageSpin() {
  const flow = state.stageFlow;
  const candidates = stageCandidates();
  if (!state.course || !candidates.length) return;
  const payload = {
    k: 1,
    method: elements.methodSelect.value,
    present_student_ids: candidates.map((student) => Number(student.id)),
  };
  if (flow.classSessionId) {
    payload.class_session_id = flow.classSessionId;
  } else if (state.session) {
    // Se envía el subconjunto elegible; la asistencia de la sesión no se modifica.
    payload.class_session_id = state.session.id;
  } else {
    const sessionLabel = $("#session-label").value.trim();
    if (sessionLabel) payload.session_label = sessionLabel;
  }
  if (payload.method === "weighted_softmax") payload.method_params = { tau: Number($("#tau-input").value) };
  // REN-06: la misma clave hasta recibir respuesta. Si la red falla y se
  // reintenta, el servidor devuelve la selección ya hecha en vez de otra.
  flow.requestId = flow.requestId || `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  payload.request_id = flow.requestId;
  const stage = prepareSelectionStage(candidates);
  try {
    const result = await api(`/courses/${state.course.id}/sessions/select`, {
      method: "POST", body: JSON.stringify(payload),
    });
    flow.requestId = null;
    flow.classSessionId = result.class_session_id;
    $("#metric-last-run").textContent = `#${result.decision_run_id}`;
    const remainingAnimation = Math.max(0, selectionAnimationDuration - (performance.now() - stage.startedAt));
    if (remainingAnimation) await new Promise((resolve) => setTimeout(resolve, remainingAnimation));
    finishSelectionStage(result, stage);
  } catch (error) {
    finishSelectionStage(null, stage, error);
    notify(error.message, true);
  }
}

function showStagePick(result, winners) {
  const flow = state.stageFlow;
  const form = $("#stage-pick-form");
  const winner = winners[0];
  if (!flow || !winner) { form.hidden = true; return; }
  flow.pick = { decisionRunId: result.decision_run_id, studentId: Number(winner.id) };
  form.reset();
  $("#stage-score").dataset.lastValid = "";
  $("#stage-present").checked = state.present.has(Number(winner.id));
  elements.selectionStage.querySelector(".selection-stage-frame").classList.add("has-pick");
  form.hidden = false;
  $("#stage-footnote").textContent =
    `Guardados: ${flow.saved} · Quitados: ${flow.removed} · Quedan ${Math.max(0, stageCandidates().length - 1)} por elegir.`;
  $("#stage-score").focus({ preventScroll: true });
  form.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

async function advanceStage() {
  const flow = state.stageFlow;
  flow.pick = null;
  $("#stage-pick-form").hidden = true;
  if (!stageCandidates().length) {
    $("#stage-status").textContent = "RONDA COMPLETADA";
    $("#stage-heading").textContent = "Ya no quedan estudiantes por elegir";
    $("#stage-winners").innerHTML = "";
    $("#stage-result-meta").textContent = `Guardados: ${flow.saved} · Quitados: ${flow.removed}`;
    $("#stage-footnote").textContent = "Pulsa Salir para volver a la pantalla principal.";
    return;
  }
  await runStageSpin();
}

function requestStageExit() {
  const flow = state.stageFlow;
  if (flow?.pick && !window.confirm("El estudiante elegido aún no tiene su participación guardada. ¿Salir sin guardarla?")) return;
  if (flow?.kind === "group" && expoTimerInProgress()
    && !window.confirm("El cronómetro de la exposición sigue en marcha. ¿Salir?")) return;
  if (flow?.kind === "group" && expoGradesUnsaved()
    && !window.confirm("Las notas de este grupo tienen cambios sin guardar. ¿Salir sin guardarlas?")) return;
  closeSelectionStage();
}

$("#selection-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (selectedTarget() === "group") {
    setBusy(elements.runButton, true, "Seleccionando...");
    try {
      await startGroupStage();
    } catch (error) {
      notify(error.message, true);
    } finally {
      setBusy(elements.runButton, false);
    }
    return;
  }
  if (!state.course || !roundEligibleStudents().length) return;
  state.stageFlow = { classSessionId: null, excluded: new Set(), pick: null, saved: 0, removed: 0, busy: false };
  setBusy(elements.runButton, true, "Seleccionando...");
  try {
    await runStageSpin();
  } finally {
    setBusy(elements.runButton, false);
  }
});

function selectedTarget() {
  return document.querySelector('input[name="selection-target"]:checked')?.value || "student";
}

function selectedExpoPlan() {
  return state.groupPlans.find((plan) => plan.id === Number($("#expo-plan-select").value)) || null;
}

function groupSelectionKey(plan, group) {
  return `${plan.id}:${group.name}`;
}

function expoGroupCandidates(plan = selectedExpoPlan()) {
  if (!plan) return [];
  const names = new Map(state.students.map((student) => [Number(student.id), student.display_name]));
  return plan.groups.map((group, index) => {
    const key = groupSelectionKey(plan, group);
    const roster = group.student_ids.map(Number).filter((id) => names.has(id));
    const toMember = (id) => ({ id, name: names.get(id) });
    return {
      id: index + 1,
      selectionKey: key,
      display_name: group.name,
      members: roster.filter((id) => state.roundEligibleStudentIds.has(id)).map(toMember),
      // Integrantes del grupo no marcados para esta ronda: no exponen ni entran
      // al sorteo de orden, pero sí aparecen en la tabla de notas (como ausentes).
      absentMembers: roster.filter((id) => !state.roundEligibleStudentIds.has(id)).map(toMember),
    };
  }).filter((candidate) =>
    candidate.members.length && !state.excludedGroupKeys.has(candidate.selectionKey));
}

function groupStageCandidates() {
  const flow = state.stageFlow;
  return expoGroupCandidates(flow.plan).filter((candidate) => !flow.excluded.has(Number(candidate.id)));
}

function renderExpoPlanOptions() {
  const select = $("#expo-plan-select");
  const previous = select.value;
  const savedPlans = state.groupPlans.filter((plan) => Number.isInteger(plan.id));
  select.innerHTML = savedPlans.length
    ? savedPlans.map((plan) =>
        `<option value="${plan.id}">${escapeHtml(plan.name)}</option>`).join("")
    : '<option value="">Sin propuestas guardadas</option>';
  if (savedPlans.some((plan) => String(plan.id) === previous)) select.value = previous;
  else if (savedPlans.length) select.value = String(savedPlans[0].id);
  select.disabled = !savedPlans.length;
  renderStudents();
  loadSelectedExpositions();
}

function secureRandomInt(maxExclusive) {
  const limit = Math.floor(0x100000000 / maxExclusive) * maxExclusive;
  const buffer = new Uint32Array(1);
  do {
    crypto.getRandomValues(buffer);
  } while (buffer[0] >= limit);
  return buffer[0] % maxExclusive;
}

function secureShuffle(items) {
  const copy = [...items];
  for (let index = copy.length - 1; index > 0; index -= 1) {
    const other = secureRandomInt(index + 1);
    [copy[index], copy[other]] = [copy[other], copy[index]];
  }
  return copy;
}

async function startGroupStage() {
  const plan = selectedExpoPlan();
  if (!state.course || !plan) {
    notify("Selecciona una propuesta de grupos guardada.", true);
    return;
  }
  const settings = state.exposureTimeSettings;
  if (!settings) {
    notify("No se pudieron cargar los tiempos de exposición de este curso.", true);
    return;
  }
  const minMs = Number(settings.min_minutes) * 60000;
  const maxMs = Number(settings.max_minutes) * 60000;
  if (!Number.isFinite(minMs) || !Number.isFinite(maxMs) || minMs < 60000
    || maxMs < minMs || maxMs > 240 * 60000) {
    notify("Configura tiempos de exposición válidos antes de iniciar.", true);
    return;
  }
  if (!expoGroupCandidates(plan).length) {
    notify("Marca un grupo que tenga integrantes presentes para poder seleccionarlo.", true);
    return;
  }
  state.stageFlow = {
    kind: "group",
    plan,
    excluded: new Set(),
    shuffleOrder: $("#expo-shuffle-order").checked,
    order: [],
    minMs,
    maxMs,
  };
  await runGroupSpin();
}

async function runGroupSpin() {
  const candidates = groupStageCandidates();
  if (!candidates.length) return;
  const stage = prepareSelectionStage(
    candidates,
    new Map(candidates.map((item) => [Number(item.id), Number(item.id)])),
  );
  const winner = candidates[secureRandomInt(candidates.length)];
  const remainingAnimation = Math.max(0, selectionAnimationDuration - (performance.now() - stage.startedAt));
  if (remainingAnimation) await new Promise((resolve) => setTimeout(resolve, remainingAnimation));
  finishSelectionStage({
    selected_student_ids: [winner.id],
    class_session_id: null,
    decision_run_id: null,
  }, stage);
}

function renderExpoOrder() {
  const flow = state.stageFlow;
  $("#expo-order-label").textContent = flow.shuffleOrder ? "ORDEN DE EXPOSICIÓN (SORTEADO)" : "INTEGRANTES";
  $("#expo-reshuffle").hidden = !flow.shuffleOrder || flow.order.length < 2;
  $("#expo-order").classList.toggle("is-unordered", !flow.shuffleOrder);
  $("#expo-order").innerHTML = flow.order.map((member, index) =>
    `<li><span>${flow.shuffleOrder ? index + 1 : "•"}</span><strong>${escapeHtml(member.name)}</strong></li>`,
  ).join("");
  syncExpoGradeOrder();
}

function showGroupExposition(candidate) {
  const flow = state.stageFlow;
  if (!flow || !candidate) return;
  flow.excluded.add(Number(candidate.id));
  flow.order = flow.shuffleOrder ? secureShuffle(candidate.members) : [...candidate.members];
  renderExpoOrder();
  $("#expo-order-label").textContent = "GRUPO ELEGIDO · INTEGRANTES";
  $("#expo-timer").hidden = true;
  $("#expo-grades-form").hidden = true;
  $("#expo-selection-actions").hidden = false;
  $("#expo-next-group").hidden = true;
  $("#expo-panel").hidden = false;
  elements.selectionStage.querySelector(".selection-stage-frame").classList.add("has-pick");
  $("#stage-footnote").textContent =
    "Registra este grupo para iniciarlo después, o sal del resultado para elegir otro.";
  state.pendingSelectedCandidate = candidate;
  $("#expo-panel").scrollIntoView({ block: "nearest", behavior: "smooth" });
}

async function loadSelectedExpositions() {
  if (!state.course) return;
  try {
    const items = await api(`/courses/${state.course.id}/selected-group-expositions`);
    state.selectedExpositions = items;
    const panel = $("#selected-exposures-panel");
    const list = $("#selected-exposures-list");
    const count = $("#selected-exposures-count");
    if (!panel || !list || !count) return;
    panel.hidden = items.length === 0;
    count.textContent = String(items.length);
    list.innerHTML = items.map((item) => `
      <article class="selected-exposition-row">
        <div>
          <strong>${escapeHtml(item.group_name)}</strong>
          <small>${item.member_ids.length} integrante${item.member_ids.length === 1 ? "" : "s"} · ${formatDate(item.selected_at)}</small>
        </div>
        <button class="button button-add" type="button" data-start-selected-exposition="${item.id}">
          Registrar exposición
        </button>
      </article>
    `).join("");
  } catch (error) {
    notify(error.message, true);
  }
}

async function registerSelectedCandidate() {
  const candidate = state.pendingSelectedCandidate;
  if (!candidate || !state.course) return;
  const plan = selectedExpoPlan();
  const button = $("#expo-register-selected");
  setBusy(button, true, "Registrando...");
  try {
    await api(`/courses/${state.course.id}/selected-group-expositions`, {
      method: "POST",
      body: JSON.stringify({
        group_name: candidate.display_name,
        member_ids: candidate.members.map((member) => member.id),
        group_plan_id: plan?.id ?? null,
        class_session_id: state.session?.id ?? null,
      }),
    });
    await loadSelectedExpositions();
    notify("Grupo seleccionado registrado. Puedes iniciarlo en «Iniciar exposiciones».");
    closeSelectionStage();
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
}

function openSelectedExposition(selectedId) {
  const selected = state.selectedExpositions.find((item) => item.id === selectedId);
  if (!selected || !state.course) return;
  const names = new Map(state.students.map((student) => [Number(student.id), student]));
  const members = selected.member_ids
    .map((id) => names.get(Number(id)))
    .filter(Boolean)
    .map((student) => ({ id: student.id, name: student.display_name }));
  if (!members.length) {
    notify("El grupo seleccionado ya no tiene integrantes activos.", true);
    return;
  }
  const settings = state.exposureTimeSettings;
  if (!settings) {
    notify("No se pudieron cargar los tiempos de exposición.", true);
    return;
  }
  state.stageFlow = {
    kind: "group",
    plan: selectedExpoPlan(),
    selectedId,
    excluded: new Set(),
    shuffleOrder: false,
    order: members,
    minMs: Number(settings.min_minutes) * 60000,
    maxMs: Number(settings.max_minutes) * 60000,
  };
  if (!elements.selectionStage.open) elements.selectionStage.showModal();
  $("#stage-result").hidden = false;
  $("#stage-done").hidden = false;
  $("#stage-status").textContent = "REGISTRAR EXPOSICIÓN";
  $("#stage-heading").textContent = selected.group_name;
  $("#stage-winners").innerHTML = "";
  $("#stage-result-meta").textContent = `${members.length} integrante${members.length === 1 ? "" : "s"}`;
  $("#stage-footnote").textContent =
    "Inicia el tiempo y registra las notas al finalizar.";
  $("#expo-panel").hidden = false;
  $("#expo-selection-actions").hidden = true;
  $("#expo-timer").hidden = false;
  $("#expo-grades-form").hidden = false;
  $("#expo-next-group").hidden = true;
  setupExpoGrades({
    display_name: selected.group_name,
    members,
  }, selectedId);
  renderExpoOrder();
  setupExpoTimer(state.stageFlow.minMs, state.stageFlow.maxMs);
  $("#expo-panel").scrollIntoView({ block: "nearest", behavior: "smooth" });
}

$("#expo-reshuffle").addEventListener("click", () => {
  const flow = state.stageFlow;
  if (!flow || flow.kind !== "group" || flow.order.length < 2) return;
  const sameOrder = (next) => next.every((member, index) => member.id === flow.order[index].id);
  let next;
  do {
    next = secureShuffle(flow.order);
  } while (sameOrder(next));
  flow.order = next;
  renderExpoOrder();
  if (flow.grading?.expositionId) markExpoGradesDirty();
});

$("#expo-next-group").addEventListener("click", async () => {
  if (!state.stageFlow || state.stageFlow.kind !== "group") return;
  if (expoTimerInProgress() && !window.confirm("El cronómetro todavía no terminó. ¿Elegir otro grupo de todos modos?")) return;
  if (expoGradesUnsaved() && !window.confirm("Las notas de este grupo tienen cambios sin guardar. ¿Elegir otro grupo sin guardarlas?")) return;
  await runGroupSpin();
});

$("#expo-register-selected")?.addEventListener("click", registerSelectedCandidate);
$("#expo-reject-selected")?.addEventListener("click", () => {
  if (!window.confirm("¿Salir sin registrar el grupo seleccionado?")) return;
  closeSelectionStage();
});
$("#selected-exposures-list")?.addEventListener("click", (event) => {
  const button = event.target.closest("[data-start-selected-exposition]");
  if (!button) return;
  openSelectedExposition(Number(button.dataset.startSelectedExposition));
});

/* ==========================================================================
   Notas de la exposición grupal.
   Debajo del cronómetro el docente registra una nota grupal y una nota
   individual por integrante (misma escala 0 a 5 que la participación
   individual). Se guardan en la base de datos con
   POST /courses/{id}/group-expositions; si se corrigen después, el mismo
   registro se actualiza con PUT. Las notas se escriben ocultas, igual que en
   la selección individual, porque la pantalla suele estar proyectada.
   ========================================================================== */
function parseExpoScore(rawValue) {
  const raw = String(rawValue).trim().replace(",", ".");
  if (raw === "" || !/^\d*(?:\.\d*)?$/.test(raw) || raw === ".") return null;
  const score = Number(raw);
  const settings = state.exposureTimeSettings;
  const min = Number(settings?.min_score ?? 0);
  const max = Number(settings?.max_score ?? 5);
  return Number.isFinite(score) && score >= min && score <= max ? score : null;
}

function updateExpoScoreLabels() {
  const min = state.exposureTimeSettings?.min_score ?? 0;
  const max = state.exposureTimeSettings?.max_score ?? 5;
  const groupLabel = $("#expo-group-score-label");
  const groupInput = $("#expo-group-score");
  if (groupLabel) groupLabel.textContent = `Nota grupal (${min} a ${max})`;
  if (groupInput) groupInput.setAttribute("aria-label", `Nota grupal de ${min} a ${max}`);
  document.querySelectorAll("[data-expo-score][data-grade-score]").forEach((input) => {
    const name = input.closest("tr")?.querySelector(".expo-grade-name strong")?.textContent || "integrante";
    input.setAttribute("aria-label", `Nota individual de ${name}, de ${min} a ${max}`);
  });
}

function expoGradesUnsaved() {
  return Boolean(state.stageFlow?.grading?.dirty);
}

function expoDurationSeconds() {
  const timer = state.expoTimer;
  if (!timer || timer.phase === "idle") return null;
  return Math.round(Math.min(expoElapsed(timer), timer.maxMs) / 1000);
}

function renderExpoGradesStatus(message = null, tone = "") {
  const grading = state.stageFlow?.grading;
  const status = $("#expo-grades-status");
  const save = $("#expo-grades-save");
  if (!grading) return;
  if (!save.hasAttribute("aria-busy")) {
    save.textContent = grading.expositionId ? "Actualizar notas" : "Guardar notas";
  }
  let text = message;
  let className = tone;
  if (text === null) {
    if (grading.dirty) {
      text = grading.expositionId ? "Hay cambios sin guardar." : "Notas sin guardar.";
      className = "is-pending";
    } else if (grading.expositionId) {
      text = `Notas guardadas · ${grading.savedAt}`;
      className = "is-saved";
    } else {
      text = "Los integrantes presentes necesitan nota individual.";
    }
  }
  status.textContent = text;
  status.className = `expo-grades-status ${className}`.trim();
}

function markExpoGradesDirty() {
  const grading = state.stageFlow?.grading;
  if (!grading) return;
  grading.dirty = true;
  renderExpoGradesStatus();
}

function setupExpoGrades(candidate, selectedId = null) {
  const flow = state.stageFlow;
  flow.grading = {
    groupName: candidate.display_name,
    expositionId: null,
    savedAt: "",
    durationSeconds: null,
    dirty: false,
    busy: false,
    selectedId,
  };
  const form = $("#expo-grades-form");
  form.reset();
  $("#expo-event").value = "";
  $("#expo-grades-label").textContent = `NOTAS · ${candidate.display_name}`.toLocaleUpperCase();
  // Con sesión activa se respeta la asistencia marcada; sin sesión, quien fue
  // marcado para la ronda se asume presente.
  const isPresent = (id) => (state.session ? state.present.has(Number(id)) : true);
  const row = (member, listed) => {
    const id = Number(member.id);
    const present = listed && isPresent(id);
    const name = escapeHtml(member.name);
    const min = state.exposureTimeSettings?.min_score ?? 0;
    const max = state.exposureTimeSettings?.max_score ?? 5;
    return `<tr data-grade-row="${id}" data-grade-listed="${listed}" class="${present ? "" : "is-absent"}">
      <td class="expo-grade-position" data-grade-position></td>
      <td class="expo-grade-name"><strong>${name}</strong>${listed ? "" : "<small>No marcado para esta ronda</small>"}</td>
      <td class="expo-grade-present"><input type="checkbox" data-grade-present="${id}" ${present ? "checked" : ""} aria-label="${name} estuvo presente" /></td>
      <td class="expo-grade-score"><input class="field participation-score" type="password" inputmode="decimal"
        autocomplete="new-password" maxlength="8" data-expo-score data-grade-score="${id}" aria-label="Nota individual de ${name}, de ${min} a ${max}" /></td>
      <td class="expo-grade-comment"><textarea class="field" rows="2" maxlength="1000" data-expo-comment="${id}" aria-label="Comentario individual de ${name}" placeholder="Comentario individual"></textarea></td>
    </tr>`;
  };
  $("#expo-member-grades").innerHTML =
    flow.order.map((member) => row(member, true)).join("")
    + (candidate.absentMembers || []).map((member) => row(member, false)).join("");
  form.querySelectorAll("[data-expo-score]").forEach((input) => { input.dataset.lastValid = ""; });
  applyExpoGradesVisibility();
  renderExpoGradesStatus();
  updateExpoFinalScores();
}

// Reordena las filas ya escritas (sin perder lo tecleado) cuando se vuelve a
// sortear el orden de exposición.
function syncExpoGradeOrder() {
  const flow = state.stageFlow;
  const body = $("#expo-member-grades");
  if (!flow || !body) return;
  const rows = new Map([...body.querySelectorAll("[data-grade-row]")]
    .map((item) => [Number(item.dataset.gradeRow), item]));
  const unlisted = [...rows.values()].filter((item) => item.dataset.gradeListed !== "true");
  flow.order.forEach((member, index) => {
    const item = rows.get(Number(member.id));
    if (!item) return;
    item.querySelector("[data-grade-position]").textContent = flow.shuffleOrder ? String(index + 1) : "•";
    body.appendChild(item);
  });
  unlisted.forEach((item) => {
    item.querySelector("[data-grade-position]").textContent = "—";
    body.appendChild(item);
  });
}

function applyExpoGradesVisibility() {
  const visible = $("#expo-grades-reveal").checked;
  $("#expo-grades-form").querySelectorAll("[data-expo-score]").forEach((input) => {
    input.type = visible ? "text" : "password";
  });
}

function updateExpoFinalScores() {
  const groupScore = parseExpoScore($("#expo-group-score").value);
  const table = $("#expo-final-score-table");
  if (!table) return;
  table.innerHTML = [...document.querySelectorAll("#expo-member-grades [data-grade-row]")]
    .map((item) => {
      const id = Number(item.dataset.gradeRow);
      const name = item.querySelector(".expo-grade-name strong")?.textContent || `Estudiante ${id}`;
      const present = item.querySelector("[data-grade-present]")?.checked;
      const individualInput = item.querySelector("[data-grade-score]");
      const individual = present ? parseExpoScore(individualInput?.value) : null;
      const final = individual !== null && groupScore !== null
        ? individual + groupScore
        : null;
      return `<tr><td>${escapeHtml(name)}</td><td>${final === null ? "—" : Number(final).toFixed(2)}</td></tr>`;
    }).join("");
}

$("#expo-grades-reveal").addEventListener("change", applyExpoGradesVisibility);

$("#expo-grades-form").addEventListener("input", (event) => {
  if (event.target.id === "expo-grades-reveal") return;
  markExpoGradesDirty();
  updateExpoFinalScores();
});

$("#expo-member-grades").addEventListener("change", (event) => {
  const checkbox = event.target.closest("[data-grade-present]");
  if (!checkbox) return;
  checkbox.closest("tr").classList.toggle("is-absent", !checkbox.checked);
});

$("#expo-copy-group-score").addEventListener("click", () => {
  const groupInput = $("#expo-group-score");
  if (parseExpoScore(groupInput.value) === null) {
    const min = state.exposureTimeSettings?.min_score ?? 0;
    const max = state.exposureTimeSettings?.max_score ?? 5;
    notify(`Escribe primero la nota grupal (${min} a ${max}).`, true);
    groupInput.focus();
    return;
  }
  document.querySelectorAll("#expo-member-grades [data-grade-row]").forEach((item) => {
    if (!item.querySelector("[data-grade-present]").checked) return;
    const input = item.querySelector("[data-grade-score]");
    input.value = groupInput.value.trim();
    input.dataset.lastValid = input.value;
  });
  markExpoGradesDirty();
  updateExpoFinalScores();
});

$("#expo-grades-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const flow = state.stageFlow;
  const grading = flow?.grading;
  if (!state.course || flow?.kind !== "group" || !grading || grading.busy) return;
  const groupInput = $("#expo-group-score");
  const groupScore = parseExpoScore(groupInput.value);
  if (groupScore === null) {
    const min = state.exposureTimeSettings?.min_score ?? 0;
    const max = state.exposureTimeSettings?.max_score ?? 5;
    notify(`La nota grupal debe ser un número entre ${min} y ${max}.`, true);
    groupInput.focus();
    return;
  }
  const members = [];
  let position = 0;
  for (const item of document.querySelectorAll("#expo-member-grades [data-grade-row]")) {
    const input = item.querySelector("[data-grade-score]");
    const commentInput = item.querySelector("[data-expo-comment]");
    const present = item.querySelector("[data-grade-present]").checked;
    const name = item.querySelector(".expo-grade-name strong").textContent;
    const empty = input.value.trim() === "";
    const score = empty ? null : parseExpoScore(input.value);
    if (!empty && score === null) {
      const min = state.exposureTimeSettings?.min_score ?? 0;
      const max = state.exposureTimeSettings?.max_score ?? 5;
      notify(`La nota de ${name} debe ser un número entre ${min} y ${max}.`, true);
      input.focus();
      return;
    }
    if (present && score === null) {
      notify(`Falta la nota individual de ${name}. Si no expuso, desmarca «Presente».`, true);
      input.focus();
      return;
    }
    const listed = item.dataset.gradeListed === "true";
    if (listed) position += 1;
    members.push({
      student_id: Number(item.dataset.gradeRow),
      present,
      score,
      comment: commentInput?.value.trim() || null,
      final_score: score === null ? null : groupScore + score,
      // El orden solo es un dato real cuando se sorteó.
      position: listed && flow.shuffleOrder ? position : null,
    });
  }
  const duration = expoDurationSeconds();
  if (duration !== null) grading.durationSeconds = duration;
  const comment = $("#expo-grades-comment").value.trim() || null;
  const expositionEvent = $("#expo-event").value;
  if (!expositionEvent) {
    notify("Selecciona el evento de esta exposición.", true);
    $("#expo-event").focus();
    return;
  }
  const button = $("#expo-grades-save");
  const basePath = `/courses/${state.course.id}/group-expositions`;
  grading.busy = true;
  setBusy(button, true, "Guardando...");
  try {
    const saved = grading.expositionId
      ? await api(`${basePath}/${grading.expositionId}`, {
          method: "PUT",
          body: JSON.stringify({
            group_score: groupScore,
            members,
            comment,
            duration_seconds: grading.durationSeconds,
            event: expositionEvent,
          }),
        })
      : await api(basePath, {
          method: "POST",
          body: JSON.stringify({
            group_name: grading.groupName,
            group_score: groupScore,
            members,
            group_plan_id: Number.isInteger(flow.plan?.id) ? flow.plan.id : null,
            class_session_id: state.session?.id ?? null,
            comment,
            duration_seconds: grading.durationSeconds,
            event: expositionEvent,
            selected_id: grading.selectedId,
          }),
        });
    const updating = Boolean(grading.expositionId);
    grading.expositionId = saved.id;
    grading.dirty = false;
    grading.savedAt = new Date().toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" });
    notify(updating ? "Notas de la exposición actualizadas." : "Notas de la exposición guardadas.");
    if (!updating && grading.selectedId) await loadSelectedExpositions();
  } catch (error) {
    notify(error.message, true);
  } finally {
    grading.busy = false;
    setBusy(button, false);
    renderExpoGradesStatus();
  }
});

function formatExpoClock(ms) {
  const total = Math.max(0, Math.ceil(ms / 1000));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

function expoElapsed(timer) {
  return timer.elapsed + (timer.startedAt === null ? 0 : performance.now() - timer.startedAt);
}

function expoTimerInProgress() {
  const phase = state.expoTimer?.phase;
  return phase === "running" || phase === "paused";
}

function getAudioContext() {
  const Context = window.AudioContext || window.webkitAudioContext;
  if (!Context) return null;
  state.audioContext = state.audioContext || new Context();
  if (state.audioContext.state === "suspended") state.audioContext.resume();
  return state.audioContext;
}

function playExpoTones(frequencies, { volume, duration, spacing, waveform = "sine" }) {
  try {
    const context = getAudioContext();
    if (!context) return;
    frequencies.forEach((frequency, index) => {
      const start = context.currentTime + index * spacing;
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillator.type = waveform;
      oscillator.frequency.value = frequency;
      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(volume, start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
      oscillator.connect(gain).connect(context.destination);
      oscillator.start(start);
      oscillator.stop(start + duration + 0.02);
    });
  } catch {
    // El semáforo visual sigue funcionando si el navegador bloquea el audio.
  }
}

function stopExpoTimer() {
  if (state.expoTimer?.interval) clearInterval(state.expoTimer.interval);
  state.expoTimer = null;
}

function setupExpoTimer(minMs, maxMs) {
  stopExpoTimer();
  state.expoTimer = {
    minMs,
    maxMs,
    elapsed: 0,
    startedAt: null,
    interval: null,
    phase: "idle",
    warned: false,
  };
  renderExpoTimer();
}

function toggleExpoTimer() {
  const timer = state.expoTimer;
  if (!timer || timer.phase === "over") return;
  if (timer.phase === "running") {
    timer.elapsed = expoElapsed(timer);
    timer.startedAt = null;
    clearInterval(timer.interval);
    timer.interval = null;
    timer.phase = "paused";
  } else {
    getAudioContext();
    timer.startedAt = performance.now();
    timer.phase = "running";
    timer.interval = setInterval(tickExpoTimer, 100);
  }
  renderExpoTimer();
}

function tickExpoTimer() {
  const timer = state.expoTimer;
  if (!timer) return;
  const elapsed = expoElapsed(timer);
  if (!timer.warned && elapsed >= timer.maxMs * (1 - EXPO_WARNING_RATIO) && elapsed < timer.maxMs) {
    timer.warned = true;
    playExpoTones([660], { volume: 0.12, duration: 0.85, spacing: 0.35 });
  }
  if (elapsed >= timer.maxMs) {
    timer.elapsed = timer.maxMs;
    timer.startedAt = null;
    clearInterval(timer.interval);
    timer.interval = null;
    timer.phase = "over";
    timer.warned = true;
    playExpoTones([880, 660, 880, 660], {
      volume: 0.32,
      duration: 0.24,
      spacing: 0.34,
      waveform: "triangle",
    });
  }
  renderExpoTimer();
}

function renderExpoTimer() {
  const timer = state.expoTimer;
  if (!timer) return;
  const elapsed = Math.min(expoElapsed(timer), timer.maxMs);
  const remaining = timer.maxMs - elapsed;
  const ratio = remaining / timer.maxMs;
  const minReached = elapsed >= timer.minMs;
  const { neckTop, bottomY, bulb } = HOURGLASS;
  const topHeight = bulb * ratio;
  const bottomHeight = bulb * (1 - ratio);
  $("#hg-sand-top").setAttribute("y", String(neckTop - topHeight));
  $("#hg-sand-top").setAttribute("height", String(topHeight));
  $("#hg-sand-bottom").setAttribute("y", String(bottomY - bottomHeight));
  $("#hg-sand-bottom").setAttribute("height", String(bottomHeight));
  $("#hg-stream").setAttribute("y2", String(bottomY - bottomHeight));
  $("#expo-clock").textContent = formatExpoClock(remaining);
  $("#expo-bar-fill").style.width = `${(elapsed / timer.maxMs) * 100}%`;
  $("#expo-bar-min").style.left = `${(timer.minMs / timer.maxMs) * 100}%`;
  const root = $("#expo-timer");
  root.classList.toggle("is-running", timer.phase === "running");
  root.classList.toggle("is-warning", timer.warned && timer.phase !== "over");
  root.classList.toggle("is-over", timer.phase === "over");
  root.classList.toggle("min-reached", minReached);
  const signal = $("#expo-signal");
  let signalState = "idle";
  let signalLabel = "Listo para iniciar";
  let status;
  if (timer.phase === "idle") {
    status = `Mínimo ${formatExpoClock(timer.minMs)} · máximo ${formatExpoClock(timer.maxMs)}. Pulsa Iniciar cuando comience la exposición.`;
  } else if (timer.phase === "over") {
    signalState = "over";
    signalLabel = "Rojo · tiempo máximo alcanzado";
    status = "Tiempo agotado. Es momento de cerrar la exposición.";
  } else if (timer.warned) {
    signalState = "warning";
    signalLabel = "Amarillo · cerca del tiempo máximo";
    const percent = Math.round(EXPO_WARNING_RATIO * 100);
    status = `Queda el ${percent} % del tiempo: vayan cerrando.${minReached ? "" : " (Aún no se cumple el mínimo.)"}`;
  } else if (minReached) {
    signalState = "on-time";
    signalLabel = "Verde · dentro del rango";
    status = timer.phase === "paused"
      ? "En pausa · tiempo mínimo cumplido."
      : "Dentro del tiempo permitido · mínimo cumplido.";
  } else {
    signalState = "on-time";
    signalLabel = "Verde · dentro del tiempo permitido";
    status = `${timer.phase === "paused" ? "En pausa" : "En curso"} · aún no se alcanza el mínimo (${formatExpoClock(timer.minMs)}).`;
  }
  signal.className = `expo-signal is-${signalState}`;
  signal.querySelectorAll("[data-signal-light]").forEach((light) => {
    light.classList.toggle("is-active", light.dataset.signalLight === signalState);
    light.classList.toggle("is-pulsing", signalState === "over" && light.dataset.signalLight === "over");
  });
  $("#expo-signal-label").textContent = signalLabel;
  $("#expo-status").textContent = status;
  const toggle = $("#expo-toggle");
  toggle.textContent = { idle: "Iniciar", running: "Pausar", paused: "Reanudar", over: "Finalizado" }[timer.phase];
  toggle.disabled = timer.phase === "over";
}

$("#expo-toggle").addEventListener("click", toggleExpoTimer);
$("#expo-reset").addEventListener("click", () => {
  const timer = state.expoTimer;
  if (timer) setupExpoTimer(timer.minMs, timer.maxMs);
});
document.querySelectorAll('input[name="selection-target"]').forEach((input) =>
  input.addEventListener("change", renderStudents));
$("#expo-plan-select").addEventListener("change", renderStudents);

$("#stage-score").addEventListener("input", (event) => {
  const input = event.currentTarget;
  const normalized = input.value.replace(",", ".");
  const validFormat = /^\d*(?:\.\d*)?$/.test(normalized);
  const validRange = normalized === "" || Number(normalized) <= 5;
  if (!validFormat || !validRange) {
    input.value = input.dataset.lastValid || "";
    return;
  }
  input.dataset.lastValid = input.value;
});

$("#stage-pick-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const flow = state.stageFlow;
  if (!state.course || !flow?.pick || flow.busy) return;
  const rawScore = $("#stage-score").value.trim().replace(",", ".");
  const score = Number(rawScore);
  if (rawScore === "" || !Number.isFinite(score) || score < 0 || score > 5) {
    notify("La nota debe ser un número entre 0 y 5.", true);
    return;
  }
  const { decisionRunId, studentId } = flow.pick;
  const button = $("#stage-save");
  flow.busy = true;
  setBusy(button, true, "Guardando...");
  try {
    await api(`/courses/${state.course.id}/decision-runs/${decisionRunId}/participations`, {
      method: "POST",
      body: JSON.stringify({
        participations: [{
          student_id: studentId,
          score,
          present: $("#stage-present").checked,
          question: $("#stage-question").value.trim() || null,
          comment: $("#stage-comment").value.trim() || null,
          difficulty: Number($("#stage-difficulty").value),
          grade_visible: $("#stage-grade-visible").checked,
        }],
      }),
    });
    flow.saved += 1;
    flow.excluded.add(studentId);
    notify("Participación guardada.");
    loadParticipationHistory();
    refreshCourse().catch(() => {});
  } catch (error) {
    notify(error.message, true);
    flow.busy = false;
    setBusy(button, false);
    return;
  }
  flow.busy = false;
  setBusy(button, false);
  await advanceStage();
});

$("#stage-remove").addEventListener("click", async () => {
  const flow = state.stageFlow;
  if (!flow?.pick || flow.busy) return;
  flow.excluded.add(flow.pick.studentId);
  flow.removed += 1;
  notify("Estudiante quitado de esta ronda.");
  await advanceStage();
});

elements.stageClose.addEventListener("click", requestStageExit);
$("#stage-done").addEventListener("click", requestStageExit);
elements.selectionStage.addEventListener("cancel", (event) => {
  // Esc solo funciona cuando el botón de salida está disponible (no durante un giro).
  event.preventDefault();
  if (!elements.stageClose.hidden) requestStageExit();
});
elements.selectionStage.addEventListener("close", () => {
  const hadFlow = Boolean(state.stageFlow);
  stopExpoTimer();
  state.stageFlow = null;
  if (hadFlow) refreshCourse().catch(() => {});
});

$("#participation-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.course) return;
  const decisionRunId = state.participationDecisionRunId;
  const scores = [...document.querySelectorAll("[data-score-id]")];
  const participations = scores.map((input) => {
    const rawScore = input.value.trim().replace(",", ".");
    const studentId = Number(input.dataset.scoreId);
    return {
      student_id: studentId,
      score: Number(rawScore),
      present: document.querySelector(`[data-presence-id="${studentId}"]`).checked,
      difficulty: Number(document.querySelector(`[data-difficulty-id="${studentId}"]`).value),
      grade_visible: document.querySelector(`[data-grade-visible-id="${studentId}"]`).checked,
    };
  });
  if (participations.some((item) => !Number.isFinite(item.score) || item.score < 0 || item.score > 5)) {
    notify("Cada nota debe ser un número entre 0 y 5.", true);
    return;
  }
  const button = $("#participation-save");
  setBusy(button, true, "Guardando...");
  try {
    await api(`/courses/${state.course.id}/decision-runs/${decisionRunId}/participations`, {
      method: "POST",
      body: JSON.stringify({ participations }),
    });
    state.participationPending = false;
    scores.forEach((input) => { input.disabled = true; });
    document.querySelectorAll("[data-presence-id]").forEach((input) => { input.disabled = true; });
    button.textContent = "Participaciones guardadas";
    updateSelectionControls();
    await loadParticipationHistory();
    notify("Notas y asistencia guardadas.");
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
    if (!state.participationPending) {
      button.textContent = "Participaciones guardadas";
      button.disabled = true;
    }
  }
});

$("#session-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.course) return;
  const button = $("#session-start-button");
  const payload = { topic: elements.sessionTopic.value.trim() || null };
  if (state.proposal?.session_date) payload.session_date = state.proposal.session_date;
  // Si el docente ya marcó asistencia antes de iniciar, se respeta; si no, todos quedan presentes.
  if (state.present.size) payload.present_student_ids = [...state.present];
  setBusy(button, true, "Iniciando...");
  try {
    const detail = await api(`/courses/${state.course.id}/class-sessions`, { method: "POST", body: JSON.stringify(payload) });
    state.session = detail;
    state.sessionAttendanceSnapshot = new Set(
      detail.attendance.filter((entry) => entry.present).map((entry) => entry.student_id),
    );
    state.present = new Set(state.sessionAttendanceSnapshot);
    renderSessionBox();
    renderStudents();
    notify(`Sesión #${detail.id} iniciada.`);
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

$("#session-end-button").addEventListener("click", async () => {
  state.session = null;
  state.sessionAttendanceSnapshot = new Set();
  state.present = new Set();
  state.lastSelectedStudentIds = new Set();
  state.replacementEnabled = true;
  elements.resultPanel.hidden = true;
  renderSessionBox();
  renderStudents();
  await loadProposal();
  notify("Sesión terminada. Puedes iniciar otra.");
});

elements.markSessionPresent.addEventListener("click", async () => {
  if (!state.session) return;
  setBusy(elements.markSessionPresent, true, "Marcando...");
  try {
    await saveAttendance(
      state.students.map((student) => [
        student.id,
        state.sessionAttendanceSnapshot.has(Number(student.id)),
      ]),
    );
    state.roundEligibleStudentIds = new Set(state.sessionAttendanceSnapshot);
    updateReplacementStatusFromEligibility();
    renderStudents();
    notify("Asistencia inicial de la sesión restaurada.");
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(elements.markSessionPresent, false);
  }
});

elements.rosterFile.addEventListener("change", () => {
  const file = elements.rosterFile.files[0];
  $("#roster-file-label").textContent = file ? `↑ ${file.name}` : "↑ Elegir Excel (.xlsx)";
  elements.importButton.disabled = !file || Boolean(state.course?.roster_imported);
});

function renderImportResult(result) {
  const parts = [`${result.created} nuevo${result.created === 1 ? "" : "s"}`, `${result.updated} actualizado${result.updated === 1 ? "" : "s"}`, `${result.unchanged} sin cambios`];
  const errors = result.errors.map((error) => `<li>Fila ${error.row}: ${escapeHtml(error.message)}</li>`).join("");
  const warnings = (result.warnings || []).map((warning) => `<li>Fila ${warning.row}: ${escapeHtml(warning.message)}</li>`).join("");
  const accounts = (result.created_accounts || []).map((account) => `
    <li><strong>${escapeHtml(account.full_name)}</strong> · ${escapeHtml(account.email || "Sin correo")}
      · Usuario: <code>${escapeHtml(account.username)}</code>
      · Contraseña inicial: <code>${escapeHtml(account.temporary_password)}</code></li>
  `).join("");
  const updatedAccounts = (result.updated_accounts || []).map((account) => `
    <li>Fila ${account.row_number}: <strong>${escapeHtml(account.full_name)}</strong>
      · nuevo usuario: <code>${escapeHtml(account.username)}</code>
      · conserva su contraseña actual</li>
  `).join("");
  elements.importResult.innerHTML = `<strong>${result.total_rows} fila${result.total_rows === 1 ? "" : "s"} leída${result.total_rows === 1 ? "" : "s"}:</strong> ${parts.join(" · ")}`
    + (errors ? `<p class="import-errors-title">${result.errors.length} fila${result.errors.length === 1 ? "" : "s"} con problemas (no se importaron):</p><ul>${errors}</ul>` : "")
    + (warnings ? `<p class="import-errors-title">Observaciones</p><ul>${warnings}</ul>` : "")
    + (accounts ? `<div class="import-account-credentials"><p><strong>Contraseñas iniciales</strong> · Se deben cambiar al primer ingreso.</p><button class="button button-quiet" id="copy-import-passwords" type="button">Copiar accesos</button><ul>${accounts}</ul></div>` : "")
    + (updatedAccounts ? `<div class="import-account-credentials"><p><strong>Usuarios de cuentas existentes</strong> · La contraseña no cambió.</p><ul>${updatedAccounts}</ul></div>` : "");
  elements.importResult.classList.toggle("has-errors", result.errors.length > 0);
  elements.importResult.hidden = false;
}

elements.importButton.addEventListener("click", async () => {
  const file = elements.rosterFile.files[0];
  if (!state.course || !file) return;
  const form = new FormData();
  form.append("file", file);
  setBusy(elements.importButton, true, "Cargando...");
  try {
    const result = await api(`/courses/${state.course.id}/students/import`, { method: "POST", body: form });
    renderImportResult(result);
    await refreshCourse();
    elements.rosterFile.value = "";
    $("#roster-file-label").textContent = "↑ Elegir Excel (.xlsx)";
    notify(result.errors.length ? "Lista cargada con observaciones." : "Lista cargada correctamente.", result.errors.length > 0);
  } catch (error) {
    elements.importResult.hidden = true;
    notify(error.message, true);
  } finally {
    setBusy(elements.importButton, false);
    elements.importButton.disabled = !elements.rosterFile.files[0] || Boolean(state.course?.roster_imported);
  }
});

let editingStudentId = null;

elements.adminStudentList.addEventListener("click", (event) => {
  const historyButton = event.target.closest("[data-history-id]");
  if (historyButton) {
    openStudentHistory(historyButton.dataset.historyId);
    return;
  }
  const button = event.target.closest("[data-edit-id]");
  if (!button) return;
  const student = state.managementStudents.find((item) => item.id === Number(button.dataset.editId));
  if (!student) return;
  editingStudentId = student.id;
  $("#edit-name").value = student.display_name;
  $("#edit-ref").value = student.external_ref;
  $("#edit-phone").value = student.phone_number || "";
  $("#edit-email").value = student.email || "";
  $("#edit-reset-password").hidden = !student.user_id;
  $("#edit-withdraw").textContent = student.active ? "Retirar del curso" : "Reincorporar al curso";
  elements.editDialog.showModal();
});

$("#edit-reset-password").addEventListener("click", async () => {
  const student = state.managementStudents.find((item) => item.id === editingStudentId);
  if (!student?.user_id) return;
  if (!window.confirm(`¿Generar una nueva contraseña temporal para ${student.display_name}?`)) return;
  try {
    const result = await api(`/students/${student.id}/reset-password`, { method: "POST" });
    showTemporaryPassword(
      result.temporary_password,
      `Acceso temporal de ${student.display_name}. Comparte la contraseña por un canal privado.`,
      student.external_ref,
    );
  } catch (error) {
    notify(error.message, true);
  }
});

$("#edit-close").addEventListener("click", () => elements.editDialog.close());

async function patchStudent(changes, successMessage) {
  try {
    await api(`/students/${editingStudentId}`, { method: "PATCH", body: JSON.stringify(changes) });
    elements.editDialog.close();
    await refreshCourse();
    notify(successMessage);
  } catch (error) {
    notify(error.message, true);
  }
}

$("#edit-form").addEventListener("submit", (event) => {
  event.preventDefault();
  patchStudent(
    {
      display_name: $("#edit-name").value.trim(),
      external_ref: $("#edit-ref").value.trim(),
      phone_number: $("#edit-phone").value.trim(),
      email: $("#edit-email").value.trim(),
    },
    "Estudiante actualizado.",
  );
});

$("#edit-withdraw").addEventListener("click", () => {
  const student = state.managementStudents.find((item) => item.id === editingStudentId);
  if (!student) return;
  const active = !student.active;
  const action = active ? "reincorporar" : "retirar";
  if (!window.confirm(`¿${action} a ${student.display_name} ${active ? "al" : "del"} curso? Conserva su historial.`)) return;
  patchStudent({ active }, active
    ? `${student.display_name} fue reincorporado al curso.`
    : `${student.display_name} fue retirado del curso.`);
});

elements.dailyViewButton.addEventListener("click", () => setAppView("daily"));
elements.liveRankingViewButton.addEventListener("click", () => setAppView("ranking"));
elements.liveRankingBack.addEventListener("click", () => setAppView("studentPortal"));
elements.liveRankingCourse.addEventListener("change", loadLiveRanking);
elements.liveRankingRefresh.addEventListener("click", loadLiveRanking);
elements.liveRankingTabs.addEventListener("click", (event) => {
  const button = event.target.closest("[data-ranking-period]");
  if (!button) return;
  state.liveRankingPeriod = button.dataset.rankingPeriod;
  if (state.liveRankingData?.view === "teacher") renderLiveRanking(state.liveRankingData);
  else loadLiveRanking();
});
elements.cyclesViewButton.addEventListener("click", () => setAppView("cycles"));
elements.institutionsViewButton.addEventListener("click", () => setAppView("institutions"));
elements.teachersViewButton.addEventListener("click", () => setAppView("teachers"));
elements.studentAccountsViewButton.addEventListener("click", () => setAppView("studentAccounts"));
elements.coursesViewButton.addEventListener("click", () => setAppView("createCourse"));
elements.enrollmentViewButton.addEventListener("click", () => setAppView("enrollment"));
elements.studentCourseIndex.addEventListener("click", openStudentCourse);

elements.studentCoursesViewButton.addEventListener("click", () => {
  state.selectedStudentCourse = null;
  elements.studentCourseIndex.hidden = false;
  elements.studentCourseDetail.hidden = true;
  setStudentPortalView("courses");
});
elements.studentHistoryViewButton.addEventListener("click", () => setStudentPortalView("history"));
elements.studentActivityViewButton.addEventListener("click", () => setStudentPortalView("activity"));
elements.studentReviewForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const [targetType, rawTargetId] = elements.studentReviewParticipation.value.split(":");
  const targetId = Number(rawTargetId);
  const reason = $("#student-review-reason").value.trim();
  if (!targetId || !reason) {
    $("#student-review-status").textContent = "Selecciona una nota publicada e indica el motivo.";
    return;
  }
  const button = $("#student-review-submit");
  setBusy(button, true, "Enviando…");
  $("#student-review-status").textContent = "";
  try {
    await api("/student/review-requests", {
      method: "POST",
      body: JSON.stringify({
        ...(targetType === "e"
          ? { evaluation_result_id: targetId }
          : { participation_id: targetId }),
        reason,
      }),
    });
    $("#student-review-reason").value = "";
    notify("Solicitud de revisión enviada.");
    await loadStudentReviewData();
  } catch (error) {
    $("#student-review-status").textContent = error.message;
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});
$("#student-course-back").addEventListener("click", () => {
  state.selectedStudentCourse = null;
  elements.studentCourseDetail.hidden = true;
  elements.studentCourseIndex.hidden = false;
});
elements.attendanceTab.addEventListener("click", () => setCourseView("attendance"));
elements.participationsTab.addEventListener("click", () => {
  setCourseView("participations");
  loadParticipationHistory();
});
elements.courseEvaluationForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.course) return;
  const button = elements.courseEvaluationForm.querySelector('button[type="submit"]');
  setBusy(button, true, "Creando…");
  try {
    const evaluation = await api(`/courses/${state.course.id}/evaluations`, {
      method: "POST",
      body: JSON.stringify({ title: elements.courseEvaluationTitle.value.trim() }),
    });
    elements.courseEvaluationForm.reset();
    state.selectedEvaluationId = evaluation.id;
    await loadCourseEvaluations();
    notify("Evaluación creada. Puedes registrar el feedback de cada alumno.");
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});
$("#refresh-course-evaluations").addEventListener("click", loadCourseEvaluations);
elements.courseEvaluationList.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-open-evaluation]");
  if (!button) return;
  state.selectedEvaluationId = Number(button.dataset.openEvaluation);
  await loadCourseEvaluations();
});
elements.courseEvaluationRoster.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-evaluation-result]");
  if (!form || !state.course || !state.selectedEvaluationId) return;
  event.preventDefault();
  const data = new FormData(form);
  const rawScore = String(data.get("score") || "").trim();
  const submit = form.querySelector('button[type="submit"]');
  setBusy(submit, true, "Guardando…");
  try {
    await api(
      `/courses/${state.course.id}/evaluations/${state.selectedEvaluationId}/students/${form.dataset.evaluationResult}`,
      {
        method: "PATCH",
        body: JSON.stringify({
          score: rawScore ? Number(rawScore) : null,
          feedback: String(data.get("feedback") || "").trim() || null,
          grade_visible: data.has("grade_visible"),
        }),
      },
    );
    await loadEvaluationRoster(state.selectedEvaluationId);
    notify("Resultado de evaluación guardado.");
  } catch (error) {
    notify(error.message, true);
    setBusy(submit, false);
  }
});
elements.groupsTab.addEventListener("click", () => {
  setCourseView("groups");
  if (state.course && !state.groupPlans.length) loadGroupPlans();
});
elements.materialsTab.addEventListener("click", () => {
  setCourseView("materials");
  loadCourseMaterials();
});
elements.materialUploadForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submitMaterialForm(elements.materialUploadForm);
});
elements.courseMaterialList.addEventListener("submit", (event) => {
  const form = event.target.closest("[data-replace-material]");
  if (!form) return;
  event.preventDefault();
  submitMaterialForm(form, Number(form.dataset.replaceMaterial));
});
elements.courseMaterialList.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-delete-material]");
  if (!button || !state.course) return;
  const material = state.materials.find((item) => item.id === Number(button.dataset.deleteMaterial));
  if (!material || !window.confirm(`¿Eliminar «${material.title}» y su archivo guardado?`)) return;
  setBusy(button, true, "Eliminando...");
  try {
    await api(`/courses/${state.course.id}/materials/${material.id}`, { method: "DELETE" });
    await loadCourseMaterials();
    notify("Material eliminado.");
  } catch (error) {
    elements.materialStatus.textContent = error.message;
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});
$("#refresh-materials").addEventListener("click", loadCourseMaterials);
elements.exposureSettingsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const minMinutes = Number(elements.exposureMinMinutes.value);
  const maxMinutes = Number(elements.exposureMaxMinutes.value);
  const minScore = Number(elements.exposureMinScore.value);
  const maxScore = Number(elements.exposureMaxScore.value);
  if (!Number.isInteger(minMinutes) || !Number.isInteger(maxMinutes)
    || minMinutes < 1 || maxMinutes > 240 || minMinutes > maxMinutes) {
    elements.exposureSettingsStatus.textContent =
      "El mínimo debe ser menor o igual al máximo, entre 1 y 240 minutos.";
    return;
  }
  if (!Number.isFinite(minScore) || !Number.isFinite(maxScore)
    || minScore < 0 || maxScore > 1000 || minScore >= maxScore) {
    elements.exposureSettingsStatus.textContent =
      "La nota mínima debe ser menor que la máxima y ambas deben estar entre 0 y 1000.";
    return;
  }
  setBusy(elements.saveExposureSettings, true, "Guardando...");
  try {
    const settings = await api(`/courses/${state.course.id}/exposure-time-settings`, {
      method: "PUT",
      body: JSON.stringify({
        min_minutes: minMinutes,
        max_minutes: maxMinutes,
        min_score: minScore,
        max_score: maxScore,
      }),
    });
    elements.exposureMinMinutes.value = settings.min_minutes;
    elements.exposureMaxMinutes.value = settings.max_minutes;
    elements.exposureMinScore.value = settings.min_score;
    elements.exposureMaxScore.value = settings.max_score;
    state.exposureTimeSettings = settings;
    updateExpoScoreLabels();
    elements.exposureSettingsStatus.textContent =
      "Configuración guardada. Se aplicará a las próximas presentaciones.";
    updateSelectionControls();
    notify("Tiempos de exposición actualizados.");
  } catch (error) {
    elements.exposureSettingsStatus.textContent = error.message;
    notify(error.message, true);
  } finally {
    setBusy(elements.saveExposureSettings, false);
  }
});
elements.gradesViewButton.addEventListener("click", () => {
  state.gradeCycleId = state.course?.cycle_id || state.activeCycleId || null;
  state.gradeCourseId = null;
  renderGradeSelectors();
  setAppView("grades");
});
elements.gradeCycle.addEventListener("change", () => {
  state.gradeCycleId = Number(elements.gradeCycle.value) || null;
  state.gradeCourseId = null;
  renderGradeSelectors();
  loadGradeMatrix();
});
elements.gradeCourse.addEventListener("change", loadGradeMatrix);
document.querySelectorAll("[data-grade-subsection]").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll("[data-grade-subsection]").forEach((item) =>
      item.classList.toggle("active", item === button));
    state.gradeSubsection = button.dataset.gradeSubsection;
    if (state.gradeSubsection === "group") {
      if (state.gradeMatrix) renderGroupEventMatrix(state.gradeMatrix);
    } else if (state.gradeSubsection === "caceria") {
      if (state.caceriaMatrix) renderCaceriaMatrix(state.caceriaMatrix);
    } else if (state.gradeMatrix) {
      renderGradeMatrix(state.gradeMatrix);
    }
  });
});
elements.gradeMatrixBody.addEventListener("click", (event) => {
  const caceriaButton = event.target.closest("[data-caceria-student]");
  if (caceriaButton) {
    showCaceriaGradeDetail(
      Number(caceriaButton.dataset.caceriaStudent),
      Number(caceriaButton.dataset.caceriaWeek),
    );
    return;
  }
  const eventButton = event.target.closest("[data-grade-event]");
  if (eventButton) {
    showEventGradeDetail(
      Number(eventButton.dataset.gradeStudent),
      Number(eventButton.dataset.gradeEvent),
    );
    return;
  }
  const button = event.target.closest("[data-grade-student]");
  if (!button) return;
  loadGradeDetails(
    Number(button.dataset.gradeStudent),
    Number(button.dataset.gradeWeek),
    button.dataset.gradeType,
  );
});
$("#grade-detail-close").addEventListener("click", () => elements.gradeDetailDialog.close());
elements.gradeDetailDialog.addEventListener("click", (event) => {
  if (event.target === elements.gradeDetailDialog) elements.gradeDetailDialog.close();
});
elements.groupPlanSelect.addEventListener("change", () => {
  if (state.groupPlanEditing && !window.confirm("¿Descartar los cambios que todavía no guardaste?")) {
    elements.groupPlanSelect.value = String(state.activeGroupPlanId);
    return;
  }
  const plan = state.groupPlans.find((item) => item.id === Number(elements.groupPlanSelect.value));
  applyGroupPlan(plan || null);
});
$("#group-generation-form").addEventListener("submit", generateGroupPlan);
elements.groupMethodSelect.addEventListener("change", () => {
  const mode = elements.groupMethodSelect.value;
  showGroupSetup(mode);
  if (mode === "random") {
    elements.groupMaxSize.focus();
  } else if (mode === "teacher") {
    elements.teacherGroupPlanName?.focus();
  }
});
document.querySelectorAll("[data-back-to-group-methods]").forEach((button) => {
  button.addEventListener("click", () => {
    if (state.teacherGroupMode) {
      state.teacherGroupMode = null;
      state.teacherCurrentGroup = null;
      state.groupPlanDraft = null;
      state.groupPlanEditing = false;
      state.draftGroups = [];
      elements.groupEditor.hidden = false;
      document.querySelector(".group-editor-toolbar")?.removeAttribute("hidden");
      document.querySelector(".group-plan-name-field")?.setAttribute("hidden", "");
    }
    showGroupSetup("");
  });
});
if (elements.manualGroupCount) {
  elements.manualGroupCount.addEventListener("input", updateManualGroupSizePreview);
}
if (elements.prepareManualGroupsButton) {
  elements.prepareManualGroupsButton.addEventListener("click", () => createGroupPlan("manual"));
}
elements.groupMaxSize.addEventListener("change", () => {
  state.groupMaxSize = Number(elements.groupMaxSize.value);
  renderGroupEditor();
});
elements.groupPlanName.addEventListener("input", () => {
  elements.saveGroupPlanButton.disabled = !state.activeGroupPlanId || Boolean(groupPlanValidation());
});
elements.groupEditor.addEventListener("change", (event) => {
  if (!state.groupPlanEditing) return;
  const nameInput = event.target.closest("[data-group-name]");
  if (nameInput) {
    state.draftGroups[Number(nameInput.dataset.groupName)].name = nameInput.value.trim();
    renderGroupEditor();
    return;
  }
  const studentSelect = event.target.closest("[data-group-student]");
  if (!studentSelect) return;
  const studentId = Number(studentSelect.dataset.groupStudent);
  const toIndex = Number(studentSelect.value);
  if (!moveStudentToGroup(studentId, toIndex)) {
    notify("No se pudo mover al estudiante a ese grupo.", true);
    renderGroupEditor();
    return;
  }
  renderGroupEditor();
});
elements.groupEditor.addEventListener("dragstart", (event) => {
  if (!state.groupPlanEditing) return;
  const row = event.target.closest("[data-group-drag]");
  if (!row || !event.dataTransfer) return;
  state.draggedStudentId = Number(row.dataset.groupDrag);
  event.dataTransfer.setData("text/plain", String(state.draggedStudentId));
  event.dataTransfer.effectAllowed = "move";
  row.classList.add("is-dragging");
});
elements.groupEditor.addEventListener("dragend", (event) => {
  const row = event.target.closest("[data-group-drag]");
  if (row) row.classList.remove("is-dragging");
  state.draggedStudentId = null;
  elements.groupEditor.querySelectorAll(".is-drop-target").forEach((card) => {
    card.classList.remove("is-drop-target");
  });
});
elements.groupEditor.addEventListener("dragover", (event) => {
  if (!state.groupPlanEditing) return;
  const card = event.target.closest("[data-group-drop]");
  if (!card || !event.dataTransfer) return;
  const targetIndex = Number(card.dataset.groupDrop);
  const studentId = state.draggedStudentId;
  if (studentId === null) return;
  const sourceIndex = state.draftGroups.findIndex((group) => group.student_ids.includes(studentId));
  const isUnassigned = getUnassignedStudents().some((student) => Number(student.id) === studentId);
  if ((sourceIndex >= 0 || isUnassigned) && targetIndex >= -1 && targetIndex < state.draftGroups.length) {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    card.classList.add("is-drop-target");
  }
});
elements.groupEditor.addEventListener("dragleave", (event) => {
  const card = event.target.closest("[data-group-drop]");
  if (card && !card.contains(event.relatedTarget)) card.classList.remove("is-drop-target");
});
elements.groupEditor.addEventListener("drop", (event) => {
  if (!state.groupPlanEditing) return;
  const card = event.target.closest("[data-group-drop]");
  if (!card || !event.dataTransfer) return;
  event.preventDefault();
  const studentId = state.draggedStudentId ?? Number(event.dataTransfer.getData("text/plain"));
  const targetIndex = Number(card.dataset.groupDrop);
  if (!moveStudentToGroup(studentId, targetIndex)) return;
  state.draggedStudentId = null;
  renderGroupEditor();
});
elements.groupEditor.addEventListener("click", (event) => {
  if (!state.groupPlanEditing) return;
  const removeButton = event.target.closest("[data-remove-group]");
  if (!removeButton) return;
  const index = Number(removeButton.dataset.removeGroup);
  if (state.draftGroups.length <= 1) {
    notify("La propuesta debe conservar al menos un grupo.", true);
    return;
  }
  const group = state.draftGroups[index];
  if (!group) return;
  const message = group.student_ids.length
    ? `¿Eliminar el grupo "${group.name}"? Sus ${group.student_ids.length} estudiantes pasarán a "Alumnos sin grupo".`
    : `¿Eliminar el grupo vacío "${group.name}"?`;
  if (!window.confirm(message)) return;
  state.draftGroups.splice(index, 1);
  state.draftGroups.forEach((group) => {
    group.student_ids = group.student_ids.map(Number);
  });
  renderGroupEditor();
});
elements.addGroupButton.addEventListener("click", () => {
  if (!state.groupPlanEditing) return;
  if (state.draftGroups.length >= 100) return;
  state.draftGroups.push({
    name: nextGroupName(),
    student_ids: [],
  });
  renderGroupEditor();
});
elements.teacherGroupWorkspace?.addEventListener("click", (event) => {
  const addButton = event.target.closest("[data-teacher-add]");
  if (addButton && state.teacherCurrentGroup) {
    const studentId = Number(addButton.dataset.teacherAdd);
    if (!state.teacherCurrentGroup.student_ids.includes(studentId)) {
      state.teacherCurrentGroup.student_ids.push(studentId);
      renderTeacherGroupWorkspace();
    }
    return;
  }
  const removeButton = event.target.closest("[data-teacher-remove]");
  if (removeButton && state.teacherCurrentGroup) {
    const studentId = Number(removeButton.dataset.teacherRemove);
    state.teacherCurrentGroup.student_ids =
      state.teacherCurrentGroup.student_ids.filter((id) => Number(id) !== studentId);
    renderTeacherGroupWorkspace();
    return;
  }
  if (event.target.closest("#register-teacher-group")) {
    registerTeacherGroup();
    return;
  }
  if (event.target.closest("#confirm-teacher-groups")) {
    confirmTeacherGroups();
    return;
  }
  if (event.target.closest("#modify-teacher-groups")) {
    state.teacherGroupMode = "modifying";
    renderTeacherGroupWorkspace();
    return;
  }
  if (event.target.closest("#cancel-teacher-modify")) {
    state.teacherGroupMode = "complete";
    renderTeacherGroupWorkspace();
  }
});
elements.teacherGroupWorkspace?.addEventListener("input", (event) => {
  const currentName = event.target.closest("[data-teacher-current-name]");
  if (currentName && state.teacherCurrentGroup) {
    state.teacherCurrentGroup.name = currentName.value;
  }
  const groupName = event.target.closest("[data-teacher-group-name]");
  if (groupName) {
    const index = Number(groupName.dataset.teacherGroupName);
    if (state.draftGroups[index]) state.draftGroups[index].name = groupName.value;
  }
});
elements.teacherGroupWorkspace?.addEventListener("change", (event) => {
  const select = event.target.closest("[data-teacher-move]");
  if (!select) return;
  const studentId = Number(select.dataset.teacherMove);
  const targetIndex = Number(select.value);
  moveStudentToGroup(studentId, targetIndex);
  renderTeacherGroupWorkspace();
});
elements.saveGroupPlanButton.addEventListener("click", saveGroupPlan);
elements.deleteGroupPlanButton.addEventListener("click", deleteGroupPlan);
elements.editGroupPlanButton.addEventListener("click", startGroupPlanEditing);
elements.cancelGroupEditsButton.addEventListener("click", cancelGroupPlanEditing);
$("#refresh-participations").addEventListener("click", loadParticipationHistory);
$("#refresh-review-requests").addEventListener("click", loadCourseReviewRequests);
elements.participationHistoryBody.addEventListener("change", async (event) => {
  const checkbox = event.target.closest("[data-participation-visibility]");
  if (!checkbox || !state.course) return;
  const previous = !checkbox.checked;
  checkbox.disabled = true;
  try {
    const updated = await api(
      `/courses/${state.course.id}/participations/${checkbox.dataset.participationVisibility}/visibility`,
      {
        method: "PATCH",
        body: JSON.stringify({ grade_visible: checkbox.checked }),
      },
    );
    const label = checkbox.closest("label");
    label.querySelector("span").textContent = updated.grade_visible ? "Publicada" : "Oculta";
    notify(updated.grade_visible ? "Nota publicada al estudiante." : "Nota oculta al estudiante.");
  } catch (error) {
    checkbox.checked = previous;
    notify(error.message, true);
  } finally {
    checkbox.disabled = false;
  }
});
elements.participationHistoryBody.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-void-participation]");
  if (!button || !state.course) return;
  const voided = button.dataset.voided === "true";
  if (!window.confirm(
    voided ? "¿Restaurar esta participación anulada?" : "¿Anular esta participación?",
  )) return;
  setBusy(button, true, voided ? "Restaurando…" : "Anulando…");
  try {
    await api(
      `/courses/${state.course.id}/participations/${button.dataset.voidParticipation}/void`,
      { method: "PATCH", body: JSON.stringify({ voided: !voided }) },
    );
    await loadParticipationHistory();
    notify(voided ? "Participación restaurada." : "Participación anulada.");
  } catch (error) {
    notify(error.message, true);
    setBusy(button, false);
  }
});
elements.courseReviewRequestList.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-review-request-update]");
  if (!form || !state.course) return;
  event.preventDefault();
  const data = new FormData(form);
  const status = String(data.get("status") || form.dataset.requestStatus);
  const resolutionComment = String(data.get("resolution_comment") || "").trim();
  const rawScore = String(data.get("revised_score") || "").trim();
  const button = form.querySelector('button[type="submit"]');
  setBusy(button, true, "Guardando…");
  try {
    await api(
      `/courses/${state.course.id}/review-requests/${form.dataset.reviewRequestUpdate}`,
      {
        method: "PATCH",
        body: JSON.stringify({
          status,
          resolution_comment: resolutionComment || null,
          revised_score: rawScore ? Number(rawScore) : null,
        }),
      },
    );
    await loadParticipationHistory();
    notify("Resolución guardada y visible para el estudiante.");
  } catch (error) {
    notify(error.message, true);
    setBusy(button, false);
  }
});
elements.courseReviewRequestList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-edit-resolution]");
  if (!button) return;
  const form = button.closest("[data-review-request-update]");
  if (!form) return;
  form.querySelector(".teacher-review-controls").hidden = false;
  button.hidden = true;
  form.querySelector('[name="resolution_comment"]').focus();
});
elements.activeRole.addEventListener("change", () => {
  if (state.authenticatedUser?.role !== "administrador") return;
  state.viewAs = elements.activeRole.value;
  if (state.viewAs === "administrador" && ["daily", "grades"].includes(state.appView)) {
    state.appView = "cycles";
  }
  if (
    state.viewAs === "docente"
    && ["cycles", "teachers", "studentAccounts", "createCourse"].includes(state.appView)
  ) {
    state.appView = "enrollment";
  }
  setAppView(state.appView);
  setCourseView(state.courseView);
  notify(
    state.viewAs === "docente"
      ? "Vista Docente (previsualización). Tus permisos reales siguen siendo de administrador."
      : "Vista Administrador.",
  );
});

$("#refresh-button").addEventListener("click", async () => {
  try {
    await refreshCourse();
    notify("Curso actualizado.");
  } catch (error) {
    notify(error.message, true);
  }
});

$("#dialog-close").addEventListener("click", () => elements.dialog.close());
elements.dialog.addEventListener("click", (event) => {
  if (event.target === elements.dialog) elements.dialog.close();
});

$("#temporary-password-close").addEventListener("click", () => {
  elements.temporaryPasswordDialog.close();
});
$("#temporary-password-done").addEventListener("click", () => {
  elements.temporaryPasswordDialog.close();
});
elements.temporaryPasswordDialog.addEventListener("close", clearTemporaryPassword);
$("#copy-temporary-password").addEventListener("click", async () => {
  const passwordField = $("#temporary-password-value");
  try {
    if (!navigator.clipboard?.writeText) throw new Error("El portapapeles no está disponible.");
    await navigator.clipboard.writeText(passwordField.value);
    notify("Contraseña temporal copiada.");
  } catch {
    passwordField.select();
    notify("No se pudo copiar automáticamente. La contraseña quedó seleccionada para copiarla.", true);
  }
});

$("#today-label").textContent = new Intl.DateTimeFormat("es", { dateStyle: "long" }).format(new Date());
setAppView("daily");
renderRecentCourses();
checkApi();
setInterval(checkApi, 30000);
initializeAuthentication();