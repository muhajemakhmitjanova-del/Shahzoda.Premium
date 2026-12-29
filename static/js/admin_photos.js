// Up / down buttons for ordering gallery photographs in the admin.
document.addEventListener("DOMContentLoaded", function () {
  var body = document.querySelector("#photos-group tbody");
  if (!body) return;
  function rows() {
    return Array.prototype.filter.call(body.querySelectorAll("tr.form-row"), function (row) {
      return !row.classList.contains("empty-form") && row.classList.contains("has_original");
    });
  }
  function renumber() {
    rows().forEach(function (row, index) {
      var input = row.querySelector("input[name$='-order']");
      if (input) input.value = index + 1;
    });
  }
  rows().forEach(function (row) {
    var cell = row.querySelector("td.field-order");
    if (!cell) return;
    [["↑", -1], ["↓", 1]].forEach(function (config) {
      var button = document.createElement("button");
      button.type = "button";
      button.textContent = config[0];
      button.className = "photo-move";
      button.setAttribute("data-direction", config[1]);
      button.style.cssText = "margin-left:6px;padding:4px 10px;cursor:pointer";
      button.addEventListener("click", function () {
        var list = rows();
        var other = list[list.indexOf(row) + config[1]];
        if (!other) return;
        if (config[1] < 0) body.insertBefore(row, other);
        else body.insertBefore(other, row);
        renumber();
      });
      cell.appendChild(button);
    });
  });
});
