const waygroundState = {
  activities: [],
  selectedId: null,
  file: null,
  preview: null,
};

function resetWaygroundActivities(reloadIfVisible = false) {
  waygroundState.activities = [];
  waygroundState.selectedId = null;
  waygroundState.file = null;
  waygroundState.preview = null;
  $("#wayground-import-panel").hidden = true;
  renderWaygroundActivities();
  if (
    reloadIfVisible
    && state.courseView === "quick"
    && state.course
  ) {
    loadWaygroundActivities();
  }
}

function waygroundActivityPath(activityId = "") {
  return `/courses/${state.course.id}/wayground-activities${activityId ? `/${activityId}` : ""}`;
}

function renderWaygroundActivities() {
  const list = $("#wayground-activity-list");
  if (!list) return;
  const disabled = state.course?.enabled === false;
  $("#wayground-count").textContent = waygroundState.activities.length;
  $("#wayground-empty").hidden = waygroundState.activities.length > 0;
  $("#wayground-create-submit").disabled = disabled;
  list.innerHTML = waygroundState.activities.map((activity) => `
    <article class="quick-activity-row wayground-activity-row">
      <div class="quick-activity-main">
        <strong>${escapeHtml(activity.title)}</strong>
        <span class="quick-chip ${activity.is_imported ? "is-closed" : "is-draft"}">
          ${activity.is_imported ? `Resultados cargados · ${activity.imported_student_count} estudiantes` : "Pendiente de resultados"}
        </span>
        <span class="form-note">Fecha: ${escapeHtml(activity.activity_date)}</span>
      </div>
      <div class="quick-activity-actions">
        <a class="button button-quiet" href="${escapeHtml(activity.external_url)}" target="_blank" rel="noopener noreferrer">Abrir en Wayground ↗</a>
        ${activity.is_imported
          ? `<button class="button button-quiet" type="button" data-wayground-view="${activity.id}">Ver resultados</button>`
          : `<button class="button button-add" type="button" data-wayground-import="${activity.id}" ${disabled ? "disabled" : ""}>Importar resultados</button>`}
      </div>
    </article>`).join("");
}

async function loadWaygroundActivities() {
  if (!state.course) return;
  const courseId = state.course.id;
  try {
    const activities = await api(`/courses/${courseId}/wayground-activities`);
    if (state.course?.id !== courseId) return;
    waygroundState.activities = activities;
    renderWaygroundActivities();
  } catch (error) {
    notify(error.message, true);
  }
}

function waygroundResultRows(rows, editable) {
  const students = waygroundState.preview?.students || [];
  return rows.map((row) => {
    const selectedId = editable ? row.suggested_student_id : row.student_id;
    const sourceFullName = [row.first_name, row.last_name].filter(Boolean).join(" ");
    const matcher = editable
      ? `<label class="sr-only" for="wayground-match-${row.source_row}">Estudiante correspondiente a ${escapeHtml(row.source_name)}</label>
         <select class="field wayground-match" id="wayground-match-${row.source_row}" data-wayground-row="${row.source_row}">
           <option value="">Selecciona estudiante</option>
           ${students.map((item) => `<option value="${item.student_id}" ${item.student_id === selectedId ? "selected" : ""}>
             ${escapeHtml(item.student_code)} · ${escapeHtml(item.student_name)}
           </option>`).join("")}
         </select>`
      : `<strong>${escapeHtml(row.student_code)}</strong><small>${escapeHtml(row.student_name)}</small>`;
    return `<tr>
      <th scope="row"><strong>${escapeHtml(row.source_name)}</strong><small>Fila ${row.source_row}</small></th>
      <td>${row.points}</td>
      <td>${escapeHtml(row.score || "—")}</td>
      <td>${escapeHtml(row.source_rank || "—")}</td>
      <td>${escapeHtml(sourceFullName || "—")}</td>
      <td>${escapeHtml(row.reported_points || "—")} / ${escapeHtml(row.total_points || "—")}</td>
      <td>${escapeHtml(row.accuracy || "—")}</td>
      <td>${escapeHtml(row.correct || "—")} / ${escapeHtml(row.incorrect || "—")} / ${escapeHtml(row.unattempted || "—")}</td>
      <td>${escapeHtml(row.yet_to_be_graded || "—")} / ${escapeHtml(row.partially_correct || "—")} / ${escapeHtml(row.ungraded || "—")}</td>
      <td>${escapeHtml(row.questions_attempted || "—")}</td>
      <td>${escapeHtml(row.time_taken || "—")}</td>
      <td>${escapeHtml(row.started_at || "—")}</td>
      <td>${escapeHtml(row.info || "—")}</td>
      <td>${escapeHtml(row.accommodations || "—")}</td>
      <td>${matcher}${editable && !row.suggested_student_id ? '<small class="wayground-review-note">Revisa la coincidencia</small>' : ""}</td>
    </tr>`;
  }).join("");
}

