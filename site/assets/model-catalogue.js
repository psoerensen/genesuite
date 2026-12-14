(() => {
  const form = document.querySelector(".model-filters");
  if (!form) return;

  const rows = [...document.querySelectorAll("#model-entries > details")];
  const count = document.querySelector("#model-results");
  const query = form.querySelector("#model-query");
  const family = form.querySelector("#model-family");
  const relationship = form.querySelector("#model-relationship");
  const method = form.querySelector("#model-method");
  const normalize = value => value.toLocaleLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const models = rows.map(row => ({
    row,
    family: row.dataset.family,
    relationship: row.dataset.relationship,
    methods: row.dataset.methods.split(" "),
    text: normalize(`${row.dataset.search} ${row.textContent}`),
  }));
  for (const [select, key] of [[family, "family"], [relationship, "relationship"]]) {
    const options = [...new Set(models.map(model => model[key]))].sort();
    for (const label of options) select.add(new Option(label, label));
  }

  function filter() {
    const terms = normalize(query.value).split(" ").filter(Boolean);
    let total = 0;
    for (const model of models) {
      const visible = (!family.value || model.family === family.value)
        && (!relationship.value || model.relationship === relationship.value)
        && (!method.value || model.methods.includes(method.value))
        && terms.every(term => model.text.includes(term));
      model.row.hidden = !visible;
      total += Number(visible);
    }
    count.textContent = total === 0
      ? `No models match these filters. ${models.length} models in the catalogue.`
      : `${total} of ${models.length} models`;
  }

  form.addEventListener("input", filter);
  form.addEventListener("change", filter);
  form.addEventListener("reset", () => requestAnimationFrame(filter));
  form.addEventListener("submit", event => event.preventDefault());
  function openLinkedModel() {
    const model = models.find(({ row }) => location.hash === `#${row.id}`);
    if (model) {
      if (model.row.hidden) form.reset();
      model.row.open = true;
      requestAnimationFrame(() => model.row.scrollIntoView());
    }
  }
  window.addEventListener("hashchange", openLinkedModel);
  form.hidden = false;
  filter();
  openLinkedModel();
})();
