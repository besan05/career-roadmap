// Loading state for every form (design.md): when a form is sent, its
// button is disabled and shows its loading text, so it cannot be sent
// twice. Fields become read-only rather than disabled, because the
// browser does not send disabled fields.
document.addEventListener("submit", function (event) {
  var form = event.target;
  if (event.defaultPrevented) { return; }
  var fields = form.querySelectorAll("input:not([type=hidden]), textarea");
  fields.forEach(function (field) { field.readOnly = true; });
  var buttons = document.querySelectorAll("button[data-busy-group]");
  form.querySelectorAll("button[type=submit]").forEach(function (button) {
    if (button.dataset.loading) { button.textContent = button.dataset.loading; }
  });
  window.setTimeout(function () {
    form.querySelectorAll("button[type=submit]").forEach(function (button) {
      button.disabled = true;
    });
    buttons.forEach(function (button) { button.disabled = true; });
  }, 0);
});