function updateWaygroundLoadButton() {
  const button = $("#wayground-load-results");
  if (!button || !waygroundState.preview) return;
  const selections = [...$("#wayground-preview").querySelectorAll("[data-wayground-row]")]
    .map((select) => select.value);
  const assigned = selections.filter(Boolean);
  const allAssigned = assigned.length === waygroundState.preview.rows.length;
  const unique = new Set(assigned).size === assigned.length;
  button.disabled = !allAssigned || !unique;
  const status = $("#wayground-status");
  if (!allAssigned) {
    status.textContent = "Asigna cada fila a un estudiante del curso antes de cargar.";
  } else if (!unique) {
    status.textContent = "Hay un estudiante asignado a más de una fila. Corrige las coincidencias.";
  } else {
    status.textContent = "Revisa los puntajes y las coincidencias; después confirma la carga.";
  }
}

function renderWaygroundPreview(data, imported = false) {
  const panel = $("#wayground-preview");
  panel.hidden = false;
  const rows = data.rows || data.results || [];
  const totalPoints = rows.reduce((total, row) => total + Number(row.points || 0), 0);
  panel.innerHTML = `
    <div class="wayground-preview-heading">
      <div>
        <strong>${rows.length} participante${rows.length === 1 ? "" : "s"} · ${totalPoints.toLocaleString("es")} puntos</strong>
        <span class="form-note">${imported
          ? "Resultados guardados y sumados al ranking."
          : `Hoja: ${escapeHtml(waygroundState.preview.sheet_name)} · Puntaje tomado de: ${escapeHtml(waygroundState.preview.point_field)}.`}</span>
      </div>
      ${imported ? "" : '<button class="button button-add" id="wayground-load-results" type="button">Cargar resultados</button>'}
    </div>
    <div class="quick-table-wrap">
      <table class="quick-response-table wayground-results-table">
        <thead><tr>
          <th>Nombre/código en Wayground</th><th>Puntaje para ranking</th><th>Score reportado</th>
          <th>Puesto Wayground</th><th>First / Last Name</th><th>Points / Total Points</th><th>Accuracy</th>
          <th>Correctas / incorrectas / sin responder</th>
          <th>Por calificar / parcialmente correctas / sin calificar</th>
          <th>Preguntas intentadas</th><th>Tiempo</th><th>Inicio</th><th>Info</th>
          <th>Adaptaciones</th><th>Estudiante del curso</th>
        </tr></thead>
        <tbody>${waygroundResultRows(rows, !imported)}</tbody>
      </table>
    </div>`;
  if (!imported) updateWaygroundLoadButton();
}

async function showWaygroundResults(activityId) {
  const activity = waygroundState.activities.find((item) => item.id === activityId);
  if (!activity) return;
  waygroundState.selectedId = activityId;
  waygroundState.preview = { sheet_name: "Resultados cargados", point_field: "Wayground" };
  $("#wayground-import-panel").hidden = false;
  $("#wayground-import-title").textContent = `Resultados · ${activity.title}`;
  $("#wayground-upload-form").hidden = true;
  $("#wayground-preview").hidden = true;
  $("#wayground-status").textContent = "Cargando resultados...";
  try {
    const result = await api(`${waygroundActivityPath(activityId)}/results`);
    renderWaygroundPreview(result, true);
    $("#wayground-status").textContent = "";
    $("#wayground-import-panel").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    notify(error.message, true);
  }
}

$("#wayground-create-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.course) return;
  const button = $("#wayground-create-submit");
  setBusy(button, true, "Guardando...");
  try {
    const activityDate = $("#wayground-date-input").value;
    await api(waygroundActivityPath(), {
      method: "POST",
      body: JSON.stringify({
        title: $("#wayground-title-input").value.trim(),
        external_url: $("#wayground-url-input").value.trim(),
        activity_date: activityDate || null,
      }),
    });
    $("#wayground-create-form").reset();
    await loadWaygroundActivities();
    notify("Enlace guardado. Ábrelo para iniciar la cacería en Wayground.");
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

$("#wayground-activity-list")?.addEventListener("click", async (event) => {
  const importButton = event.target.closest("[data-wayground-import]");
  const viewButton = event.target.closest("[data-wayground-view]");
  if (viewButton) {
    await showWaygroundResults(Number(viewButton.dataset.waygroundView));
    return;
  }
  if (!importButton) return;
  const activityId = Number(importButton.dataset.waygroundImport);
  const activity = waygroundState.activities.find((item) => item.id === activityId);
  if (!activity) return;
  waygroundState.selectedId = activityId;
  waygroundState.file = null;
  waygroundState.preview = null;
  $("#wayground-import-title").textContent = `Importar resultados · ${activity.title}`;
  $("#wayground-upload-form").hidden = false;
  $("#wayground-upload-form").reset();
  $("#wayground-preview").hidden = true;
  $("#wayground-status").textContent = "";
  $("#wayground-import-panel").hidden = false;
  $("#wayground-import-panel").scrollIntoView({ behavior: "smooth", block: "start" });
});

$("#wayground-upload-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.course || !waygroundState.selectedId) return;
  const file = $("#wayground-file-input").files[0];
  if (!file) return;
  const button = $("#wayground-preview-submit");
  const formData = new FormData();
  formData.append("file", file);
  setBusy(button, true, "Analizando...");
  $("#wayground-status").textContent = "";
  $("#wayground-preview").hidden = true;
  try {
    const preview = await api(`${waygroundActivityPath(waygroundState.selectedId)}/preview`, {
      method: "POST",
      body: formData,
    });
    waygroundState.file = file;
    waygroundState.preview = preview;
    renderWaygroundPreview(preview);
  } catch (error) {
    notify(error.message, true);
  } finally {
    setBusy(button, false);
  }
});

$("#wayground-preview")?.addEventListener("change", (event) => {
  if (event.target.matches("[data-wayground-row]")) updateWaygroundLoadButton();
});

$("#wayground-preview")?.addEventListener("click", async (event) => {
  const button = event.target.closest("#wayground-load-results");
  if (!button || !waygroundState.file || !waygroundState.preview) return;
  const selects = [...$("#wayground-preview").querySelectorAll("[data-wayground-row]")];
  const assignments = selects.map((select) => ({
    source_row: Number(select.dataset.waygroundRow),
    student_id: Number(select.value),
  }));
  if (assignments.some((item) => !item.student_id)
      || new Set(assignments.map((item) => item.student_id)).size !== assignments.length) {
    updateWaygroundLoadButton();
    return;
  }
  if (!window.confirm(`¿Cargar ${assignments.length} resultados al ranking de este curso?`)) return;
  const formData = new FormData();
  formData.append("file", waygroundState.file);
  formData.append("assignments", JSON.stringify(assignments));
  setBusy(button, true, "Cargando...");
  try {
    const result = await api(`${waygroundActivityPath(waygroundState.selectedId)}/results`, {
      method: "POST",
      body: formData,
    });
    renderWaygroundPreview(result, true);
    waygroundState.preview = null;
    waygroundState.file = null;
    $("#wayground-upload-form").hidden = true;
    $("#wayground-status").textContent = "Resultados cargados correctamente.";
    await loadWaygroundActivities();
    notify("Resultados guardados y sumados al ranking de Apertura, Clausura y acumulado.");
  } catch (error) {
    notify(error.message, true);
    setBusy(button, false);
  }
});

elements.quickTab?.addEventListener("click", () => loadWaygroundActivities());
$("#refresh-quick")?.addEventListener("click", () => loadWaygroundActivities());
